# -*- coding: utf-8 -*-
"""
PDF 表格批量提取为 Excel
========================
市场需求调研结论：AI 替代率 95%、需求量最大、翻车率最低的品类。

功能：
  1. 批量扫描文件夹里的 PDF
  2. 自动识别表格并提取
  3. 多个表格写入不同 sheet
  4. 没有表格的页面单独记录
  5. 支持合并所有 PDF 到一个 Excel

依赖：pdfplumber + pandas + openpyxl
"""
import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    import pdfplumber
    import pandas as pd
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"缺少依赖: {e}")
    print("请运行: pip install pdfplumber pandas openpyxl")
    sys.exit(1)


HEADER_FILL = PatternFill("solid", fgColor="2E5C8A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def clean_sheet_name(name, used=None):
    """Excel sheet 名不能超过 31 字符，不能含特定符号"""
    name = re.sub(r"[\[\]:*?/\\]", "_", str(name))
    name = name[:31]
    if used is not None:
        base = name
        i = 1
        while name in used:
            suffix = f"_{i}"
            name = base[: 31 - len(suffix)] + suffix
            i += 1
        used.add(name)
    return name


def extract_tables_from_pdf(pdf_path, on_log=None):
    """
    从单个 PDF 提取所有表格。
    返回: [(页码, 表格序号, DataFrame), ...]
    """
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)

    results = []
    pdf_name = os.path.basename(pdf_path)

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        emit(f"  {pdf_name}: {total_pages} 页")

        for pno, page in enumerate(pdf.pages, 1):
            try:
                tables = page.extract_tables()
                if not tables:
                    continue

                for tno, table in enumerate(tables, 1):
                    if not table or len(table) < 2:
                        continue  # 空表或只有一行（没表头）

                    # 第一行当表头，清理 None 和换行
                    header = [
                        str(c).replace("\n", " ").strip() if c else f"列{i+1}"
                        for i, c in enumerate(table[0])
                    ]
                    rows = table[1:]

                    # 清理单元格
                    cleaned_rows = []
                    for row in rows:
                        cleaned_rows.append([
                            str(c).replace("\n", " ").strip() if c is not None else ""
                            for c in row
                        ])

                    if not cleaned_rows:
                        continue

                    df = pd.DataFrame(cleaned_rows, columns=header)
                    # 去掉全空列
                    df = df.loc[:, (df != "").any(axis=0)]

                    if df.empty or df.shape[1] == 0:
                        continue

                    results.append((pno, tno, df))
                    emit(f"    第 {pno} 页 表格{tno}: {df.shape[0]} 行 × {df.shape[1]} 列")

            except Exception as e:
                emit(f"    第 {pno} 页解析失败: {e}")

    return results


def style_worksheet(ws, df):
    """套用表头样式和列宽"""
    for c in range(1, len(df.columns) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER

    for r in range(2, len(df) + 2):
        for c in range(1, len(df.columns) + 1):
            ws.cell(row=r, column=c).border = BORDER

    for c, col in enumerate(df.columns, 1):
        max_len = len(str(col))
        for v in df[col].head(50):
            w = sum(2 if ord(ch) > 127 else 1 for ch in str(v))
            max_len = max(max_len, w)
        ws.column_dimensions[get_column_letter(c)].width = min(max_len + 3, 45)

    ws.freeze_panes = "A2"


def process_folder(folder, output, merge_all=False, on_log=None):
    """
    处理文件夹里的所有 PDF。

    merge_all=False: 每个 PDF 一个 Excel
    merge_all=True:  所有 PDF 合并到一个 Excel（每个表格一个 sheet）
    """
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)

    # Windows 文件系统不区分大小写，glob("*.pdf") 和 glob("*.PDF") 会重复匹配
    # 用 set + 小写后缀统一去重
    pdfs = sorted({p.resolve() for p in Path(folder).iterdir()
                   if p.is_file() and p.suffix.lower() == ".pdf"})
    if not pdfs:
        emit(f"文件夹 {folder} 里没有 PDF 文件")
        return 0, 0

    emit(f"找到 {len(pdfs)} 个 PDF 文件\n")

    total_tables = 0
    total_files = 0

    if merge_all:
        # 合并模式：所有表格进一个 Excel
        all_tables = []
        for pdf in pdfs:
            emit(f"处理: {pdf.name}")
            try:
                tables = extract_tables_from_pdf(str(pdf), on_log)
                for pno, tno, df in tables:
                    all_tables.append((pdf.stem, pno, tno, df))
                total_tables += len(tables)
                total_files += 1
            except Exception as e:
                emit(f"  失败: {e}")
            emit("")

        if not all_tables:
            emit("没有提取到任何表格")
            return 0, 0

        used_names = set()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            # 概览页
            overview = pd.DataFrame({
                "源文件": [f"{f} (第{p}页 表{t})" for f, p, t, _ in all_tables],
                "行数": [len(df) for _, _, _, df in all_tables],
                "列数": [df.shape[1] for _, _, _, df in all_tables],
            })
            overview.to_excel(writer, sheet_name="概览", index=False)
            style_worksheet(writer.sheets["概览"], overview)

            for fname, pno, tno, df in all_tables:
                sheet = clean_sheet_name(f"{fname[:18]}_p{pno}_{tno}", used_names)
                df.to_excel(writer, sheet_name=sheet, index=False)
                style_worksheet(writer.sheets[sheet], df)

        emit(f"已生成: {output}")
        emit(f"  共 {len(all_tables)} 个表格，来自 {total_files} 个 PDF")

    else:
        # 分离模式：每个 PDF 一个 Excel
        out_dir = os.path.dirname(output) if os.path.dirname(output) else "."
        for pdf in pdfs:
            emit(f"处理: {pdf.name}")
            try:
                tables = extract_tables_from_pdf(str(pdf), on_log)
                if not tables:
                    emit("  没有表格，跳过\n")
                    continue

                out_file = os.path.join(out_dir, f"{pdf.stem}_表格.xlsx")
                used_names = set()
                with pd.ExcelWriter(out_file, engine="openpyxl") as writer:
                    for pno, tno, df in tables:
                        sheet = clean_sheet_name(f"第{pno}页_表{tno}", used_names)
                        df.to_excel(writer, sheet_name=sheet, index=False)
                        style_worksheet(writer.sheets[sheet], df)

                emit(f"  已保存: {out_file}\n")
                total_tables += len(tables)
                total_files += 1

            except Exception as e:
                emit(f"  失败: {e}\n")

    return total_files, total_tables


def main():
    ap = argparse.ArgumentParser(description="PDF 表格批量提取为 Excel")
    ap.add_argument("--input", required=True, help="PDF 所在文件夹")
    ap.add_argument("--output", default="提取结果.xlsx", help="输出 Excel（合并模式）或输出目录（分离模式）")
    ap.add_argument("--merge", action="store_true", help="合并所有 PDF 到一个 Excel")
    args = ap.parse_args()

    if not os.path.isdir(args.input):
        print(f"文件夹不存在: {args.input}")
        sys.exit(1)

    print("=" * 50)
    print("PDF 表格提取")
    print("=" * 50)

    files, tables = process_folder(args.input, args.output, args.merge)

    print("=" * 50)
    print(f"完成：{files} 个 PDF，{tables} 个表格")
    print("=" * 50)


if __name__ == "__main__":
    main()
