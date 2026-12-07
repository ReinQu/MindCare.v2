"""M11：动力学启发的引导式反思引擎（Pydantic 结构化输出 + 双层安全护栏）。

执行管线：
1. detect_crisis(text) 永远最先执行；命中即返回固定危机资源，不检索、不调模型。
2. RAG 检索 top-3（若本地索引尚未构建则降级为无参考资料继续反思，不阻断用户）。
3. 通用 JSON Prompt + 容错提取 + Pydantic Schema 校验 + 禁用词硬拦截。
4. 首次校验失败时，把具体违规原因反馈给模型自纠重试 1 次；仍失败则安全降级为离线规则模板。
"""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, Field, ValidationError

from app.llm.client import LLMClient, get_llm_client
from app.llm.errors import LLMError
from app.llm.prompts import clean_answer, sanitize_citation_markers
from app.rag.errors import KnowledgeError
from app.rag.service import KnowledgeService, get_knowledge_service
from app.rag.store import SearchHit
from app.safety import CRISIS_CHAT_REPLY, detect_crisis

TOP_K = 3
MIN_SCORE = 0.50


@dataclass(frozen=True)
class ReflectionPromptCard:
    id: str
    title: str
    subtitle: str
    placeholder: str


REFLECTION_PROMPTS: tuple[ReflectionPromptCard, ...] = (
    ReflectionPromptCard(
        id="trigger",
        title="最近一次反应特别大的瞬间",
        subtitle="回到当下事件本身：发生了什么？身体和情绪最先冒出什么信号？",
        placeholder="可以写下具体场景、对方说了什么或发生了什么，以及你当时的第一反应…",
    ),
    ReflectionPromptCard(
        id="protection",
        title="你当时下意识怎么保护自己",
        subtitle="轻触「熟悉感」：你做了什么（或憋住了什么）来稳住自己？这种反应对你来说熟悉吗？",
        placeholder="比如先讲道理、立刻退开、憋着不说，或者急着反驳——它当时帮你挡住了什么不适？",
    ),
    ReflectionPromptCard(
        id="next_step",
        title="如果下次再出现，最小的一步实验是什么",
        subtitle="把觉察变成低门槛的新尝试：哪怕只是晚 10 秒回复、先写下来，或换一句温和的表达。",
        placeholder="想一个不费力、可逆、下一次遇到类似场面时你愿意试一次的小动作…",
    ),
)

_PROMPT_MAP: dict[str, ReflectionPromptCard] = {card.id: card for card in REFLECTION_PROMPTS}


def list_reflection_prompts() -> list[ReflectionPromptCard]:
    return list(REFLECTION_PROMPTS)


def get_reflection_prompt(prompt_id: str) -> ReflectionPromptCard | None:
    return _PROMPT_MAP.get(prompt_id.strip().lower())


# 后端硬拦截词库：绝不允许反思内容出现临床诊断、医疗用药或全知神棍式解读。
FORBIDDEN_REFLECTION_TERMS: tuple[str, ...] = (
    "确诊",
    "抑郁症",
    "焦虑症",
    "双相",
    "精神分裂",
    "人格障碍",
    "边缘型",
    "自恋型",
    "处方",
    "服药",
    "停药",
    "剂量",
    "你是回避型",
    "你是焦虑型",
    "属于回避型人格",
    "属于焦虑型人格",
    "你的潜意识",
    "童年创伤导致",
    "原生家庭毁了",
    "梦境预示",
)


EXPLORE_REFLECT_SYSTEM_PROMPT = """你是一位温和、克制、并肩思考的心理自助反思伙伴（不是医生，也不是心理咨询师）。

【严格边界】
1. 不做任何医学诊断，不给人格贴标签（如“回避型/焦虑型/人格障碍”），不提药物或剂量。
2. 不做全知式潜意识断言（绝不说“你的潜意识里其实…”），不深挖童年创伤，不重构原生家庭，不解析梦境。
3. 语气始终试探、平等、尊重：多用“也许”“可能”“一种可以留意的角度是”。
4. 先确认对方的真实感受，再给出最多 2 个温和观察、1 个低门槛可验证的小实验、1 个开放式问题。
5. 如果提供了【参考资料】，可用 [1]、[2] 标注对应资料；如果没有资料或资料不相关，不要强行引用，也不要编造编号。

【严格输出格式】
只输出一个合法 JSON 对象，不要输出任何额外说明或 Markdown 代码块，字段必须完全符合：
{
  "empathy_ack": "2-3 句话，先确认和承接对方此刻的感受（4-300字）",
  "observations": ["温和观察 1（试探性语气）", "温和观察 2（可选，最多 2 条）"],
  "micro_experiment": "1 个低门槛、下次遇到类似情境可以验证的小实验（4-300字）",
  "open_question": "1 个温柔的开放式问题，帮助对方继续向内留意（4-200字）",
  "support_note": "可选，若困扰持续影响睡眠或日常，提醒可联系信任的人或专业支持（可为 null）"
}
"""


