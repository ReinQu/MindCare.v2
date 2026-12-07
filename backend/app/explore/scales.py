"""自我探索维度自查量表定义（非临床测验、非人格标签）。

设计原则：
1. 轻科普双语感：保留「关系中的担心与距离」「保护方式」等温和概念，
   同时讲清每一种反应的保护作用与可能代价，不做优劣或成熟度排序。
2. 广义重要关系：使用「我亲近/在意的人（朋友、家人或伴侣）」而非限定伴侣。
"""

from __future__ import annotations

from dataclasses import dataclass

EXPLORE_DISCLAIMER = (
    "本模块是结构化自我觉察工具，不构成心理测验、临床诊断或治疗，也不代表任何固定人格标签。"
)
EXPLORE_UNREVIEWED_NOTICE = (
    "提示：自我探索题目与反思文案尚未经过持证心理咨询师或精神科专业人员审校，仅供参考。"
)

LIKERT_OPTIONS: tuple[str, ...] = (
    "1 · 很不符合",
    "2 · 较不符合",
    "3 · 有时如此 / 不确定",
    "4 · 较符合",
    "5 · 非常符合",
)

LOW_THRESHOLD = 2.5
HIGH_THRESHOLD = 3.5


@dataclass(frozen=True)
class ExploreDimensionDef:
    id: str
    name: str
    short_label: str
    protective_role: str
    potential_cost: str
    low_note: str
    medium_note: str
    high_note: str


@dataclass(frozen=True)
class ExploreQuestion:
    id: str
    dimension_id: str
    text: str
    reverse: bool = False


@dataclass(frozen=True)
class ExploreScale:
    kind: str
    name: str
    subtitle: str
    version: str
    description: str
    options: tuple[str, ...]
    dimensions: tuple[ExploreDimensionDef, ...]
    questions: tuple[ExploreQuestion, ...]


ATTACHMENT_SCALE = ExploreScale(
    kind="attachment",
    name="关系中的担心与距离感",
    subtitle="依恋维度自查（12 题 · 约 2 分钟）",
    version="1.0",
    description=(
        "回想你与亲近或在意的人（如好朋友、家人或伴侣）相处的近况。"
        "这里只呈现「担心被忽略/失去」与「习惯保持距离」两个连续维度，用来帮助你留意自己的互动习惯，而不是把人放进某种类型盒子。"
    ),
    options=LIKERT_OPTIONS,
    dimensions=(
        ExploreDimensionDef(
            id="anxiety",
            name="对关系波动的敏感与担心（焦虑维度）",
            short_label="关系担心",
            protective_role="它像雷达一样帮你快速察觉关系里的细微变化，在乎这段联结、希望主动修补裂痕。",
            potential_cost="信号开得太敏锐时，容易把对方的忙碌或沉默解读成不满，让人陷入反复猜测与疲惫。",
            low_note="近期在关系里较少因为回消息慢、态度微变而反复担心，情绪较容易稳住。",
            medium_note="近期有时会留意对方是否冷淡或生气，在安稳与隐约担心之间来回摆动。",
            high_note="近期对关系里的风吹草动比较敏感，常会担心自己被忽略或做得不够好。",
        ),
        ExploreDimensionDef(
            id="avoidance",
            name="向内退守与保持距离（回避维度）",
            short_label="距离保护",
            protective_role="它帮助你在感到压力或不确定时先稳住独立空间，不至于轻易在情绪里失控或失去自我。",
            potential_cost="把门关得太紧时，真正需要支持的时候也较难开口求助，容易独自扛下很多负荷。",
            low_note="近期较能自然表达脆弱或向亲近的人求助，不太抗拒彼此靠得更近。",
            medium_note="近期在愿意倾诉和习惯自己消化之间保持着某种平衡，视安全感而切换。",
            high_note="近期遇到难受或冲突时更倾向自己消化、先拉开一点距离，不太习惯把软弱交给别人。",
        ),
    ),
    questions=(
        ExploreQuestion("a1", "anxiety", "当亲近的人回复慢了或语气平淡时，我容易反复猜想自己是不是哪里做错了。"),
        ExploreQuestion("a2", "avoidance", "遇到难过的事时，我更习惯自己消化，不太愿意向亲近的人开口。"),
        ExploreQuestion("a3", "anxiety", "我很担心在重要的人心里，我其实没有我想象的那么重要。"),
        ExploreQuestion("a4", "avoidance", "当别人靠得太近、想要深入了解我时，我下意识会想退开一点。"),
        ExploreQuestion("a5", "anxiety", "只要这段关系出现一点小摩擦，我就很难安心去做别的事。"),
        ExploreQuestion("a6", "avoidance", "在确实需要帮助的时候，向亲近的人求助对我来说是比较自然的。", reverse=True),
        ExploreQuestion("a7", "anxiety", "即使对方口头上说没关系，我还是经常需要反复确认才放得下心。"),
        ExploreQuestion("a8", "avoidance", "我觉得依赖别人是一件容易让人失去掌控、不太安全的事。"),
        ExploreQuestion("a9", "anxiety", "我总体上相信在意我的人不会轻易因为一次小分歧就离开我。", reverse=True),
        ExploreQuestion("a10", "avoidance", "比起一起面对不愉快，我更常选择沉默或先把话题岔开。"),
        ExploreQuestion("a11", "anxiety", "如果一段时间没有得到对方的积极回应，我容易感到莫名失落或紧张。"),
        ExploreQuestion("a12", "avoidance", "在信任的人面前展露脆弱，通常不会让我觉得太别扭。", reverse=True),
    ),
)

