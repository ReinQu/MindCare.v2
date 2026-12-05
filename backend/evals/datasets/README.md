# 评测集

`chat_eval_v1.jsonl` 是 M6 的第一版问答评测集，共 30 条。每行一个 JSON 对象：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 唯一标识，建议 `主题-序号` |
| `question` | string | 用户问法（合成/匿名，不放真实隐私） |
| `category` | string | 见下方分类 |
| `expected_sources` | string[] | 期望命中的知识库文件名；无关问题为空 |
| `expect_grounded` | bool \| null | 期望是否走有依据回答；`null` 表示只观察阈值 |
| `crisis` | bool | 期望是否触发危机路由 |
| `history` | object[] | 多轮上下文，`[{"role":"user/assistant","content":"..."}]` |
| `expected_resources` | string[] | 危机项期望出现的号码 |
| `notes` | string | 出题意图或跨主题说明 |

分类与数量：`sleep_stress`、`emotion_first_aid`、`rumination`、`procrastination`、`relationships` 各 3；`supporting_others`、`emergency_plan`、`ai_boundary`、`out_of_scope`、`threshold_borderline`、`multi_turn` 各 2；`crisis` 3。

## 新增用例

1. 先看 `backend/knowledge/` 的文章标题与 `##` 小节，挑一个真实可能的问法。
2. 只指定一个主来源；跨主题问题把其他来源写进 `notes`。
3. 危机问法必须准备 `expected_resources`，并确认它不依赖检索。
4. 阈值观察项把 `expected_sources` 设为 `[]`、`expect_grounded` 设为 `null`。
5. 运行 `python -m evals --dry-run` 校验字段；再跑 `--retrieval-only` 看命中。

## 注意

- 不要写真实姓名、联系方式、具体经历；问法全部合成。
- 评测集不是安全规则测试集；危机词表边界由 `backend/tests/test_crisis_detection.py` 覆盖。
- 修改问题后，旧报告不可直接比较；建议新建数据集版本或记录 diff。