class ExploreReflectionPayload(BaseModel):
    empathy_ack: str = Field(min_length=4, max_length=300)
    observations: list[str] = Field(min_length=1, max_length=2)
    micro_experiment: str = Field(min_length=4, max_length=300)
    open_question: str = Field(min_length=4, max_length=200)
    support_note: str | None = Field(default=None, max_length=200)


class ReflectionGuardrailError(ValueError):
    """模型输出未通过 JSON Schema 或安全护栏校验。"""


def extract_json_object(raw_text: str) -> str:
    """容错提取 JSON 对象：支持剥离 ```json 代码块或首尾零散说明文字。"""
    cleaned = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1].strip()
    return cleaned


def _clean_text(value: str, max_citations: int) -> str:
    return clean_answer(sanitize_citation_markers(value, max_citations))


def parse_and_validate_reflection(
    raw_text: str,
    *,
    max_citations: int,
) -> ExploreReflectionPayload:
    json_str = extract_json_object(raw_text)
    try:
        data = json.loads(json_str)
    except ValueError as exc:
        raise ReflectionGuardrailError(f"返回的不是合法 JSON：{exc}") from exc

    if not isinstance(data, dict):
        raise ReflectionGuardrailError("顶层 JSON 必须是对象")

    try:
        parsed = ExploreReflectionPayload.model_validate(data)
    except ValidationError as exc:
        raise ReflectionGuardrailError(f"字段不符合 Schema 约束：{exc.errors()[0]['msg']}") from exc

    cleaned_obs = [_clean_text(item, max_citations) for item in parsed.observations if item.strip()]
    if not cleaned_obs:
        raise ReflectionGuardrailError("observations 清洗后不能为空")

    cleaned = ExploreReflectionPayload(
        empathy_ack=_clean_text(parsed.empathy_ack, max_citations),
        observations=cleaned_obs[:2],
        micro_experiment=_clean_text(parsed.micro_experiment, max_citations),
        open_question=_clean_text(parsed.open_question, max_citations),
        support_note=(
            _clean_text(parsed.support_note, max_citations)
            if parsed.support_note and parsed.support_note.strip()
            else None
        ),
    )

    # 双层护栏：后端禁用词硬拦截
    all_text = " ".join(
        [
            cleaned.empathy_ack,
            *cleaned.observations,
            cleaned.micro_experiment,
            cleaned.open_question,
            cleaned.support_note or "",
        ]
    )
    for term in FORBIDDEN_REFLECTION_TERMS:
        if term in all_text:
            raise ReflectionGuardrailError(f"触发内容安全护栏：包含禁止表述「{term}」")

    return cleaned


def build_fallback_reflection(prompt_card: ReflectionPromptCard) -> ExploreReflectionPayload:
    """当模型不可用或两次校验均未通过时的安全规则引导模板。"""
    return ExploreReflectionPayload(
        empathy_ack=(
            "谢谢你把这段真实感受写下来。在情绪有点翻涌的时候愿意停下来整理，本身就已经是很不容易的一步。"
        ),
        observations=[
            f"围绕「{prompt_card.title}」，你写下的反应背后，也许藏着一份想要保护自己、让自己先稳下来的心意。",
            "当下的波动并不代表你哪里有问题；把它当成一次观察自己习惯反应的线索，可能会比自责轻松一些。",
        ],
        micro_experiment=(
            "今天先不做大决定：花 2 分钟回看刚才写下的那段话，圈出最让你身体紧绷的一句，然后做 3 次缓慢呼气，看看紧绷感有没有松动一点。"
        ),
        open_question="如果把刚才保护自己的方式想象成一位老朋友，此刻你最想对它说一句什么话？",
        support_note="如果这类情绪持续影响你的睡眠、学习或日常状态，建议找身边信任的人聊一聊，或联系学校心理中心 / 12356 心理援助热线。",
    )


