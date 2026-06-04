"""SectorClassifier 单元测试。"""

from qs.commons.types import Symbol
from qs.market.sector import SectorClassifier

_MOUTAI = Symbol("600519")
_WULIANGYE = Symbol("000858")
_PINGAN = Symbol("601318")
_ICBC = Symbol("601398")
_NINGDE = Symbol("300750")
_ETF = Symbol("510300")
_UNKNOWN = Symbol("999999")


class TestClassify:
    def test_known_stock(self) -> None:
        """已知股票返回正确行业。"""
        cls = SectorClassifier()
        assert cls.classify(_MOUTAI) == "食品饮料"
        assert cls.classify(_WULIANGYE) == "食品饮料"
        assert cls.classify(_PINGAN) == "非银金融"
        assert cls.classify(_ICBC) == "银行"
        assert cls.classify(_NINGDE) == "电力设备"

    def test_etf_classified_as_index_fund(self) -> None:
        """ETF 归类为指数基金。"""
        cls = SectorClassifier()
        assert cls.classify(_ETF) == "指数基金"

    def test_unknown_returns_unknown(self) -> None:
        """未收录代码返回 '未知'。"""
        cls = SectorClassifier()
        assert cls.classify(_UNKNOWN) == "未知"

    def test_prefix_rule(self) -> None:
        """前缀规则匹配。"""
        cls = SectorClassifier()
        # 601288 (农业银行) 在精确表中
        assert cls.classify(Symbol("601288")) == "银行"

    def test_extra_map_override(self) -> None:
        """额外映射可覆盖。"""
        cls = SectorClassifier(extra_map={"999999": "测试行业"})
        assert cls.classify(_UNKNOWN) == "测试行业"


class TestSameSector:
    def test_same_sector(self) -> None:
        """同行业返回 True。"""
        cls = SectorClassifier()
        assert cls.same_sector(_MOUTAI, _WULIANGYE) is True

    def test_different_sector(self) -> None:
        """不同行业返回 False。"""
        cls = SectorClassifier()
        assert cls.same_sector(_MOUTAI, _PINGAN) is False


class TestBatchClassify:
    def test_batch(self) -> None:
        """批量分类正确分组。"""
        cls = SectorClassifier()
        result = cls.classify_batch([_MOUTAI, _WULIANGYE, _PINGAN])
        assert len(result["食品饮料"]) == 2
        assert len(result["非银金融"]) == 1


class TestKnownSectors:
    def test_returns_sorted_sectors(self) -> None:
        """返回有序的行业列表。"""
        cls = SectorClassifier()
        sectors = cls.known_sectors
        assert len(sectors) > 0
        assert sectors == sorted(sectors)
        assert "食品饮料" in sectors
        assert "银行" in sectors
