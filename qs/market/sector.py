"""SectorClassifier — 申万一级行业分类器。

根据 A 股代码前缀判断所属申万一级行业。
内置常见行业映射，未收录的代码返回 "未知"。

依赖约束（architecture §5）：
    market 可依赖 commons，不依赖其他业务模块。

使用方式::

    classifier = SectorClassifier()
    sector = classifier.classify(Symbol("600519"))  # "食品饮料"
    is_same = classifier.same_sector(Symbol("600519"), Symbol("000858"))  # True
"""

from __future__ import annotations

from qs.commons.types import Symbol

__all__ = ["SectorClassifier"]

# 申万一级行业（31 个）的 A 股代码映射
# 按代码段分类，覆盖常见股票
# fmt: off
_SECTOR_MAP: dict[str, str] = {
    # 食品饮料
    "600519": "食品饮料",  # 贵州茅台
    "000858": "食品饮料",  # 五粮液
    "000568": "食品饮料",  # 泸州老窖
    "600809": "食品饮料",  # 山西汾酒
    "002558": "食品饮料",  # 千禾味业
    # 银行
    "601398": "银行",  # 工商银行
    "601288": "银行",  # 农业银行
    "601939": "银行",  # 建设银行
    "600036": "银行",  # 招商银行
    "601328": "银行",  # 交通银行
    # 非银金融
    "601318": "非银金融",  # 中国平安
    "600030": "非银金融",  # 中信证券
    "601688": "非银金融",  # 华泰证券
    # 房地产
    "000002": "房地产",  # 万科A
    "001979": "房地产",  # 招商蛇口
    # 医药生物
    "600276": "医药生物",  # 恒瑞医药
    "000538": "医药生物",  # 云南白药
    "300760": "医药生物",  # 迈瑞医疗
    # 电子
    "002415": "电子",  # 海康威视
    "002371": "电子",  # 北方华创
    # 计算机
    "600570": "计算机",  # 恒生电子
    "002230": "计算机",  # 科大讯飞
    # 通信
    "600050": "通信",  # 中国联通
    # 交通运输
    "601111": "交通运输",  # 中国国航
    "601872": "交通运输",  # 招商港口
    # 钢铁
    "600019": "钢铁",  # 宝钢股份
    # 煤炭
    "601088": "煤炭",  # 中国神华
    # 石油石化
    "600028": "石油石化",  # 中国石化
    "601857": "石油石化",  # 中国石油
    # 电力设备
    "300750": "电力设备",  # 宁德时代
    "600438": "电力设备",  # 通威股份
    # 汽车
    "002594": "汽车",  # 比亚迪
    "600104": "汽车",  # 上汽集团
    # 家用电器
    "000651": "家用电器",  # 格力电器
    "000333": "家用电器",  # 美的集团
    # 公用事业
    "600900": "公用事业",  # 长江电力
    # 国防军工
    "600760": "国防军工",  # 中航沈飞
    # 建筑装饰
    "601668": "建筑装饰",  # 中国建筑
    # 商贸零售
    "600655": "商贸零售",  # 豫园股份
}
# fmt: on

# 按代码段快速分类（前缀规则）
_PREFIX_RULES: list[tuple[str, str]] = [
    # 银行段
    ("6013", "银行"),
    ("6012", "银行"),
    ("6019", "非银金融"),
    ("6016", "非银金融"),
]


class SectorClassifier:
    """申万一级行业分类器。

    优先查精确映射表，其次按代码前缀规则分类，最后返回 "未知"。
    """

    def __init__(self, extra_map: dict[str, str] | None = None) -> None:
        """初始化分类器。

        Args:
            extra_map: 额外的 code→sector 映射，会覆盖内置映射。
        """
        self._map = dict(_SECTOR_MAP)
        if extra_map:
            self._map.update(extra_map)

    def classify(self, symbol: Symbol) -> str:
        """查询标的所属行业。

        Args:
            symbol: A 股代码。

        Returns:
            行业名称，未收录返回 "未知"。
        """
        code = str(symbol)

        # 1. 精确匹配
        if code in self._map:
            return self._map[code]

        # 2. 前缀规则
        for prefix, sector in _PREFIX_RULES:
            if code.startswith(prefix):
                return sector

        # 3. ETF / 指数
        if code.startswith("5") or code.startswith("15"):
            return "指数基金"

        return "未知"

    def same_sector(self, a: Symbol, b: Symbol) -> bool:
        """判断两个标的是否属于同一行业。"""
        return self.classify(a) == self.classify(b)

    def classify_batch(self, symbols: list[Symbol]) -> dict[str, list[Symbol]]:
        """批量分类，返回 sector → [symbols] 映射。"""
        result: dict[str, list[Symbol]] = {}
        for sym in symbols:
            sector = self.classify(sym)
            result.setdefault(sector, []).append(sym)
        return result

    @property
    def known_sectors(self) -> list[str]:
        """返回所有已知行业名称。"""
        sectors = sorted(set(_SECTOR_MAP.values()))
        return sectors
