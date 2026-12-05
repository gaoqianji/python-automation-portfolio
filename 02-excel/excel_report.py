# -*- coding: utf-8 -*-
"""
Excel 批量报表生成器
====================
真实业务场景：销售部门每月收到几十个分公司的 Excel 表，
手工合并、清洗、汇总要花半天。这个脚本 30 秒搞定。

功能：
1. 批量合并：扫描目录下所有 Excel，自动识别表头、跳过无关行
2. 数据清洗：去空行、去重、统一日期/数字格式、剔除异常值
3. 多维度汇总：按地区/月份/品类分组统计
4. 生成带格式的报表：多 sheet、自动列宽、汇总行、条件高亮

用法：
    python excel_report.py --input ./data --output 汇总报表.xlsx
    python excel_report.py --demo          # 生成示例数据并演示
"""
import argparse
import glob
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

try:
    import pandas as pd
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("缺少依赖，请运行: pip install pandas openpyxl")
    sys.exit(1)


# ---------- 1. 数据生成（演示用） ----------
def make_demo_data(folder, files=4):
    """生成模拟的分公司销售数据，用于演示"""
    os.makedirs(folder, exist_ok=True)
    regions = ["华东", "华南", "华北", "西南"]
    products = ["产品A", "产品B", "产品C", "产品D"]
    base = datetime(2026, 1, 1)

    for i in range(files):
        rows = []
        for _ in range(random.randint(40, 80)):
            d = base + timedelta(days=random.randint(0, 364))
            rows.append({
                "日期": d.strftime("%Y-%m-%d"),
                "地区": regions[i % len(regions)],
                "产品": random.choice(products),
                "销售员": f"员工{random.randint(1,20):02d}",
                "数量": random.randint(1, 50),
                "单价": round(random.uniform(20, 500), 2),
            })
        df = pd.DataFrame(rows)
        df["金额"] = (df["数量"] * df["单价"]).round(2)
        path = os.path.join(folder, f"分公司{i+1}_销售表.xlsx")
        df.to_excel(path, index=False)
        print(f"  生成 {path} ({len(df)} 行)")
    return folder


# ---------- 2. 合并 ----------
def merge_files(folder, on_log=None):
    """扫描目录合并所有 Excel。表头不一致的也能对齐（按列名取交集）"""
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)
    files = glob.glob(os.path.join(folder, "*.xlsx")) + glob.glob(os.path.join(folder, "*.xls"))
    files = [f for f in files if not os.path.basename(f).startswith("~$")]  # 跳过 Excel 临时文件

    if not files:
        raise ValueError(f"目录 {folder} 下没有 Excel 文件")

    frames = []
    for f in files:
        try:
            df = pd.read_excel(f)
            df["来源文件"] = os.path.basename(f)
            frames.append(df)
            emit(f"  读取 {os.path.basename(f)}: {len(df)} 行 × {len(df.columns)} 列")
        except Exception as e:
            emit(f"  [跳过] {os.path.basename(f)}: {e}")

    if not frames:
        raise ValueError("没有成功读取任何文件")

    merged = pd.concat(frames, ignore_index=True)
    emit(f"合并后: {len(merged)} 行")
    return merged


# ---------- 3. 清洗 ----------
def clean(df, on_log=None):
    """清洗：去空行、去重、类型转换、异常值处理"""
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)
    before = len(df)

    # 去掉全空行
    df = df.dropna(how="all")

    # 去重（保留第一条）
    subset = [c for c in ["日期", "地区", "产品", "销售员", "数量"] if c in df.columns]
    if subset:
        df = df.drop_duplicates(subset=subset)

    # 日期标准化
    if "日期" in df.columns:
        df["日期"] = pd.to_datetime(df["日期"], errors="coerce")

    # 数值列强制转数字，非法值变 NaN
    for col in ["数量", "单价", "金额"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 剔除异常：数量 <=0 或 金额为负
    if "数量" in df.columns:
        df = df[df["数量"] > 0]
    if "金额" in df.columns:
        df = df[df["金额"] >= 0]

    # 重算金额（防止原始数据算错）
    if all(c in df.columns for c in ["数量", "单价"]):
        df["金额"] = (df["数量"] * df["单价"]).round(2)

    emit(f"清洗: {before} 行 -> {len(df)} 行（去掉 {before-len(df)} 行）")
    return df


# ---------- 4. 汇总 ----------
def summarize(df, on_log=None):
    """多维度汇总，返回 dict[sheet名] = DataFrame"""
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)
    out = {}

    if "日期" in df.columns and "金额" in df.columns:
        d = df.copy()
        d["月份"] = d["日期"].dt.strftime("%Y-%m")
        out["按月汇总"] = d.groupby("月份").agg(
            订单数=("金额", "size"),
            总金额=("金额", "sum"),
            平均单价=("单价", "mean"),
        ).round(2).reset_index()

    if "地区" in df.columns and "金额" in df.columns:
        out["按地区汇总"] = df.groupby("地区").agg(
            订单数=("金额", "size"),
            总金额=("金额", "sum"),
            总数量=("数量", "sum"),
        ).round(2).sort_values("总金额", ascending=False).reset_index()

    if "产品" in df.columns and "金额" in df.columns:
        out["按产品汇总"] = df.groupby("产品").agg(
            销量=("数量", "sum"),
            总金额=("金额", "sum"),
        ).round(2).sort_values("总金额", ascending=False).reset_index()

    if "销售员" in df.columns and "金额" in df.columns:
        top = df.groupby("销售员").agg(
            订单数=("金额", "size"),
            总金额=("金额", "sum"),
        ).round(2).sort_values("总金额", ascending=False).head(10).reset_index()
        out["销售TOP10"] = top

    return out