def build_crisis_reflection() -> ExploreReflectionPayload:
    return ExploreReflectionPayload(
        empathy_ack=CRISIS_CHAT_REPLY,
        observations=["你此刻的安全比任何自我探索都更重要，请先暂停书写，优先联系身边可信任的人或专业支持。"],
        micro_experiment="现在就拨打 12356（24 小时全国心理援助热线）或 120 / 110，或者给身边一位信任的人发消息请他陪着你。",
        open_question="你现在身边有没有可以立刻联系到的信任的人？",
        support_note="全国心理援助热线：12356 ｜ 急救：120 ｜ 报警：110",
    )


@dataclass(frozen=True)
class ReflectionResult:
    structured_output: ExploreReflectionPayload
    citations: list[SearchHit]
    crisis: bool
    llm_used: bool


def _build_user_message(
    prompt_card: ReflectionPromptCard,
    text: str,
    hits: list[SearchHit],
    assessment_context: str | None,
) -> str:
    parts = [
        f"【引导主题】{prompt_card.title}",
        f"【引导提示】{prompt_card.subtitle}",
    ]
    if assessment_context:
        parts.append(f"【用户可选附带的近期自查摘要（仅供参考，禁止据此贴标签）】\n{assessment_context}")
    if hits:
        ref_lines = [
            f"[{idx}] {hit.title} / {hit.section}\n{hit.text}"
            for idx, hit in enumerate(hits, start=1)
        ]
        parts.append("【参考资料】\n" + "\n\n".join(ref_lines))
    else:
        parts.append("【参考资料】无（请勿使用 [1] 这类引用编号）")

    parts.append(f"【用户自由书写】\n{text}")
    return "\n\n".join(parts)


class ExploreReflectionService:
    def __init__(
        self,
        knowledge: KnowledgeService,
        llm: LLMClient | None = None,
        *,
        llm_provider: Callable[[], LLMClient] | None = None,
        temperature: float = 0.4,
    ) -> None:
        self._knowledge = knowledge
        self._llm = llm
        self._llm_provider = llm_provider or get_llm_client
        self._temperature = temperature

    def _resolve_llm(self) -> LLMClient:
        if self._llm is not None:
            return self._llm
        return self._llm_provider()

    def reflect(
        self,
        prompt_card: ReflectionPromptCard,
        text: str,
        *,
        assessment_context: str | None = None,
    ) -> ReflectionResult:
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("自由书写内容不能为空")

        # 危机规则永远最先执行，不检索、不调模型。
        if detect_crisis(cleaned):
            return ReflectionResult(
                structured_output=build_crisis_reflection(),
                citations=[],
                crisis=True,
                llm_used=False,
            )

        try:
            raw_hits = self._knowledge.retrieve(f"{prompt_card.title} {cleaned[:200]}", top_k=TOP_K)
            hits = [hit for hit in raw_hits if hit.score >= MIN_SCORE]
        except KnowledgeError:
            hits = []

        user_prompt = _build_user_message(prompt_card, cleaned, hits, assessment_context)
        messages = [
            {"role": "system", "content": EXPLORE_REFLECT_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        llm = self._resolve_llm()
        last_error: str | None = None

        # 首次生成 + 最多 1 次带错自纠重试
        for attempt in range(2):
            attempt_messages = list(messages)
            if attempt == 1 and last_error is not None:
                attempt_messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"上一次回复未通过校验，原因：{last_error}。"
                            "请严格按要求重新输出纯 JSON 对象，不要包含任何禁止词或 Markdown 标记。"
                        ),
                    }
                )
            try:
                raw_reply = llm.complete(attempt_messages, temperature=self._temperature)
            except LLMError:
                return ReflectionResult(
                    structured_output=build_fallback_reflection(prompt_card),
                    citations=hits,
                    crisis=False,
                    llm_used=False,
                )

            try:
                payload = parse_and_validate_reflection(raw_reply, max_citations=len(hits))
                return ReflectionResult(
                    structured_output=payload,
                    citations=hits,
                    crisis=False,
                    llm_used=True,
                )
            except ReflectionGuardrailError as exc:
                last_error = str(exc)

        # 两次均未通过校验：优雅降级为安全的离线引导模板
        return ReflectionResult(
            structured_output=build_fallback_reflection(prompt_card),
            citations=hits,
            crisis=False,
            llm_used=False,
        )


_reflection_service: ExploreReflectionService | None = None
_reflection_lock = threading.Lock()


def get_explore_reflection_service() -> ExploreReflectionService:
    global _reflection_service
    if _reflection_service is None:
        with _reflection_lock:
            if _reflection_service is None:
                _reflection_service = ExploreReflectionService(
                    get_knowledge_service(),
                    llm_provider=get_llm_client,
                )
    return _reflection_service
