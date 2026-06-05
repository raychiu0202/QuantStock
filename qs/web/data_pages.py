"""数据管理页面——数据下载 + 因子计算 + 存储统计。

路由: /data, /api/data/download, /api/data/batch, /api/data/compute-factors

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from threading import Thread

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse
from pandas import read_parquet

from qs.commons.types import Symbol
from qs.storage.paths import StoragePath
from qs.web.nav import _SEARCH_SELECT_JS, _SHARED_CSS, _build_nav, _build_search_select

router = APIRouter()

# ---------------------------------------------------------------------------
# 股票名称缓存（akshare → 内存，首次加载 ~6s，缓存 6 小时）
# ---------------------------------------------------------------------------

_STOCK_NAMES: dict[str, str] = {}
_STOCK_NAMES_TS: float = 0
_STOCK_NAMES_TTL = 6 * 3600


def _get_stock_name(code: str) -> str:
    names = _load_stock_names()
    return names.get(code, "")


def _get_stock_names_batch(codes: list[str]) -> dict[str, str]:
    names = _load_stock_names()
    return {c: names.get(c, "") for c in codes}


def _load_stock_names() -> dict[str, str]:
    global _STOCK_NAMES, _STOCK_NAMES_TS
    if _STOCK_NAMES and (time.time() - _STOCK_NAMES_TS) < _STOCK_NAMES_TTL:
        return _STOCK_NAMES
    try:
        import akshare as ak

        df = ak.stock_info_a_code_name()
        _STOCK_NAMES = dict(zip(df["code"], df["name"], strict=False))
        _STOCK_NAMES_TS = time.time()
    except Exception:
        pass
    return _STOCK_NAMES


def _market_board(code: str) -> str:
    """从代码推导板块。"""
    if code.startswith(("688",)):
        return "科创板"
    if code.startswith(("300", "301")):
        return "创业板"
    if code.startswith(("000", "001", "002", "003")):
        return "深主板"
    if code.startswith(("600", "601", "603", "605")):
        return "沪主板"
    if code.startswith("5"):
        return "ETF"
    return "其他"


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def _scan_directory(directory: Path) -> list[dict[str, float | int | str]]:
    """扫描目录中的 Parquet 文件，提取摘要信息。"""
    if not directory.exists():
        return []

    files = sorted(directory.glob("*.parquet"))
    results: list[dict[str, float | int | str]] = []

    for f in files:
        sym = f.name.split("_")[0]

        rows = 0
        date_range = "-"
        try:
            df = read_parquet(f, columns=[])
            rows = len(df)
        except Exception:
            pass

        try:
            df_head = read_parquet(f, columns=["date"] if rows > 0 else None)
            if "date" in df_head.columns and len(df_head) > 0:
                first = str(df_head["date"].iloc[0])[:10]
                last = str(df_head["date"].iloc[-1])[:10]
                date_range = f"{first} ~ {last}"
        except Exception:
            pass

        results.append({"symbol": sym, "rows": rows, "date_range": date_range})

    return results


def _get_available_symbols() -> list[str]:
    """获取已下载原始数据的标的列表。"""
    paths = StoragePath()
    raw_dir = Path(str(paths.raw_dir))
    if not raw_dir.exists():
        return []
    return sorted(f.name.split("_")[0] for f in raw_dir.glob("*.parquet"))


# ---------------------------------------------------------------------------
# 主页面（所有表单合并到一页）
# ---------------------------------------------------------------------------


@router.get("/data", response_class=HTMLResponse)
async def data_page() -> str:
    """数据管理——所有操作在一个页面完成。"""
    paths = StoragePath()

    raw_data = _scan_directory(Path(str(paths.raw_dir)))
    factor_data = _scan_directory(Path(str(paths.factors_dir)))

    nav = _build_nav("/data")

    # 合并行情和因子状态
    raw_map = {str(d["symbol"]): d for d in raw_data}
    factor_map = {str(d["symbol"]): d for d in factor_data}
    all_symbols = sorted(set(raw_map) | set(factor_map))

    name_map = _get_stock_names_batch(all_symbols)

    n_ready = 0
    rows_html = ""
    for sym in all_symbols:
        rd = raw_map.get(sym)
        fd = factor_map.get(sym)
        name = name_map.get(sym, "")
        board = _market_board(sym)

        name_cell = (
            f"{name}<br><span class='text-muted'>{sym} · {board}</span>"
            if name
            else f"{sym} · {board}"
        )

        date_range = rd["date_range"] if rd and rd["date_range"] != "-" else "—"

        if fd:
            status = '<span class="positive">✅ 可分析</span>'
            n_ready += 1
        elif rd:
            status = '<span style="color:#f97316">⏳ 待计算</span>'
        else:
            status = '<span class="text-muted">—</span>'

        rows_html += f"<tr><td>{name_cell}</td><td>{date_range}</td><td>{status}</td></tr>"

    n_total = len(all_symbols)

    # 指标卡片
    metrics = f"""
    <div class="card metrics">
      <div class="metric"><div class="value">{n_total}</div>
        <div class="label">已下载股票</div></div>
      <div class="metric"><div class="value">{n_ready}</div>
        <div class="label">可分析</div></div>
    </div>"""

    # 空状态
    empty_note = ""
    if not all_symbols:
        empty_note = """
        <div class="card" style="text-align:center;color:#64748b;padding:3rem">
          <p style="font-size:1.1rem;margin-bottom:1rem">还没有下载任何数据</p>
          <p>在上方输入股票代码下载，或批量下载沪深300</p>
        </div>"""

    # 数据表格
    table_html = ""
    if all_symbols:
        table_html = f"""
        <div class="card">
          <table>
          <tr><th>股票</th><th>数据范围</th><th>分析状态</th></tr>
          <tbody id="stock-table" data-paginate="20">{rows_html}</tbody>
          </table>
        </div>"""

    # 可搜索标的下拉选项（供计算因子用）
    raw_syms = _get_available_symbols()
    sym_opts = [(s, s) for s in raw_syms]
    sym_select = _build_search_select("compute-symbol", sym_opts, placeholder="输入代码搜索...")

    # 已有数据概览（股票池状态）
    raw_symbols_set = {str(d["symbol"]) for d in raw_data}
    factor_symbols_set = {str(d["symbol"]) for d in factor_data}

    def _pool_status(pool_symbols: list[str]) -> tuple[str, str]:
        r = [s for s in pool_symbols if s in raw_symbols_set]
        f = [s for s in pool_symbols if s in factor_symbols_set]
        rt = f"{len(r)}/{len(pool_symbols)}" if r else "0"
        ft = f"{len(f)}/{len(pool_symbols)}" if f else "0"
        return rt, ft

    try:
        from qs.market.universe import HS300, ZZ500

        hs_r, hs_f = _pool_status([str(s) for s in HS300().symbols()])
        zz_r, zz_f = _pool_status([str(s) for s in ZZ500().symbols()])
    except Exception:
        hs_r = zz_r = str(len(raw_symbols_set))
        hs_f = zz_f = str(len(factor_symbols_set))

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>数据管理 — qs</title>
<style>{_SHARED_CSS}
.result-area {{ margin-top:0.5rem }}
</style></head><body>
{nav}

<!-- 下载单股 -->
<div class="card">
  <h3>下载单股数据</h3>
  <div style="display:flex;gap:0.8rem;margin-top:0.8rem;align-items:flex-end">
    <div style="flex:1"><label>股票代码</label>
      <input type="text" id="dl-symbol" placeholder="如 600519" value=""></div>
    <div><label>起始日</label>
      <input type="date" id="dl-start" value="2020-01-01"></div>
    <div><label>结束日</label>
      <input type="date" id="dl-end" value="2025-12-31"></div>
    <div><label>&nbsp;</label>
      <button onclick="doDownload()">下载</button></div>
  </div>
  <div id="dl-result" class="result-area"></div>
</div>

<!-- 批量下载 -->
<div class="card">
  <h3>批量下载</h3>
  <table style="margin-bottom:0.8rem">
    <tr><th>股票池</th><th>已下载</th><th>已计算分析数据</th></tr>
    <tr><td>沪深300（~300只）</td><td>{hs_r}</td><td>{hs_f}</td></tr>
    <tr><td>中证500（~500只）</td><td>{zz_r}</td><td>{zz_f}</td></tr>
  </table>
  <div style="display:flex;gap:0.8rem;align-items:flex-end">
    <div><label>股票池</label>
      <select id="batch-universe">
        <option value="hs300">沪深300</option>
        <option value="zz500">中证500</option>
      </select></div>
    <div><label>起始日</label>
      <input type="date" id="batch-start" value="2020-01-01"></div>
    <div><label>结束日</label>
      <input type="date" id="batch-end" value="2025-12-31"></div>
    <div><label>&nbsp;</label>
      <button onclick="doBatch()">开始下载</button></div>
  </div>
  <div id="batch-result" class="result-area"></div>
</div>

<!-- 计算分析数据 -->
<div class="card">
  <h3>计算分析数据</h3>
  <div style="display:flex;gap:0.8rem;align-items:flex-end">
    <div style="flex:1"><label>选择股票</label>{sym_select}</div>
    <div><label>&nbsp;</label>
      <button onclick="doCompute()">计算</button></div>
  </div>
  <div id="compute-result" class="result-area"></div>
</div>

{metrics}
{empty_note}
{table_html}

<div class="page-help">
<h4>页面说明</h4>
<ul>
<li><b>下载单股</b>：输入 A 股代码下载历史数据（如 600519=贵州茅台）</li>
<li><b>批量下载</b>：一键下载沪深300或中证500全部股票（约 3~5 分钟，重新下载会覆盖）</li>
<li><b>计算分析数据</b>：下载后需点击计算，系统从行情数据中提炼 14 个分析指标</li>
<li><b>可分析</b>：表示这只股票的数据已齐全，可以用来做回测、因子分析、ML 选股</li>
<li><b>待计算</b>：已下载行情数据但还没计算分析指标，需点击上方「计算」按钮</li>
</ul>
</div>

<script>
function doDownload() {{
  const sym = document.getElementById('dl-symbol').value.trim();
  if (!sym) {{ alert('请输入股票代码'); return; }}
  const el = document.getElementById('dl-result');
  el.innerHTML = '<span class="text-muted">下载中...</span>';
  const params = new URLSearchParams({{
    symbol: sym,
    start: document.getElementById('dl-start').value,
    end: document.getElementById('dl-end').value
  }});
  fetch('/api/data/download?' + params)
    .then(r => r.json())
    .then(d => {{
      if (d.error) {{
        el.innerHTML = '<div class="alert alert-error">' + d.error + '</div>';
      }} else {{
        location.reload();
      }}
    }})
    .catch(e => {{ el.innerHTML = '<div class="alert alert-error">下载失败: ' + e + '</div>'; }});
}}

function doBatch() {{
  const el = document.getElementById('batch-result');
  el.innerHTML = '<span class="text-muted">启动中...</span>';
  const params = new URLSearchParams({{
    universe: document.getElementById('batch-universe').value,
    start: document.getElementById('batch-start').value,
    end: document.getElementById('batch-end').value
  }});
  fetch('/api/data/batch/start?' + params)
    .then(r => r.json())
    .then(d => {{
      if (d.error) {{ el.innerHTML = '<div class="alert alert-error">' + d.error + '</div>'; return; }}
      const tid = d.task_id;
      el.innerHTML = '<div id="batch-progress"></div>';
      pollBatch(tid);
    }})
    .catch(e => {{ el.innerHTML = '<div class="alert alert-error">启动失败: ' + e + '</div>'; }});
}}

function pollBatch(tid) {{
  const el = document.getElementById('batch-progress');
  fetch('/api/data/batch/progress?task_id=' + tid)
    .then(r => r.json())
    .then(d => {{
      const pct = d.pct || 0;
      let html = '<div class="progress-bar" style="background:#e5e7eb;border-radius:6px;'
        + 'height:24px;margin:0.5rem 0"><div style="background:#1a56db;height:100%;'
        + 'border-radius:6px;transition:width 0.3s;display:flex;align-items:center;'
        + 'justify-content:center;color:#fff;font-size:0.8rem;font-weight:600;'
        + 'width:' + pct + '%">' + pct + '%</div></div>';
      html += '<p>已处理 <b>' + d.done + '</b> / ' + d.total
        + ' &nbsp;|&nbsp; 成功 <b class="positive">' + d.success + '</b>'
        + ' &nbsp;|&nbsp; 失败 <b class="negative">' + d.failed + '</b>';
      if (d.current) html += ' &nbsp;|&nbsp; 当前: ' + d.current;
      html += '</p>';
      if (d.status === 'done') {{
        html += '<div class="alert alert-success" style="margin-top:0.5rem">'
          + '下载完成！成功 ' + d.success + ' 只，失败 ' + d.failed + ' 只'
          + '</div>';
          setTimeout(function() {{ location.reload(); }}, 1500);
      }}
      el.innerHTML = html;
      if (d.status !== 'done') setTimeout(function() {{ pollBatch(tid); }}, 2000);
    }});
}}

function doCompute() {{
  const sym = document.querySelector('[name="compute-symbol"]');
  if (!sym || !sym.value) {{ alert('请选择股票'); return; }}
  const el = document.getElementById('compute-result');
  el.innerHTML = '<span class="text-muted">计算中...</span>';
  const params = new URLSearchParams({{ symbol: sym.value }});
  fetch('/api/data/compute-factors?' + params)
    .then(r => r.json())
    .then(d => {{
      if (d.error) {{
        el.innerHTML = '<div class="alert alert-error">' + d.error + '</div>';
      }} else {{
        location.reload();
      }}
    }})
    .catch(e => {{ el.innerHTML = '<div class="alert alert-error">计算失败: ' + e + '</div>'; }});
}}
</script>
{_SEARCH_SELECT_JS}
</body></html>"""