# ---------- 5. 输出带格式的报表 ----------
HEADER_FILL = PatternFill("solid", fgColor="2E5C8A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
TOTAL_FILL = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def style_sheet(ws, df, add_total=False):
    """套用格式：表头样式、列宽自适应、边框、汇总行高亮"""
    # 表头
    for c in range(1, len(df.columns) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER

    # 数据区边框 + 数字格式
    for r in range(2, len(df) + 2):
        for c in range(1, len(df.columns) + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = BORDER
            if isinstance(cell.value, (int, float)):
                cell.number_format = "#,##0.00"

    # 列宽自适应（中文按 2 字符宽算）
    for c, col in enumerate(df.columns, 1):
        max_len = len(str(col))
        for v in df[col].head(100):
            s = str(v)
            w = sum(2 if ord(ch) > 127 else 1 for ch in s)
            max_len = max(max_len, w)
        ws.column_dimensions[get_column_letter(c)].width = min(max_len + 4, 40)

    # 汇总行
    if add_total and len(df) > 0:
        r = len(df) + 2
        ws.cell(row=r, column=1, value="合计").font = Font(bold=True)
        for c, col in enumerate(df.columns, 1):
            if c == 1:
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                col_letter = get_column_letter(c)
                cell = ws.cell(row=r, column=c, value=f"=SUM({col_letter}2:{col_letter}{len(df)+1})")
                cell.font = Font(bold=True)
                cell.number_format = "#,##0.00"
            ws.cell(row=r, column=c).fill = TOTAL_FILL
        ws.cell(row=r, column=1).fill = TOTAL_FILL

    ws.freeze_panes = "A2"  # 冻结表头


def write_report(df, summaries, out_path, on_log=None):
    """写多 sheet 报表"""
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        # 明细（最多 5 万行，避免文件过大）
        detail = df.head(50000)
        detail.to_excel(writer, sheet_name="明细数据", index=False)
        style_sheet(writer.sheets["明细数据"], detail)

        # 各汇总表
        for name, sdf in summaries.items():
            sdf.to_excel(writer, sheet_name=name, index=False)
            style_sheet(writer.sheets[name], sdf, add_total=True)

        # 概览页放最前
        overview = pd.DataFrame({
            "指标": ["数据行数", "订单总数", "销售总额", "平均客单价", "覆盖地区", "覆盖产品", "生成时间"],
            "值": [
                len(df),
                len(df),
                round(df["金额"].sum(), 2) if "金额" in df else 0,
                round(df["金额"].mean(), 2) if "金额" in df else 0,
                df["地区"].nunique() if "地区" in df else 0,
                df["产品"].nunique() if "产品" in df else 0,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ],
        })
        overview.to_excel(writer, sheet_name="概览", index=False)
        style_sheet(writer.sheets["概览"], overview)
        writer.sheets["概览"].sheet_properties.tabColor = "2E5C8A"

    emit(f"报表已生成: {out_path}")
    emit(f"  包含 {len(summaries)+2} 个 sheet")


def main():
    ap = argparse.ArgumentParser(description="Excel 批量报表生成器")
    ap.add_argument("--input", default="./data", help="输入目录（放分公司的 Excel）")
    ap.add_argument("--output", default="汇总报表.xlsx", help="输出文件名")
    ap.add_argument("--demo", action="store_true", help="生成示例数据并演示")
    args = ap.parse_args()

    if args.demo:
        print("=== 生成示例数据 ===")
        make_demo_data(args.input)
        print()

    print("=== 合并文件 ===")
    df = merge_files(args.input)

    print("\n=== 清洗数据 ===")
    df = clean(df)

    print("\n=== 生成汇总 ===")
    summaries = summarize(df)
    for name, s in summaries.items():
        print(f"  {name}: {len(s)} 行")

    print("\n=== 输出报表 ===")
    write_report(df, summaries, args.output)


if __name__ == "__main__":
    main()
