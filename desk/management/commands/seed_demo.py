"""Install fictional, local-only records. Safe to call again on every demo launch."""

from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from desk.models import DemoAccount, Resource, Seat

# Each record contains an original short reading rather than a remote subscription.
CATALOG = [
    (
        "算法设计与分析",
        "计算机科学",
        "book",
        "启明大学出版社",
        "wave",
        8,
        120,
        3,
        "从分治、贪心到动态规划，理解如何为实际问题选择合适的算法。",
        "从一个最短的问题开始\n如何判断两组已排序的数据中有没有相同的数字？依次比较每一对数据当然可行，但这样浪费了已有的顺序。把两个指针分别放在两组数据的开头，比较它们指向的数。只要两数不同，就向前移动数值较小的那一侧。\n\n为什么不会错过答案？\n如果左侧数字更小，右侧尚未检查的所有数字都不会比它小。此时可以安全排除这个数字。每次操作至少前进一个位置，因此两组数据长度分别为 m 和 n 时，最多只用 m + n 次比较。\n\n试一试\n给定有序表 [1, 4, 5, 8] 和 [2, 3, 5, 6]，画出两支指针的移动轨迹。若要找出全部重复值，遇到相等数字时应该如何移动指针？",
    ),
    (
        "建筑与城市",
        "建筑学",
        "journal",
        "城市空间研究社",
        "arch",
        5,
        60,
        5,
        "本期关注城市中的公共空间，探讨尺度、光线和步行体验的关系。",
        "街角的停留时间\n转角多出的一片树荫，可能比一座宽阔的广场更能吸引行人停留。设计者可以从人们实际选择的站位观察空间的边界。\n\n观察方法\n在相同位置分别记录早晨、午间、傍晚的通行和停留人数。把观测结果叠加在日照图上，再标出座椅、檐下和临街商店的位置。只记录人数与空间特征，无需记录个人身份。\n\n研究延伸\n如果雨天的人流转向沿街连廊，判断原因时应同时考虑通达性、遮蔽和临时活动。",
    ),
    (
        "全球气候数据集",
        "地球科学",
        "database",
        "地球观测中心",
        "field",
        10,
        90,
        2,
        "通过示例观测记录，了解地表气温、降水与气候异常值的计算方式。",
        "观测表 · 练习数据\n以下为教学用模拟值。字段依次为站点、月份、气温均值与降水量。\n\n站点 A    五月    17.8 °C    48 mm\n站点 A    六月    22.3 °C    75 mm\n站点 B    五月    14.1 °C    31 mm\n站点 B    六月    20.2 °C    62 mm\n\n从数据到判断\n比较两地升温幅度时，应先对每个站点分别做差。图表上若把温度和降水相加将失去物理含义。尝试将两项指标分开展示，并在图注中保留单位。",
    ),
    (
        "设计心理学",
        "艺术设计",
        "book",
        "知行出版社",
        "form",
        6,
        60,
        5,
        "用日常交互案例理解人的感知、反馈和产品设计之间的联系。",
        "看见下一步\n一个合适的动作提示可以让人立刻判断下一步该做什么。比如门上的横向推板暗示可以向前推，而细长握把暗示向后拉。\n\n反馈的时机\n当一个任务需要很长时间，用户需要在动作发生后立即得到确认，并在等待期间看到可信的进度和可用的退出方式。\n\n练习\n观察一台校园自助设备，记录它要求用户记住的三件事。尝试把其中一件改成界面上随时可见的信息。",
    ),
    (
        "天文学导论",
        "物理学",
        "course",
        "星野开放课堂",
        "orbit",
        4,
        45,
        0,
        "从肉眼观测出发认识恒星、行星和卫星的相对运动。",
        "第一课 · 用影子校准方向\n在平坦地面竖起一支直杆，记录一天中多个时刻杆顶影子的位置。当地太阳时正午附近，影子的长度达到当天的最小值。\n\n实验要点\n保持直杆位置与高度不变。用一张大纸标出影子末端，并注明日期和记录时间。避免直视太阳。\n\n思考\n为什么钟表上的十二点与测量出来的太阳正午有时不一致？试着从时区和所在经度两个方面解释。",
    ),
    (
        "自然科学前沿",
        "生命科学",
        "journal",
        "自然与科学编辑部",
        "plant",
        3,
        90,
        1,
        "从植物的叶片与根系出发，观察水分、光照和物种适应性的关联。",
        "一片叶子的尺度\n同一棵树上的叶片也可能拥有不同特征。树冠外侧叶片通常受到更多直射光，内侧则主要接收散射光。\n\n采样建议\n用照片测量叶片的面积时，在同一平面放置尺寸已知的参照物。选择不同方向、不同高度的样本，并注明哪些样本来自同一株植物。\n\n解释限度\n只在一天内观察一棵树，通常不足以断言一个物种的普遍特性。说明采样范围也是可靠研究的一部分。",
    ),
    (
        "深度学习基础",
        "人工智能",
        "course",
        "启明公开课",
        "graph",
        6,
        45,
        4,
        "从拟合一条直线到训练小型网络，理解损失函数、梯度与泛化。",
        "训练和检验\n把数据分成训练、验证和测试三部分。训练集帮助模型学习，验证集用于选择方法，测试集用于最后的评估。\n\n一个容易忽略的细节\n如果同一对象的多张相似图片落在训练集和测试集，测试结果就可能过于乐观。先按对象分组再划分，通常更接近模型未来面对的情形。\n\n课堂练习\n为植物识别任务设计一个划分方案，试着说明它如何避免相同植株在不同集合中重复出现。",
    ),
    (
        "山川地理图志",
        "地理学",
        "book",
        "远方地图出版社",
        "sun",
        4,
        120,
        4,
        "从地形剖面和等高线出发，解读河谷、冲积平原和山地聚落。",
        "沿河而行\n一条河流可能在山地切割出深窄河谷，再在地势平缓处逐渐形成蜿蜒河道。沿途地势变化与水流搬运、沉积共同塑造了河谷的形态。\n\n读图\n在同一等高距的地形图上，相邻等高线越密集，坡度通常越大。沿着等高线与河道的交点观察高度变化，可以辨认河流的大致方向。",
    ),
    (
        "工程材料数据库",
        "材料科学",
        "database",
        "工学数据中心",
        "rings",
        3,
        30,
        0,
        "材料密度、热性能及适用条件的练习数据与字段说明。",
        "比较相同体积的材料\n示例数据按名称、密度列出，单位为克每立方厘米。\n铝    2.70\n铜    8.96\n铁    7.87\n\n体积乘以密度可估算质量。材料实际性能与温度、纯度和生产方式有关，上述数据仅供课堂练习，不用于工程选型。",
    ),
    (
        "古典艺术与文明",
        "艺术史",
        "book",
        "人文书局",
        "column",
        5,
        120,
        0,
        "以建筑构件和城市遗迹为线索，比较古典艺术的构图与比例。",
        "柱廊中的节奏\n等距排列的柱子重复形成明暗相间的竖向节奏。观察者向前行走时，柱子之间显露的景色不断变化，静止的建筑也产生了时间感。\n\n练习\n尝试从入口和侧面分别画一张简图。对照两张图中柱间距离看起来的差异，并寻找透视变化的规律。",
    ),
    (
        "流体力学研究",
        "工程力学",
        "journal",
        "工程科学编辑部",
        "flow",
        6,
        60,
        0,
        "从流线图入手，认识流体在不同形状边界附近的运动特征。",
        "可视化流动\n流线在每一点的切向与当地瞬时速度方向一致。若流动随时间变化，单个粒子的实际运动轨迹与某一个时刻的流线可能并不重合。\n\n阅读实验图像时，请区分瞬时速度场和长时间曝光取得的染料踪迹。",
    ),
    (
        "星空观测档案",
        "天文学",
        "database",
        "星野观测站",
        "sky",
        2,
        30,
        0,
        "恒星观测日志示例，涵盖记录时间、观测位置与天空条件。",
        "观测日志\n日期和时间采用相同的时区，位置记录到城市尺度。每条记录包含云量、月相和附近照明。\n\n练习记录\n观测点 A    20:15    少云    肉眼可见星数 16\n观测点 B    20:45    晴朗    肉眼可见星数 28\n\n读数来自模拟场景。比较两个观测点之前，应先考虑时间和天气的差异。",
    ),
]


