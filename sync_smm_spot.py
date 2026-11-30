#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_smm_spot.py — 每日「SMM 锂现货价」入库脚本（转化成本 sheet，A-F 列）
======================================================================
数据源：用户桌面 《氢氧化锂数据-田允晴.xlsx》→「转化成本」sheet
  A=日期  B=粗颗粒电氢−电碳价差  C=粗颗粒电氢  D=微粉电氢  E=电碳  F=工碳
  （行1=指标名 行2=SMM指标Id 行3=单位 行4=频率 行5+=日度数据）

输出：仓库 data/smm_spot.json
  - days[]      : 逐日 {date, spread, lhCoarse, lhMicro, lc, ic}
  - monthly[]   : 逐月 {month, spread, lhCoarse, lhMicro, lc, ic, n}（当月日均）
  - latest      : 最新一日 {date, ...}
  - meta        : 版本/来源/更新时间/最新日期

用法：
  python sync_smm_spot.py              # 读 xlsx → 写 data/smm_spot.json
  python sync_smm_spot.py --print      # 打印摘要
  python sync_smm_spot.py --dry-run    # 只打印将写入，不落盘

依赖：Python 3 + openpyxl。仅在本地机器运行（GitHub Actions 无本地 xlsx）。
刷新流程（每日 16 点后）：用户刷有色网插件「更新数据-全部工作表」→ 本脚本入库 → git push。
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

# ---- 源配置：xlsx 路径 + 工作表 + 表头行 + 日期列 + 系列列映射（列字母 -> 键名） ----
SRC = {
    "path": r"D:\Users\YAQH\Desktop\氢氧化锂数据-田允晴.xlsx",
    "sheet": "转化成本",
    "header_row": 4,          # 第4行是"频率"，第5行起是数据
    "data_start": 5,
    "date_col": "A",
    "series": {"B": "spread", "C": "lhCoarse", "D": "lhMicro", "E": "lc", "F": "ic"},
}
# 直接抓取：SMM DataPro 插件自身代码（smm_fetch.exe，输出 JSON rows [date,spread,lhCoarse,lhMicro,lc,ic]）
FETCH_EXE = r"D:\SMMDatapro\ProExcelAddIn\smm_fetch.exe"
# 中文名（用于展示/元数据）
SERIES_CN = {"spread": "粗颗粒电氢−电碳价差", "lhCoarse": "粗颗粒电氢",
             "lhMicro": "微粉电氢", "lc": "电碳", "ic": "工碳"}
COL_KEYS = ["spread", "lhCoarse", "lhMicro", "lc", "ic"]   # 与 smm_fetch 输出列序一致
OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "smm_spot.json")


def fetch_via_exe():
    """用 smm_fetch.exe 直接抓取（无需 Excel）；成功返回 {date:{key:value}}，失败返回 None。"""
    if not os.path.exists(FETCH_EXE):
        return None
    try:
        r = subprocess.run([FETCH_EXE, "2022-01-01", ""], capture_output=True, text=True, timeout=120,
                           cwd=os.path.dirname(FETCH_EXE))
        if r.returncode != 0:
            print("  smm_fetch.exe 失败: %s" % r.stderr.strip()[:200])
            return None
        j = json.loads(r.stdout)
        rows = j.get("rows") or []
        out = {}
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) < 6:
                continue
            try:
                d = datetime.datetime.strptime(str(row[0])[:10], "%Y-%m-%d").date().isoformat()
            except Exception:
                continue
            rec = {}
            for i, key in enumerate(COL_KEYS):
                v = row[i + 1]
                if v in (None, ""):
                    continue
                try:
                    rec[key] = float(v)
                except Exception:
                    pass
            if rec:
                out[d] = rec
        return out or None
    except Exception as e:
        print("  smm_fetch.exe 异常: %s" % e)
        return None


