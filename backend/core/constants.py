"""Shared constants used across the backend."""

import os

DEFAULT_PROVINCE_ID = 1  # 云南省（当前唯一支持省份，后续 multi-province 时由配置/用户选择覆盖）

# 项目根目录：自动推导，避免硬编码绝对路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 源文档根目录（PDF/PNG）：默认搜索项目 data/，可用环境变量覆盖
# 设置方式: set SOURCE_DOC_ROOT=E:\高考数据收集
SOURCE_DOC_ROOT = os.environ.get("SOURCE_DOC_ROOT") or PROJECT_ROOT

# 省/市映射：用于 location 筛选 — 输入省名时映射到该省主要城市
PROVINCE_CITIES = {
    "云南": ["昆明", "大理", "曲靖", "楚雄", "玉溪", "蒙自"],
    "北京": ["北京"],
    "上海": ["上海"],
    "天津": ["天津"],
    "重庆": ["重庆"],
    "江苏": ["南京"],
    "浙江": ["杭州"],
    "四川": ["成都"],
    "湖北": ["武汉"],
    "陕西": ["西安"],
    "广东": ["广州", "深圳"],
    "贵州": ["贵阳"],
    "黑龙江": ["哈尔滨"],
}

# 学科门类代码映射
DISCIPLINE_MAP = {
    "01": "哲学", "02": "经济学", "03": "法学", "04": "教育学",
    "05": "文学", "06": "历史学", "07": "理学", "08": "工学",
    "09": "农学", "10": "医学", "12": "管理学", "13": "艺术学",
    "14": "交叉学科",
}

# 位次分桶区间（末尾区间上限由调用方根据数据动态填充）
_RANK_BUCKETS = [
    (0, 1000), (1001, 5000), (5001, 10000),
    (10001, 20000), (20001, 30000), (30001, 50000),
    (50001, 100000), (100001, 200000),
]


def get_rank_buckets(max_rank: int) -> list[tuple[int, int]]:
    """Return rank distribution buckets with the last bucket bounded by max_rank."""
    return _RANK_BUCKETS + [(200001, max_rank)]