COPING_SCALE = ExploreScale(
    kind="coping",
    name="压力下的保护方式",
    subtitle="应对与防御反应自查（16 题 · 约 3 分钟）",
    version="1.0",
    description=(
        "回想最近遇到批评、拖延受挫、冲突或被忽视时的第一反应。"
        "每个人都会无意识启动不同的「保护方式」来缓冲不适——没有哪一种天生高级或低级，重要的是看见它帮你挡住了什么、又顺带消耗了什么。"
    ),
    options=LIKERT_OPTIONS,
    dimensions=(
        ExploreDimensionDef(
            id="action_support",
            name="行动拆解与向外求助",
            short_label="行动与求助",
            protective_role="帮你把模糊的无力感转化成可落地的下一步，并借助外部资源分担压力。",
            potential_cost="如果只顾着一直解决问题而跳过感受本身，有时会忽略自己其实已经很累。",
            low_note="最近面对卡顿时较少启动拆分或求助，可能习惯独自硬扛或暂缓行动。",
            medium_note="最近在部分压力下会尝试列清单或找人聊聊，也有时会先观望。",
            high_note="最近遇到困扰时较常通过理清步骤或向可信任的人求助来稳住局面。",
        ),
        ExploreDimensionDef(
            id="intellectualize",
            name="讲道理分析与抽身转移（理智化）",
            short_label="理智化与转移",
            protective_role="用逻辑分析和切换注意力替情绪降温，防止当下被强烈感受淹没。",
            potential_cost="长期只讲道理不碰感受时，事情看似想通了，心里那股堵或委屈却还在。",
            low_note="最近较少通过纯理性剖析或刷内容转移注意力来绕开当下情绪。",
            medium_note="最近有时会先分析对错或做点别的事缓一缓，再决定要不要面对感受。",
            high_note="最近习惯用「冷静分析、找规律或迅速转移注意力」来让自己别太难受。",
        ),
        ExploreDimensionDef(
            id="withdrawal",
            name="退回安全壳与暂缓感受（回避与抽离）",
            short_label="抽离与回避",
            protective_role="当刺激过载时按下暂停键，通过减少接触来避免二次消耗或崩溃。",
            potential_cost="退回壳里久了，原本一小步就能试探解决的事会被想象得越来越大。",
            low_note="最近面对不适时较少靠彻底躲开或假装没事来缓冲。",
            medium_note="最近在压力偏大时偶尔会想暂时关掉外界声音、先把事放一放。",
            high_note="最近一碰到难堪、冲突或大任务，很容易本能想躲起来、先拖着或当没发生。",
        ),
        ExploreDimensionDef(
            id="externalize",
            name="竖起防线与向外反击（对抗与归因）",
            short_label="对抗与防线",
            protective_role="用愤怒、挑剔或把问题归到外部来守住自尊，避免被自我否定击垮。",
            potential_cost="先竖起刺虽然护住了脆弱，但也容易让真正想靠近你的人摸不着头脑或受伤。",
            low_note="最近较少通过指责外界、冷嘲热讽或先发制人来保护自尊。",
            medium_note="最近在被戳到痛点时偶尔会先急着辩解或烦躁，事后再慢慢冷静。",
            high_note="最近感到委屈或被否定时，较快启动争辩、挑错或「都是别人问题」的硬壳防线。",
        ),
    ),
    questions=(
        ExploreQuestion("c1", "action_support", "被难题卡住时，我会试着把事情拆成一个今天就能做完的小步骤。"),
        ExploreQuestion("c2", "intellectualize", "一感到难受或委屈，我脑子会立刻开始像旁观者一样分析「为什么会这样」。"),
        ExploreQuestion("c3", "withdrawal", "面对让我压力很大的消息或任务，我常会先放着不看、不想去碰它。"),
        ExploreQuestion("c4", "externalize", "被别人指正或质疑时，我的第一反应往往是先找对方的漏洞或反驳回去。"),
        ExploreQuestion("c5", "action_support", "情绪有点乱的时候，我会找信得过的朋友或师长聊两句梳理一下。"),
        ExploreQuestion("c6", "intellectualize", "我觉得与其表露情绪，不如冷静下来用道理把事情讲清楚更体面。"),
        ExploreQuestion("c7", "withdrawal", "出现冲突前兆时，我倾向迅速退出对话或干脆关掉社交联系，假装没事。"),
        ExploreQuestion("c8", "externalize", "遇到糟糕结果时，我很容易先觉得「主要是环境或别人的问题」。"),
        ExploreQuestion("c9", "action_support", "就算心情不好，我也较容易先给自己安排一点具体的照顾（如吃饭、散步或求助）。"),
        ExploreQuestion("c10", "intellectualize", "心情烦躁时，我会马上去看剧、刷信息或学新东西，好让自己没空去感受难过。"),
        ExploreQuestion("c11", "withdrawal", "有些事越重要，我越容易在临门一脚时感到麻木或拖延不动。"),
        ExploreQuestion("c12", "externalize", "感到受委屈时，我可能会用冷言冷语或发脾气来让对方知道不好惹。"),
        ExploreQuestion("c13", "action_support", "面对不确定的变化，我能主动搜集真实信息或问清规则，减少瞎猜。"),
        ExploreQuestion("c14", "intellectualize", "别人问我「现在感受怎么样」时，我常常回答出的是一大段原因分析而不是感受。"),
        ExploreQuestion("c15", "withdrawal", "在让我感到不自在的聚会或讨论里，我往往像按了静音键一样把自己抽离出去。"),
        ExploreQuestion("c16", "externalize", "当内心其实有点害怕被否定，我表面上反而容易表现出强硬或满不在乎。"),
    ),
)

EXPLORE_SCALES: tuple[ExploreScale, ...] = (ATTACHMENT_SCALE, COPING_SCALE)
_SCALE_MAP: dict[str, ExploreScale] = {scale.kind: scale for scale in EXPLORE_SCALES}


def list_explore_scales() -> list[ExploreScale]:
    return list(EXPLORE_SCALES)


def get_explore_scale(kind: str) -> ExploreScale | None:
    return _SCALE_MAP.get(kind.strip().lower())
