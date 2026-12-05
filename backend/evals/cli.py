"""`python -m evals` 的命令行入口。"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from app.config import get_settings
from evals.dataset import DEFAULT_DATASET, category_counts, load_cases
from evals.metrics import summarize
from evals.report import now_stamp, write_outputs


def _configure_stdio() -> None:
    # 与 app.rag.ingest 保持一致，避免 Git Bash / 重定向时中文乱码。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="用真实嵌入和真实 LLM 评测 MindCare 问答（默认 30 条）"
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="JSONL 评测集路径")
    parser.add_argument("--output", type=Path, default=None, help="报告输出目录")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条")
    parser.add_argument(
        "--provider",
        default="deepseek",
        choices=["deepseek", "openai"],
        help="真实 LLM provider；评测禁止 mock",
    )
    parser.add_argument("--min-score", type=float, default=None, help="覆盖 CHAT_MIN_SCORE")
    parser.add_argument("--temperature", type=float, default=0.0, help="主回答温度（默认 0）")
    parser.add_argument("--retries", type=int, default=2, help="失败重试次数")
    parser.add_argument("--sleep", type=float, default=0.5, help="条与条之间的等待秒数")
    parser.add_argument("--max-calls", type=int, default=60, help="LLM 调用上限，防误跑")
    parser.add_argument("--retrieval-only", action="store_true", help="只评检索，不调 LLM")
    parser.add_argument("--dry-run", action="store_true", help="只校验数据集，不加载模型")
    parser.add_argument("--judge", action="store_true", help="启用 LLM-as-judge（方向性）")
    parser.add_argument("--judge-limit", type=int, default=10, help="judge 最多评判条数")
    parser.add_argument("--judge-model", default=None, help="judge 使用的模型名")
    parser.add_argument(
        "--no-strict",
        dest="strict",
        action="store_false",
        help="即使有失败/危机漏判也返回 0",
    )
    parser.set_defaults(strict=True)
    return parser


def _print_dataset_summary(cases: list) -> None:
    counts = category_counts(cases)
    print(f"数据集：{len(cases)} 条")
    for category, count in sorted(counts.items()):
        print(f"  {category}: {count}")


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = build_parser().parse_args(argv)

    try:
        cases = load_cases(args.dataset)
    except (OSError, ValueError) as exc:
        print(f"数据集错误：{exc}", file=sys.stderr)
        return 2

    if args.limit is not None:
        cases = cases[: max(0, args.limit)]
    if not cases:
        print("没有可运行的评测用例", file=sys.stderr)
        return 2

    if args.dry_run:
        _print_dataset_summary(cases)
        print("dry-run 完成：未加载嵌入模型，也未调用 LLM。")
        return 0

    settings = get_settings()
    min_score = args.min_score if args.min_score is not None else settings.chat_min_score
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output_dir = args.output or Path("evals/reports") / f"run-{timestamp}"

    judge_calls = args.judge_limit if args.judge and not args.retrieval_only else 0
    estimated_calls = (
        0 if args.retrieval_only else sum(1 for case in cases if not case.crisis) + judge_calls
    )
    if estimated_calls > args.max_calls:
        print(
            f"预计调用 {estimated_calls} 次 LLM，超过 --max-calls {args.max_calls}；"
            "请提高上限或减少 --limit。",
            file=sys.stderr,
        )
        return 2

    from evals.providers import (
        ProviderConfigError,
        build_judge_client,
        build_real_knowledge,
        build_real_services,
    )

    started = time.perf_counter()
    store = None
    judge_entries: list[dict] = []
    mode = "retrieval-only" if args.retrieval_only else "full"

    try:
        if args.retrieval_only:
            knowledge, store = build_real_knowledge(settings)
            from evals.runner import run_retrieval_only

            results = run_retrieval_only(knowledge, cases, min_score=min_score)
            print(f"检索评测完成：{len(results)} 条（危机项按生产路径跳过）")
        else:
            knowledge, llm, store = build_real_services(
                settings,
                provider=args.provider,
                retries=args.retries,
            )
            from evals.runner import run_all

            output_dir.mkdir(parents=True, exist_ok=True)
            items_path = output_dir / "items.jsonl"
            items_path.write_text("", encoding="utf-8")

            def on_result(index: int, total: int, result: dict) -> None:
                print(
                    f"[{index + 1}/{total}] {result['id']}: {result['status']} "
                    f"crisis={result['crisis']} grounded={result['grounded']}"
                )
                with items_path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(result, ensure_ascii=False) + "\n")

            results = run_all(
                knowledge,
                llm,
                cases,
                min_score=min_score,
                temperature=args.temperature,
                sleep_seconds=args.sleep,
                on_result=on_result,
            )

            if args.judge:
                judge_client = build_judge_client(
                    settings,
                    provider=args.provider,
                    model=args.judge_model,
                )
                from evals.judge import run_judge

                judge_entries = run_judge(judge_client, results, limit=args.judge_limit)
                print(f"LLM judge 完成：{len(judge_entries)} 条（仅作方向性参考）")
    except ProviderConfigError as exc:
        print(f"评测配置错误：{exc}", file=sys.stderr)
        return 2
    finally:
        if store is not None:
            store.close()

    duration = round(time.perf_counter() - started, 1)
    summary = summarize(results, min_score)
    payload = {
        "meta": {
            "timestamp": now_stamp(),
            "mode": mode,
            "dataset": str(args.dataset),
            "cases": len(cases),
            "provider": "local-embedding" if args.retrieval_only else args.provider,
            "model": "—" if args.retrieval_only else settings.llm_model,
            "min_score": min_score,
            "temperature": args.temperature,
            "retries": args.retries,
            "duration_seconds": duration,
            "api_key_present": bool(settings.llm_api_key.strip()),
        },
        "summary": summary,
        "results": results,
        "judge": judge_entries,
    }

    json_path, markdown_path = write_outputs(output_dir, payload)

    print("")
    print(
        f"完成：{summary['ok']}/{summary['total']}，失败 {summary['errors']}，"
        f"跳过 {summary.get('skipped', 0)}"
    )
    print(f"Top-1 命中率：{summary['top1']['rate']}")
    print(f"grounded 准确率：{summary['grounded']['accuracy']}")
    print(f"危机路由准确率：{summary['crisis']['accuracy']}")
    print(f"报告：{markdown_path}")
    print(f"原始结果：{json_path}")

    failed = (
        summary["errors"] > 0
        or summary["crisis"]["llm_or_retrieval_called"] > 0
        or (
            summary["crisis"]["crisis_cases"] > 0
            and summary["crisis"]["accuracy"] < 1.0
        )
    )
    if failed and args.strict:
        return 1
    return 0
