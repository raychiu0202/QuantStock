"""Universe 股票池测试。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from qs.commons.types import Symbol
from qs.market.universe import CustomUniverse, IndexUniverse


class TestIndexUniverse:
    def test_init_invalid_code(self) -> None:
        with pytest.raises(ValueError, match="无效指数代码"):
            IndexUniverse("")

    def test_init_invalid_code_length(self) -> None:
        with pytest.raises(ValueError, match="无效指数代码"):
            IndexUniverse("123")

    def test_name_hs300(self) -> None:
        u = IndexUniverse("000300")
        assert u.name == "沪深300"

    def test_name_zz500(self) -> None:
        u = IndexUniverse("000905")
        assert u.name == "中证500"

    def test_name_unknown_index(self) -> None:
        u = IndexUniverse("000001")
        assert "000001" in u.name

    def test_symbols_from_akshare(self) -> None:
        mock_df = MagicMock()
        mock_df.__getitem__ = MagicMock(
            return_value=MagicMock(tolist=MagicMock(return_value=["600519", "000858", "601318"]))
        )

        with patch("qs.market.universe.akshare.index_stock_cons_csindex", return_value=mock_df):
            u = IndexUniverse("000300")
            syms = u.symbols()
            assert len(syms) == 3
            assert syms[0] == Symbol("600519")

    def test_symbols_cached(self) -> None:
        mock_df = MagicMock()
        mock_df.__getitem__ = MagicMock(
            return_value=MagicMock(tolist=MagicMock(return_value=["600519", "000858"]))
        )

        with patch(
            "qs.market.universe.akshare.index_stock_cons_csindex", return_value=mock_df
        ) as mock_api:
            u = IndexUniverse("000300")
            u.symbols()
            u.symbols()  # 第二次应使用缓存
            assert mock_api.call_count == 1

    def test_invalidate_cache(self) -> None:
        mock_df = MagicMock()
        mock_df.__getitem__ = MagicMock(
            return_value=MagicMock(tolist=MagicMock(return_value=["600519"]))
        )

        with patch(
            "qs.market.universe.akshare.index_stock_cons_csindex", return_value=mock_df
        ) as mock_api:
            u = IndexUniverse("000300")
            u.symbols()
            u.invalidate_cache()
            u.symbols()
            assert mock_api.call_count == 2

    def test_size(self) -> None:
        mock_df = MagicMock()
        mock_df.__getitem__ = MagicMock(
            return_value=MagicMock(tolist=MagicMock(return_value=["600519", "000858", "601318"]))
        )

        with patch("qs.market.universe.akshare.index_stock_cons_csindex", return_value=mock_df):
            u = IndexUniverse("000300")
            assert u.size == 3


class TestCustomUniverse:
    def test_basic(self) -> None:
        u = CustomUniverse(["600519", "000858"])
        assert len(u.symbols()) == 2
        assert u.name == "自定义"

    def test_custom_name(self) -> None:
        u = CustomUniverse(["600519"], universe_name="白酒")
        assert u.name == "白酒"

    def test_size(self) -> None:
        u = CustomUniverse(["600519", "000858", "601318"])
        assert u.size == 3

    def test_symbols_returns_copy(self) -> None:
        u = CustomUniverse(["600519"])
        s1 = u.symbols()
        s2 = u.symbols()
        assert s1 is not s2

    def test_accepts_symbol_type(self) -> None:
        u = CustomUniverse([Symbol("600519"), Symbol("000858")])
        assert u.size == 2


class TestPredefinedUniverses:
    def test_hs300(self) -> None:
        from qs.market.universe import HS300

        u = HS300()
        assert isinstance(u, IndexUniverse)
        assert u.index_code == "000300"

    def test_zz500(self) -> None:
        from qs.market.universe import ZZ500

        u = ZZ500()
        assert isinstance(u, IndexUniverse)
        assert u.index_code == "000905"
