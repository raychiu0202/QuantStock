"""数据管理页面——展示已下载数据 + 存储统计。

路由: /data

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from pandas import read_parquet

from qs.storage.paths import StoragePath
from qs.web.nav import _SHARED_CSS, _build_nav

router = APIRouter()


def _scan_directory(directory: object, label: str) -> list[dict[str, float | int | str]]:
    """扫描目录中的 Parquet 文件，提取摘要信息。"""
    from pathlib import Path

    dir_path = Path(str(directory))
    if not dir_path.exists():
        return []

    files = sorted(dir_path.glob("*.parquet"))
    results: list[dict[str, float | int | str]] = []

    for f in files:
        sym = f.name.split("_")[0]
        size_kb: float = f.stat().st_size / 1024

        rows = 0
        date_range = "-"
        try:
            df = read_parquet(f, columns=[])
            rows = len(df)
        except Exception:
            pass

        try:
            df_head = read_parquet(f)
            if "date" in df_head.columns:
                dates = df_head["date"]
                if len(dates) > 0:
                    first = str(dates.iloc[0])[:10]
                    last = str(dates.iloc[-1])[:10]
                    date_range = f"{first} ~ {last}"
        except Exception:
            pass

        results.append(
            {
                "symbol": sym,
                "rows": rows,
                "date_range": date_range,
                "size_kb": size_kb,
            }
        )

    return results


@router.get("/data", response_class=HTMLResponse)
async def data_page() -> str:
    """数据管理页面。"""
    paths = StoragePath()

    raw_data = _scan_directory(paths.raw_dir, "原始数据")
    factor_data = _scan_directory(paths.factors_dir, "因子数据")

    # 统计
    raw_total_kb = sum(float(d["size_kb"]) for d in raw_data)
    factor_total_kb = sum(float(d["size_kb"]) for d in factor_data)
    total_mb = (raw_total_kb + factor_total_kb) / 1024

    # 原始数据表格
    raw_rows = ""
    for d in raw_data[:100]:
        raw_rows += (
            f"<tr><td>{d['symbol']}</td>"
            f"<td>{d['rows']:,}</td>"
            f"<td>{d['date_range']}</td>"
            f"<td>{d['size_kb']:.0f} KB</td></tr>"
        )
    raw_more = (
        f'<tr><td colspan="4" style="color:#888">...共 {len(raw_data)} 个文件</td></tr>'
        if len(raw_data) > 100
        else ""
    )

    # 因子数据表格
    factor_rows = ""
    for d in factor_data[:100]:
        factor_rows += (
            f"<tr><td>{d['symbol']}</td>"
            f"<td>{d['rows']:,}</td>"
            f"<td>{d['date_range']}</td>"
            f"<td>{d['size_kb']:.0f} KB</td></tr>"
        )
    factor_more = (
        f'<tr><td colspan="4" style="color:#888">...共 {len(factor_data)} 个文件</td></tr>'
        if len(factor_data) > 100
        else ""
    )

    nav = _build_nav("/data")

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>数据管理 — qs</title>
<style>{_SHARED_CSS}</style></head><body>
{nav}
<h1>数据管理</h1>

<div class="card metrics">
<div class="metric"><div class="value">{len(raw_data)}</div><div class="label">原始数据标的</div></div>
<div class="metric"><div class="value">{len(factor_data)}</div><div class="label">因子数据标的</div></div>
<div class="metric"><div class="value">{raw_total_kb / 1024:.1f} MB</div><div class="label">原始数据大小</div></div>
<div class="metric"><div class="value">{total_mb:.1f} MB</div><div class="label">总存储</div></div>
</div>

<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">因子数据 ({len(factor_data)} 个标的)</h3>
<table><tr><th>标的</th><th>行数</th><th>日期范围</th><th>大小</th></tr>
{factor_rows}{factor_more}</table>
</div>

<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">原始数据 ({len(raw_data)} 个标的)</h3>
<table><tr><th>标的</th><th>行数</th><th>日期范围</th><th>大小</th></tr>
{raw_rows}{raw_more}</table>
</div>

</body></html>"""