# ---------------------------------------------------------------------------
# API 端点（供页面 JavaScript 调用）
# ---------------------------------------------------------------------------


@router.get("/api/data/download")
async def api_data_download(
    symbol: str = Query(...),
    start: str = Query("2020-01-01"),
    end: str = Query("2025-12-31"),
) -> dict:
    """下载单股数据（API）。"""
    from qs.market.loaders.baostock_loader import BaoStockDataLoader
    from qs.market.types import Timeframe
    from qs.storage.parquet_store import ParquetStore
    from qs.storage.validator import DataValidator

    sym = Symbol(symbol)
    paths = StoragePath()
    raw_path = paths.raw_parquet(sym, "day")
    start_fmt = start.replace("-", "")
    end_fmt = end.replace("-", "")

    try:
        store = ParquetStore()
        validator = DataValidator()
        loader = BaoStockDataLoader(store, validator)
        df = loader.download_and_store(symbol, Timeframe.DAY, start_fmt, end_fmt, raw_path)
        return {"message": f"下载完成：{symbol}，共 {len(df)} 条记录"}
    except Exception as e:
        return {"error": f"下载失败：{e}"}


@router.get("/api/data/compute-factors")
async def api_compute_factors(
    symbol: str = Query(...),
) -> dict:
    """计算单股因子（API）。"""
    from qs.factor.builtin import BUILTIN_FACTORS
    from qs.factor.engine import FactorEngine
    from qs.factor.store import FactorStore
    from qs.storage.parquet_store import ParquetStore

    paths = StoragePath()
    store = ParquetStore()
    fs = FactorStore(Path(str(paths.factors_dir)))

    try:
        raw_path = paths.raw_parquet(Symbol(symbol), "day")
        df = store.load(raw_path)

        engine = FactorEngine(BUILTIN_FACTORS)
        result_df = engine.compute(df)
        fs.save(result_df, Symbol(symbol), "day")

        n = len(BUILTIN_FACTORS)
        return {"message": f"计算完成：{symbol}，{n} 个分析指标，{len(result_df)} 天数据"}
    except Exception as e:
        return {"error": f"计算失败：{e}"}