class Command(BaseCommand):
    help = "Create a local demonstration library if this database is empty."

    @transaction.atomic
    def handle(self, *args, **options):
        if DemoAccount.objects.exists():
            return
        if User.objects.exists() or Resource.objects.exists():
            raise CommandError("数据库已有用户或馆藏，未写入演示数据。")
        people = [
            ("lin", "林晓", False),
            ("chen", "陈宇", False),
            ("zhou", "周宁", False),
            ("lib", "许老师", True),
        ]
        accounts = {}
        for code, display, staff in people:
            user = User.objects.create_user(
                username=f"demo_{code}", first_name=display, is_staff=staff
            )
            DemoAccount.objects.create(user=user, code=code)
            accounts[code] = user
        readers = [
            User.objects.create_user(username=f"sample_{i}", first_name=f"样例读者 {i}")
            for i in range(1, 6)
        ]
        now = timezone.localtime().replace(second=0, microsecond=0)
        for i, (name, subject, kind, pub, cover, cap, duration, used, summary, body) in enumerate(
            CATALOG
        ):
            start = now + timedelta(days=3) if i == 10 else now - timedelta(days=28)
            end = now - timedelta(days=1) if i == 11 else now + timedelta(days=365)
            r = Resource.objects.create(
                title=name,
                subject=subject,
                publisher=pub,
                kind=kind,
                capacity=cap,
                duration=duration,
                valid_from=start,
                valid_until=end,
                cover=cover,
                summary=summary,
                body=body,
            )
            for j in range(used):
                t = now - timedelta(minutes=(j + 1) * 2)
                holder = accounts["chen"] if i == 1 and j == 0 else readers[j]
                Seat.objects.create(
                    user=holder,
                    resource=r,
                    started_at=t,
                    expires_at=t + timedelta(minutes=duration),
                )
        self.stdout.write(self.style.SUCCESS("已创建演示账号和 12 项原创示例资源。"))
