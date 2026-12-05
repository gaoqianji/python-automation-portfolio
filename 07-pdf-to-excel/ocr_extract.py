# -*- coding: utf-8 -*-
"""
PDF 扫描件 OCR 提取（增强版）
=============================
处理文字版 PDF 提不出内容的场景：
  - 扫描件 PDF（图片）
  - 字体嵌入异常导致提取出乱码/方块
  - 无表格线的"伪表格"

流程：
  PDF → 逐页渲染成图片 → OCR 识别 → 按坐标重建表格结构 → 输出 Excel

依赖：
  pip install pdfplumber pypdfium2 rapidocr-onnxruntime pandas openpyxl
"""
import argparse
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

try:
    import pandas as pd
    import pypdfium2 as pdfium
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from PIL import Image
except ImportError as e:
    print(f"缺少依赖: {e}")
    print("请运行: pip install pypdfium2 pandas openpyxl pillow")
    sys.exit(1)

HEADER_FILL = PatternFill("solid", fgColor="2E5C8A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def render_pdf_page_to_image(pdf_path, page_index, dpi=200):
    """
    把 PDF 某一页渲染成 PIL Image。
    dpi 越高 OCR 越准但越慢；200 是平衡点，300 用于小字。
    """
    pdf = pdfium.PdfDocument(pdf_path)
    try:
        page = pdf[page_index]
        # scale = dpi / 72（PDF 默认 72dpi）
        scale = dpi / 72.0
        bitmap = page.render(scale=scale)
        pil_image = bitmap.to_pil()
        return pil_image
    finally:
        pdf.close()


def ocr_image(image, engine):
    """
    对 PIL Image 做 OCR，返回 [(text, x1, y1, x2, y2), ...]
    坐标用于后续按行/列重建表格。
    """
    # RapidOCR 接受 numpy 数组或路径
    import numpy as np
    arr = np.array(image)
    result, _ = engine(arr)

    if not result:
        return []

    items = []
    for box, text, score in result:
        # box 是四个点的坐标 [[x1,y1],[x2,y1],[x2,y2],[x1,y2]]
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        items.append({
            "text": str(text).strip(),
            "x1": min(xs), "x2": max(xs),
            "y1": min(ys), "y2": max(ys),
            "cx": (min(xs) + max(xs)) / 2,
            "cy": (min(ys) + max(ys)) / 2,
            "score": float(score),
        })
    return items


def group_into_rows(items, y_tolerance=12):
    """
    按 y 坐标把文字分组成"行"。
    y_tolerance: 同一行内文字 y 坐标允许的偏差（像素）
    """
    if not items:
        return []

    # 按 cy 排序
    sorted_items = sorted(items, key=lambda it: it["cy"])

    rows = []
    current_row = [sorted_items[0]]
    current_y = sorted_items[0]["cy"]

    for item in sorted_items[1:]:
        # 用文字高度做容差：大字号需要更大容差
        item_height = item["y2"] - item["y1"]
        tol = max(y_tolerance, item_height * 0.5)

        if abs(item["cy"] - current_y) <= tol:
            current_row.append(item)
            # 更新行中心（取平均）
            current_y = sum(it["cy"] for it in current_row) / len(current_row)
        else:
            rows.append(current_row)
            current_row = [item]
            current_y = item["cy"]

    if current_row:
        rows.append(current_row)

    # 每行内按 x 排序（从左到右）
    return [sorted(row, key=lambda it: it["x1"]) for row in rows]


def rows_to_table(rows, min_cells=2):
    """
    把分组的行转成二维表格。

    关键：用「文字左右边界重叠」判断同列，而不是中心点距离。
    因为同一列里短文字（"扳手"）和长文字（"螺丝刀套装"）中心点差很远，
    但它们的 x 范围在同一个表格单元格内。

    算法：
      1. 收集所有文字的 [x1, x2] 区间
      2. 合并有重叠的区间 → 得到列边界
      3. 每个文字按 x 中心归到某个列
    """
    if not rows:
        return []

    # 1. 收集所有区间
    intervals = []
    for row in rows:
        for item in row:
            intervals.append((item["x1"], item["x2"]))

    if not intervals:
        return []

    # 2. 合并重叠区间（间距小于阈值的也合并）
    intervals.sort()
    merged = [list(intervals[0])]
    for x1, x2 in intervals[1:]:
        prev = merged[-1]
        # 如果当前区间起点在上一区间终点附近（允许 25px 间距），合并
        if x1 <= prev[1] + 25:
            prev[1] = max(prev[1], x2)
        else:
            merged.append([x1, x2])

    # 3. 每个文字按中心归列
    def find_col(cx):
        best_idx, best_dist = 0, float("inf")
        for i, (lo, hi) in enumerate(merged):
            center = (lo + hi) / 2
            # 如果在区间内，直接返回
            if lo <= cx <= hi:
                return i
            d = abs(cx - center)
            if d < best_dist:
                best_dist, best_idx = d, i
        return best_idx

    # 4. 构建表格
    table = []
    for row in rows:
        if len(row) < min_cells:
            continue  # 跳过标题行（只有一两段文字）
        cells = [""] * len(merged)
        for item in row:
            idx = find_col(item["cx"])
            if cells[idx]:
                cells[idx] += " " + item["text"]
            else:
                cells[idx] = item["text"]
        table.append(cells)

    # 5. 补全：OCR 可能漏识别个别单元格，导致某行比表头短
    # 用空字符串补齐，保持列数一致
    if table:
        max_cols = max(len(r) for r in table)
        for r in table:
            while len(r) < max_cols:
                r.append("")

    return table


def ocr_pdf(pdf_path, engine, dpi=200, on_log=None):
    """
    OCR 整个 PDF，返回所有页的表格。
    返回: [(页码, [行数据]), ...]
    """
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)

    results = []
    pdf_name = os.path.basename(pdf_path)
    pdf = pdfium.PdfDocument(pdf_path)
    total = len(pdf)
    pdf.close()

    emit(f"  {pdf_name}: {total} 页 (OCR 模式, {dpi}dpi)")

    for pno in range(total):
        try:
            img = render_pdf_page_to_image(pdf_path, pno, dpi)
            items = ocr_image(img, engine)

            if not items:
                emit(f"    第 {pno+1} 页: 未识别到文字")
                continue

            rows = group_into_rows(items)
            table = rows_to_table(rows)

            if not table:
                emit(f"    第 {pno+1} 页: 识别 {len(items)} 段文字，但无法重建表格")
                continue

            results.append((pno + 1, table))
            emit(f"    第 {pno+1} 页: {len(items)} 段文字 → {len(table)} 行 × {len(table[0])} 列")

        except Exception as e:
            emit(f"    第 {pno+1} 页失败: {e}")

    return results


