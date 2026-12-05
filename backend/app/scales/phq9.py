from app.scales.base import Band, Option, Question, Scale

PHQ_OPTIONS = (
    Option("完全没有", 0),
    Option("有几天", 1),
    Option("一半以上天数", 2),
    Option("几乎每天", 3),
)

PHQ9 = Scale(
    id="phq9",
    name="PHQ-9 抑郁症筛查量表",
    version="1.0",
    description="在过去两周内，以下问题困扰您的频率是多少？",
    questions=(
        Question("q1", "做事时提不起劲或没有兴趣", PHQ_OPTIONS),
        Question("q2", "感到心情低落、沮丧或绝望", PHQ_OPTIONS),
        Question("q3", "入睡困难、睡不安稳或睡眠过多", PHQ_OPTIONS),
        Question("q4", "感觉疲倦或没有活力", PHQ_OPTIONS),
        Question("q5", "食欲不振或吃太多", PHQ_OPTIONS),
        Question("q6", "觉得自己很糟，或觉得自己很失败，或让自己或家人失望", PHQ_OPTIONS),
        Question("q7", "对事物专注有困难，例如阅读报纸或看电视时", PHQ_OPTIONS),
        Question(
            "q8",
            "动作或说话速度缓慢到别人已经察觉，或正好相反——烦躁或坐立不安、动来动去的情况更胜于平常",
            PHQ_OPTIONS,
        ),
        Question("q9", "有不如死掉或用某种方式伤害自己的念头", PHQ_OPTIONS),
    ),
    bands=(
        Band(0, 4, "无/最低"),
        Band(5, 9, "轻度"),
        Band(10, 14, "中度"),
        Band(15, 19, "中重度"),
        Band(20, 27, "重度"),
    ),
    crisis_question_id="q9",
)