def read_sheet(src):
    """读取转化成本 A-F → 返回 {date: {key: value}}（仅非空行）。"""
    try:
        import openpyxl
    except ImportError:
        print("缺少 openpyxl，请先: pip install openpyxl", file=sys.stderr)
        return {}
    if not os.path.exists(src["path"]):
        print("  跳过（文件不存在）: %s" % src["path"])
        return {}
    wb = openpyxl.load_workbook(src["path"], read_only=True, data_only=True)
    if src["sheet"] not in wb.sheetnames:
        print("  跳过（表不存在 %s）: %s" % (src["sheet"], src["path"]))
        wb.close()
        return {}
    ws = wb[src["sheet"]]
    dc = openpyxl.utils.column_index_from_string(src["date_col"])
    colmap = {openpyxl.utils.column_index_from_string(c): k for c, k in src["series"].items()}
    maxcol = max(dc, max(colmap))
    out = {}
    for row in ws.iter_rows(min_row=src["data_start"], max_col=maxcol, values_only=True):
        if len(row) < maxcol:
            continue
        dv = row[dc - 1]
        if dv in (None, ""):
            continue
        try:
            d = datetime.datetime.strptime(str(dv)[:10], "%Y-%m-%d").date().isoformat()
        except Exception:
            continue
        rec = {}
        for ci, key in colmap.items():
            v = row[ci - 1]
            if v in (None, ""):
                continue
            try:
                rec[key] = float(v)
            except Exception:
                pass
        if rec:
            out[d] = rec
    wb.close()
    return out


def monthly_avg(days):
    """按自然月聚合：当月日均（有数据的天数平均）。返回有序列表。"""
    months = {}
    for d, rec in days.items():
        m = d[:7]
        bucket = months.setdefault(m, {"n": 0, "sum": {}})
        bucket["n"] += 1
        for k, v in rec.items():
            bucket["sum"][k] = bucket["sum"].get(k, 0.0) + v
    out = []
    for m in sorted(months):
        b = months[m]
        avg = {k: round(v / b["n"], 1) for k, v in b["sum"].items()}
        avg["n"] = b["n"]
        out.append({"month": m, **avg})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="不写盘，只打印统计")
    ap.add_argument("--print", action="store_true", help="打印摘要")
    args = ap.parse_args()

    # 优先：插件自身代码直接抓取（无需 Excel、无需点击）；兜底：读 Excel 转化成本
    days = fetch_via_exe()
    src_mode = "SMM 插件 smm_fetch.exe（直接抓取，无需 Excel）"
    if not days:
        print("  smm_fetch.exe 不可用或失败，回退读取 Excel 转化成本 sheet ...")
        days = read_sheet(SRC)
        src_mode = "Excel 转化成本 sheet（A-F 列）"
    if not days:
        print("未读到任何数据，请检查 smm_fetch.exe 是否编译 / xlsx 路径 / 登录 token。")
        return 1
    order = sorted(days)
    latest = order[-1]
    monthly = monthly_avg(days)

    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    meta = {
        "version": 1,
        "source": src_mode + " · A=日期 B=价差 C=粗颗粒电氢 D=微粉电氢 E=电碳 F=工碳",
        "updated": now,
        "first": order[0],
        "latest": latest,
        "monthly_note": "月均=当月日均（该月有数据天数平均，元/吨，含13%增值税）",
        "series": SERIES_CN,
        "days": len(order),
        "months": len(monthly),
    }
    # days 紧凑数组（每项 {date,...}）便于前端
    result = {"meta": meta, "latest": days[latest],
              "days": [{"date": d, **days[d]} for d in order], "monthly": monthly}

    if args.dry_run:
        print("[dry-run] %d 天（%s → %s），%d 个月；最新: %s" %
              (len(order), order[0], latest, len(monthly), days[latest]))
        return 0
    if args.print:
        print("[print] %d 天（%s → %s），%d 个月；最新 %s:" %
              (len(order), order[0], latest, len(monthly), latest))
        print("   ", days[latest])
        for m in monthly[-3:]:
            print("   ", m)
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print("[OK] data/smm_spot.json 已更新：%d 天（%s → %s），%d 个月；最新 %s" %
          (len(order), order[0], latest, len(monthly), latest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