def style_worksheet(ws, df):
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


def process_pdfs(input_dir, output, dpi=200, on_log=None):
    """批量处理 PDF"""
    def emit(msg):
        print(msg)
        if on_log:
            on_log(msg)

    pdfs = sorted({p.resolve() for p in Path(input_dir).iterdir()
                   if p.is_file() and p.suffix.lower() == ".pdf"})

    if not pdfs:
        emit(f"文件夹 {input_dir} 里没有 PDF")
        return 0

    emit(f"找到 {len(pdfs)} 个 PDF，开始 OCR（首次会加载模型）")

    # 初始化 OCR 引擎（只初始化一次）
    from rapidocr_onnxruntime import RapidOCR
    engine = RapidOCR()
    emit("OCR 引擎就绪\n")

    all_sheets = []
    for pdf in pdfs:
        results = ocr_pdf(str(pdf), engine, dpi, on_log)
        for pno, table in results:
            all_sheets.append((pdf.stem, pno, table))
        emit("")

    if not all_sheets:
        emit("所有 PDF 都没提取到表格")
        return 0

    # 写入 Excel
    used_names = set()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        # 概览
        overview = pd.DataFrame({
            "源文件": [f"{n} (第{p}页)" for n, p, _ in all_sheets],
            "行数": [len(t) for _, _, t in all_sheets],
            "列数": [len(t[0]) if t else 0 for _, _, t in all_sheets],
        })
        overview.to_excel(writer, sheet_name="概览", index=False)
        style_worksheet(writer.sheets["概览"], overview)

        # 每个表格一个 sheet
        for name, pno, table in all_sheets:
            # 第一行当表头
            header = table[0]
            # 表头空的话补列名
            header = [h if h.strip() else f"列{i+1}" for i, h in enumerate(header)]
            data = table[1:] if len(table) > 1 else []

            df = pd.DataFrame(data, columns=header) if data else pd.DataFrame([header])

            # sheet 名
            base = re.sub(r"[\[\]:*?/\\]", "_", f"{name[:16]}_p{pno}")
            sheet = base[:31]
            i = 1
            while sheet in used_names:
                suffix = f"_{i}"
                sheet = base[:31 - len(suffix)] + suffix
                i += 1
            used_names.add(sheet)

            df.to_excel(writer, sheet_name=sheet, index=False)
            style_worksheet(writer.sheets[sheet], df)

    emit(f"已生成: {output}")
    emit(f"  共 {len(all_sheets)} 个表格")
    return len(all_sheets)


def main():
    ap = argparse.ArgumentParser(description="PDF 扫描件 OCR 提取")
    ap.add_argument("--input", required=True, help="PDF 所在文件夹")
    ap.add_argument("--output", default="OCR结果.xlsx", help="输出 Excel")
    ap.add_argument("--dpi", type=int, default=200, help="渲染 DPI（默认200，小字用300）")
    args = ap.parse_args()

    if not os.path.isdir(args.input):
        print(f"文件夹不存在: {args.input}")
        sys.exit(1)

    print("=" * 55)
    print("PDF 扫描件 OCR 提取")
    print("=" * 55)

    count = process_pdfs(args.input, args.output, args.dpi)

    print("=" * 55)
    print(f"完成：提取 {count} 个表格")
    print("=" * 55)


if __name__ == "__main__":
    main()
