from app.scales.base import Band, Option, Question, Scale

GAD_OPTIONS = (
    Option("完全没有", 0),
    Option("有几天", 1),
    Option("一半以上天数", 2),
    Option("几乎每天", 3),
)

GAD7 = Scale(
    id="gad7",
    name="GAD-7 焦虑症筛查量表",
    version="1.0",
    description="在过去两周内，以下问题困扰您的频率是多少？",
    questions=(
        Question("q1", "感到紧张、焦虑或急切", GAD_OPTIONS),
        Question("q2", "不能够停止或控制担忧", GAD_OPTIONS),
        Question("q3", "对各种各样的事情担忧过多", GAD_OPTIONS),
        Question("q4", "很难放松下来", GAD_OPTIONS),
        Question("q5", "由于不安而无法静坐", GAD_OPTIONS),
        Question("q6", "变得容易烦恼或急躁", GAD_OPTIONS),
        Question("q7", "感到似乎将有可怕的事情发生而害怕", GAD_OPTIONS),
    ),
    bands=(
        Band(0, 4, "无/最低"),
        Band(5, 9, "轻度"),
        Band(10, 14, "中度"),
        Band(15, 21, "重度"),
    ),
)