# ---------------------------------------------------------------------------
# 批量下载（后台任务 + 进度轮询）
# ---------------------------------------------------------------------------

_BATCH_TASKS: dict[str, dict] = {}


@router.get("/api/data/batch/start")
async def api_batch_start(
    universe: str = Query("hs300"),
    start: str = Query("2020-01-01"),
    end: str = Query("2025-12-31"),
) -> dict:
    """启动批量下载（API）。"""
    from qs.market.universe import HS300, ZZ500

    start_fmt = start.replace("-", "")
    end_fmt = end.replace("-", "")

    universe_map = {"hs300": HS300, "zz500": ZZ500}
    factory = universe_map.get(universe, HS300)
    uv = factory()
    sym_list = [str(s) for s in uv.symbols()]

    task_id = uuid.uuid4().hex[:8]
    _BATCH_TASKS[task_id] = {
        "status": "running",
        "total": len(sym_list),
        "done": 0,
        "success": 0,
        "failed": 0,
        "current": "",
        "failures": [],
        "error": None,
        "universe_name": uv.name,
    }

    thread = Thread(
        target=_run_batch_download,
        args=(task_id, sym_list, start_fmt, end_fmt),
        daemon=True,
    )
    thread.start()

    return {"task_id": task_id}


def _run_batch_download(
    task_id: str,
    sym_list: list[str],
    start_fmt: str,
    end_fmt: str,
) -> None:
    """后台线程：执行批量下载。"""
    from qs.market.batch_loader import BatchDataLoader

    task = _BATCH_TASKS[task_id]
    loader = BatchDataLoader(interval=0.3)

    success_count = 0
    failed_count = 0
    failures: list[tuple[str, str]] = []

    for sym in sym_list:
        task["current"] = sym
        task["done"] += 1

        try:
            from qs.commons.types import Symbol as Sym
            from qs.market.loaders.akshare_loader import AkshareDataLoader
            from qs.market.types import Timeframe
            from qs.storage.parquet_store import ParquetStore
            from qs.storage.paths import StoragePath
            from qs.storage.validator import DataValidator

            paths = StoragePath()
            store = ParquetStore()
            validator = DataValidator()
            aloader = AkshareDataLoader(store, validator)
            raw_path = paths.raw_parquet(Sym(sym), Timeframe.DAY.value)
            aloader.download_and_store(sym, Timeframe.DAY, start_fmt, end_fmt, raw_path)
            success_count += 1
        except Exception as e:
            failed_count += 1
            failures.append((sym, str(e)))

        task["success"] = success_count
        task["failed"] = failed_count

        if loader._interval > 0:
            time.sleep(loader._interval)

    task["status"] = "done"
    task["failures"] = failures


@router.get("/api/data/batch/progress")
async def api_batch_progress(task_id: str = Query("")) -> dict:
    """API: 批量下载进度查询。"""
    if not task_id or task_id not in _BATCH_TASKS:
        return {"error": "任务不存在"}
    task = _BATCH_TASKS[task_id]
    return {
        "status": task["status"],
        "total": task["total"],
        "done": task["done"],
        "success": task["success"],
        "failed": task["failed"],
        "current": task["current"],
        "pct": int(task["done"] / task["total"] * 100) if task["total"] > 0 else 0,
    }


# ---------------------------------------------------------------------------
# 兼容旧路由（重定向到 /data）
# ---------------------------------------------------------------------------


@router.get("/data/download", response_class=HTMLResponse)
async def data_download_redirect() -> str:
    return '<meta http-equiv="refresh" content="0;url=/data">'


@router.get("/data/batch", response_class=HTMLResponse)
async def data_batch_redirect() -> str:
    return '<meta http-equiv="refresh" content="0;url=/data">'


@router.get("/data/compute-factors", response_class=HTMLResponse)
async def data_compute_redirect() -> str:
    return '<meta http-equiv="refresh" content="0;url=/data">'
