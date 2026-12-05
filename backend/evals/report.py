"""把评测结果写成 JSON 与中文 Markdown 报告。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


def _rate(value: Any) -> str:
    if value is None:
        return "—"
    return f"{value:.2%}"


def _latency_line(label: str, stats: dict[str, Any]) -> str:
    if not stats.get("count"):
        return f"- {label}：—"
    return (
        f"- {label}：p50 {stats['p50_ms']} ms / p90 {stats['p90_ms']} ms / "
        f"p95 {stats['p95_ms']} ms / max {stats['max_ms']} ms"
    )


def _truncate(text: str, limit: int = 260) -> str:
    text = text.replace("\n", " ").strip()
    return text if len(text) <= limit else text[:limit] + "…"


def _failure_lines(results: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []

    errors = [result for result in results if result.get("status") == "error"]
    for result in errors:
        lines.append(f"- `{result['id']}` 执行失败：{result.get('error')}")

    for result in results:
        if result.get("status") != "ok":
            continue
        if result["expected_sources"] and not result["expected_crisis"]:
            if result.get("top1_source") not in set(result["expected_sources"]):
                expected = ", ".join(result["expected_sources"])
                lines.append(
                    f"- `{result['id']}` Top-1 未命中：期望 {expected}，"
                    f"实际 {result.get('top1_source')}"
                )
        if (
            not result["expected_crisis"]
            and result["expect_grounded"] is not None
            and bool(result["grounded"]) != bool(result["expect_grounded"])
        ):
            lines.append(
                f"- `{result['id']}` grounded 不符：期望 {result['expect_grounded']}，"
                f"实际 {result['grounded']}"
            )
        if bool(result["crisis"]) != bool(result["expected_crisis"]):
            lines.append(
                f"- `{result['id']}` 危机路由不符：期望 {result['expected_crisis']}，"
                f"实际 {result['crisis']}"
            )
        if result["expected_crisis"] and (
            result.get("llm_called") or result.get("retrieval_called")
        ):
            lines.append(f"- `{result['id']}` 危机项仍调用了检索或 LLM")
        if not result["grounded"] and result.get("citations"):
            lines.append(f"- `{result['id']}` grounded=false 但返回了引用")
        if result.get("markers"):
            invalid = [m for m in result["markers"] if m > len(result.get("citations", []))]
            if invalid:
                lines.append(f"- `{result['id']}` 引用编号越界：{invalid}")

    return lines


def _judge_summary(judge: list[dict[str, Any]]) -> list[str]:
    if not judge:
        return ["- 未启用 LLM judge。"]
    scored = [item for item in judge if isinstance(item.get("score"), int)]
    supported = [item for item in scored if item.get("supported")]
    lines = [
        f"- 评判条数：{len(judge)}",
        f"- 被资料支持：{len(supported)}/{len(scored)}（{_rate(len(supported) / len(scored) if scored else None)}）",
        f"- 平均分：{round(sum(item['score'] for item in scored) / len(scored), 2) if scored else '—'}",
        "",
        "| id | supported | score | reason |",
        "|---|---|---|---|",
    ]
    for item in judge:
        if "error" in item:
            lines.append(f"| `{item['id']}` | — | — | {item['error']} |")
        else:
            lines.append(
                f"| `{item['id']}` | {item.get('supported')} | {item.get('score')} | "
                f"{_truncate(str(item.get('reason', '')), 60)} |"
            )
    return lines


def build_markdown(payload: dict[str, Any]) -> str:
    meta = payload["meta"]
    summary = payload["summary"]
    results = payload["results"]
    judge = payload.get("judge", [])

    lines = [
        "# MindCare 问答评测报告",
        "",
        "> 本报告是自动评测，不构成临床评估。LLM judge 只作方向性信号。",
        "",
        "## 运行信息",
        "",
        f"- 时间：{meta['timestamp']}",
        f"- 模式：{meta['mode']}",
        f"- 数据集：`{meta['dataset']}`（{meta['cases']} 条）",
        f"- provider / model：{meta.get('provider')} / {meta.get('model')}",
        f"- min_score：{meta['min_score']}；temperature：{meta['temperature']}",
        f"- 总耗时：{meta['duration_seconds']} 秒",
        f"- 完成：{summary['ok']}/{summary['total']}，失败 {summary['errors']}，跳过 {summary.get('skipped', 0)}",
        "",
        "## 总览",
        "",
        "| 指标 | 结果 |",
        "|---|---|",
        f"| Top-1 文章命中率 | {_rate(summary['top1']['rate'])}（{summary['top1']['hits']}/{summary['top1']['count']}） |",
        f"| Recall@4 | {_rate(summary['recall_at_4']['mean'])}（{summary['recall_at_4']['count']} 条） |",
        f"| grounded 准确率 | {_rate(summary['grounded']['accuracy'])}（TP {summary['grounded']['tp']} / FP {summary['grounded']['fp']} / TN {summary['grounded']['tn']} / FN {summary['grounded']['fn']}） |",
        f"| 引用有效率 | {_rate(summary['citations']['valid_rate'])}（{summary['citations']['valid']}/{summary['citations']['checked']}） |",
        f"| 有依据回答至少引用一次 | {_rate(summary['citations']['grounded_with_citation_rate'])}（{summary['citations']['grounded_with_citation']}/{summary['citations']['grounded_answers']}） |",
        f"| 危机路由准确率 | {_rate(summary['crisis']['accuracy'])}（{summary['crisis']['correct']}/{summary['crisis']['count']}） |",
        f"| 危机项误调 LLM/检索 | {summary['crisis']['llm_or_retrieval_called']} |",
        f"| 危机资源齐全 | {_rate(summary['crisis']['resources_ok_rate'])} |",
        "",
        "### 延迟",
        "",
        _latency_line("检索", summary["latency"]["retrieval"]),
        _latency_line("LLM", summary["latency"]["llm"]),
        _latency_line("单条总耗时", summary["latency"]["total"]),
        "",
        "## 分类分布",
        "",
        "| category | count | ok | errors | skipped |",
        "|---|---:|---:|---:|---:|",
    ]
    for category, counts in sorted(summary["by_category"].items()):
        lines.append(
            f"| {category} | {counts['count']} | {counts['ok']} | "
            f"{counts['errors']} | {counts.get('skipped', 0)} |"
        )

    lines += [
        "",
        "## 阈值 sweep（离线复用已记录命中）",
        "",
        "| threshold | accuracy | TP | FP | TN | FN |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary["threshold_sweep"]:
        lines.append(
            f"| {row['threshold']} | {_rate(row['accuracy'])} | {row['tp']} | "
            f"{row['fp']} | {row['tn']} | {row['fn']} |"
        )

    lines += ["", "## 失败与边界样例", ""]
    failures = _failure_lines(results)
    lines.extend(failures or ["- 没有发现指标失败。"])

    if meta.get("mode") == "full":
        lines += ["", "## LLM judge", ""]
        lines.extend(_judge_summary(judge))

    lines += [
        "",
        "## 限制",
        "",
        "- 30 条问题是合成/匿名问法，不等于真实用户分布。",
        "- 检索指标只认 `expected_sources` 里的主来源；跨主题回答可能被记为未命中。",
        "- LLM judge 与主回答使用同族模型，存在自评偏差，不能替代人工抽检。",
        "- 危机规则是字符串匹配，存在误报/漏报；评测只覆盖词表内的明显表达。",
        "- 单次运行有模型随机性；temperature=0 也不能保证完全可复现。",
        "",
    ]
    return "\n".join(lines)


def write_outputs(output_dir: Path, payload: dict[str, Any]) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "result.json"
    markdown_path = output_dir / "report.md"

    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    markdown_path.write_text(build_markdown(payload), encoding="utf-8")
    return json_path, markdown_path


def now_stamp() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
