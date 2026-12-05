# -*- coding: utf-8 -*-
"""
PDF 表格提取 —— 图形界面版
==========================
设计原则：用户不需要知道"文字版"和"扫描件"的区别，程序自动判断。

流程：
  选文件夹 → 点开始 → 自动逐页判断 → 智能选择提取方式 → 输出 Excel

依赖：pdfplumber, pypdfium2, rapidocr-onnxruntime, pandas, openpyxl
"""
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import pandas as pd
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    import pdfplumber
except ImportError as e:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("缺少依赖", f"请先安装依赖：\n\n"
                         f"pip install pdfplumber pypdfium2 rapidocr-onnxruntime pandas openpyxl\n\n"
                         f"错误: {e}")
    sys.exit(1)


HEADER_FILL = PatternFill("solid", fgColor="2E5C8A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


class PDFExtractGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF 表格提取器")
        self.root.geometry("780x640")
        self.root.minsize(720, 580)

        self.log_queue = queue.Queue()
        self.worker = None
        self.input_dir = ""
        self.output_path = ""
        self.ocr_engine = None

        self._build_ui()
        self._poll_log()

    def _build_ui(self):
        # 说明
        intro = ttk.Label(
            self.root,
            text="自动识别 PDF 是文字版还是扫描件 —— 文字版直接提取，扫描件自动 OCR",
            foreground="#555",
        )
        intro.pack(pady=(14, 10), padx=16, anchor="w")

        # 输入
        dir_frame = ttk.LabelFrame(self.root, text="1. 选择 PDF 所在文件夹", padding=12)
        dir_frame.pack(fill="x", padx=14, pady=6)

        self.dir_var = tk.StringVar(value="（未选择）")
        ttk.Label(dir_frame, textvariable=self.dir_var, foreground="#0066cc",
                  width=60, anchor="w").pack(side="left")
        ttk.Button(dir_frame, text="浏览...", command=self.choose_dir).pack(side="right")

        # 输出
        out_frame = ttk.LabelFrame(self.root, text="2. 结果保存位置", padding=12)
        out_frame.pack(fill="x", padx=14, pady=6)

        self.out_var = tk.StringVar(value="（自动保存到输入文件夹）")
        ttk.Label(out_frame, textvariable=self.out_var, foreground="#0066cc",
                  width=60, anchor="w").pack(side="left")
        ttk.Button(out_frame, text="另存为...", command=self.choose_output).pack(side="right")

        # 选项
        opt_frame = ttk.LabelFrame(self.root, text="3. 选项", padding=12)
        opt_frame.pack(fill="x", padx=14, pady=6)

        self.auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_frame, text="自动判断（推荐）：文字版直接提取，扫描件自动 OCR",
                        variable=self.auto_var,
                        command=self._toggle_auto).pack(anchor="w")

        dpi_row = ttk.Frame(opt_frame)
        dpi_row.pack(anchor="w", pady=(8, 0))
        ttk.Label(dpi_row, text="OCR 精度：").pack(side="left")
        self.dpi_var = tk.StringVar(value="200")
        self.dpi_combo = ttk.Combobox(dpi_row, textvariable=self.dpi_var,
                                      values=["150（快）", "200（推荐）", "300（小字）"],
                                      width=14, state="disabled")
        self.dpi_combo.set("200（推荐）")
        self.dpi_combo.pack(side="left", padx=6)
        ttk.Label(dpi_row, text="（越高越准但越慢）", foreground="#888").pack(side="left")

        # 按钮
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", padx=14, pady=10)

        self.start_btn = ttk.Button(btn_frame, text="开始提取", command=self.start)
        self.start_btn.pack(side="left")

        self.open_btn = ttk.Button(btn_frame, text="打开结果", command=self.open_result,
                                   state="disabled")
        self.open_btn.pack(side="left", padx=8)

        self.progress = ttk.Progressbar(btn_frame, mode="indeterminate", length=150)
        self.progress.pack(side="right")

        # 日志
        log_frame = ttk.LabelFrame(self.root, text="处理过程", padding=8)
        log_frame.pack(fill="both", expand=True, padx=14, pady=(4, 14))

        self.log_text = tk.Text(log_frame, wrap="word", height=15,
                                font=("Consolas", 9), state="disabled",
                                background="#1e1e1e", foreground="#d4d4d4")
        sb = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def _toggle_auto(self):
        """自动模式下禁用 DPI 选择"""
        state = "disabled" if self.auto_var.get() else "readonly"
        self.dpi_combo.configure(state=state)

    def log(self, msg):
        self.log_queue.put(msg)

    def _poll_log(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                self.log_text.configure(state="normal")
                self.log_text.insert("end", msg + "\n")
                self.log_text.see("end")
                self.log_text.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self._poll_log)

    def choose_dir(self):
        d = filedialog.askdirectory(title="选择包含 PDF 的文件夹")
        if d:
            self.input_dir = d
            self.dir_var.set(d)
            count = len([f for f in os.listdir(d) if f.lower().endswith(".pdf")])
            self.log(f"已选择: {d}")
            self.log(f"检测到 {count} 个 PDF 文件")

    def choose_output(self):
        p = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel 文件", "*.xlsx")],
            initialfile="提取结果.xlsx",
        )
        if p:
            self.output_path = p
            self.out_var.set(p)

    def open_result(self):
        if self.output_path and os.path.exists(self.output_path):
            try:
                os.startfile(self.output_path)
            except Exception as e:
                self.log(f"打开失败: {e}")

    def start(self):
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("提示", "正在处理中")
            return

        if not self.input_dir or not os.path.isdir(self.input_dir):
            messagebox.showwarning("提示", "请先选择包含 PDF 的文件夹")
            return

        out = self.output_path or os.path.join(self.input_dir, "提取结果.xlsx")
        self.output_path = out

        # 解析 DPI
        dpi_text = self.dpi_var.get()
        dpi = 200
        for d in [150, 200, 300]:
            if str(d) in dpi_text:
                dpi = d
                break

        self.start_btn.configure(state="disabled")
        self.open_btn.configure(state="disabled")
        self.progress.start(12)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

        self.worker = threading.Thread(
            target=self._run,
            args=(self.input_dir, out, self.auto_var.get(), dpi),
            daemon=True,
        )
        self.worker.start()

    def _run(self, input_dir, output, auto_mode, dpi):
        try:
            import ocr_extract

            pdfs = sorted({p for p in os.listdir(input_dir) if p.lower().endswith(".pdf")})
            if not pdfs:
                self.log("文件夹里没有 PDF 文件")
                return

            self.log(f"找到 {len(pdfs)} 个 PDF")
            self.log("=" * 50)

            all_tables = []   # [(文件名, 页码, 二维表格, 来源模式)]

            for pdf_name in pdfs:
                pdf_path = os.path.join(input_dir, pdf_name)
                self.log(f"\n处理: {pdf_name}")

                # 判断是否文字版
                is_text_pdf = self._has_text_layer(pdf_path)

                if auto_mode:
                    mode = "文字版" if is_text_pdf else "OCR"
                    self.log(f"  自动判断: {mode}")
                else:
                    mode = "OCR"

                try:
                    if mode == "文字版":
                        tables = self._extract_text_pdf(pdf_path)
                    else:
                        tables = self._extract_ocr_pdf(pdf_path, dpi)
                except Exception as e:
                    self.log(f"  失败: {e}")
                    continue

                for pno, table in tables:
                    all_tables.append((pdf_name, pno, table, mode))

                self.log(f"  提取 {len(tables)} 个表格")

            if not all_tables:
                self.log("\n没有提取到任何表格")
                return

            self.log("\n" + "=" * 50)
            self.log("正在生成 Excel...")
            self._write_excel(all_tables, output)

            self.log(f"\n完成！共 {len(all_tables)} 个表格")
            self.log(f"保存到: {output}")

            self.root.after(0, lambda: self.open_btn.configure(state="normal"))
            self.root.after(0, lambda: messagebox.showinfo(
                "完成", f"提取完成！\n\n{len(all_tables)} 个表格\n{output}"))

        except Exception as e:
            self.log(f"\n出错: {e}")
            import traceback
            self.log(traceback.format_exc())
            self.root.after(0, lambda: messagebox.showerror("出错", str(e)))
        finally:
            self.root.after(0, self.progress.stop)
            self.root.after(0, lambda: self.start_btn.configure(state="normal"))

    def _has_text_layer(self, pdf_path):
        """判断 PDF 是否有文字层"""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                if not pdf.pages:
                    return False
                text = pdf.pages[0].extract_text() or ""
                return len(text.strip()) > 20
        except Exception:
            return False

    def _extract_text_pdf(self, pdf_path):
        """文字版提取，返回 [(页码, 表格)]"""
        results = []
        with pdfplumber.open(pdf_path) as pdf:
            for pno, page in enumerate(pdf.pages, 1):
                tables = page.extract_tables()
                for table in tables:
                    if not table or len(table) < 2:
                        continue
                    results.append((pno, table))
        return results

    def _extract_ocr_pdf(self, pdf_path, dpi):
        """OCR 提取"""
        import ocr_extract as oe

        if self.ocr_engine is None:
            self.log("  首次使用 OCR，正在加载模型...")
            from rapidocr_onnxruntime import RapidOCR
            self.ocr_engine = RapidOCR()
            self.log("  模型就绪")

        results = []
        pdf = oe.pdfium.PdfDocument(pdf_path)
        total = len(pdf)
        pdf.close()

        for pno in range(total):
            img = oe.render_pdf_page_to_image(pdf_path, pno, dpi)
            items = oe.ocr_image(img, self.ocr_engine)
            if not items:
                continue
            rows = oe.group_into_rows(items)
            table = oe.rows_to_table(rows)
            if table:
                results.append((pno + 1, table))
        return results

    def _write_excel(self, all_tables, output):
        """写入 Excel"""
        used_names = set()

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            # 概览
            overview_data = []
            for name, pno, table, mode in all_tables:
                rows = len(table)
                cols = len(table[0]) if table else 0
                overview_data.append({
                    "源文件": name,
                    "页码": pno,
                    "行数": rows,
                    "列数": cols,
                    "提取方式": mode,
                })
            overview = pd.DataFrame(overview_data)
            overview.to_excel(writer, sheet_name="概览", index=False)
            self._style(writer.sheets["概览"], overview)

            # 每个表格
            for name, pno, table, mode in all_tables:
                if not table:
                    continue

                # 判断是否有表头（第一行是否有文字）
                header = [str(c).strip() if c else "" for c in table[0]]
                # 补全空表头
                header = [h if h else f"列{i+1}" for i, h in enumerate(header)]

                data = table[1:] if len(table) > 1 else []
                # 补齐每行长度
                max_cols = len(header)
                data = [list(r) + [""] * (max_cols - len(r)) for r in data]

                df = pd.DataFrame(data, columns=header) if data else pd.DataFrame(columns=header)

                # sheet 名
                base = os.path.splitext(name)[0][:16]
                sheet = f"{base}_p{pno}"[:31]
                sheet = "".join(c for c in sheet if c not in "[]:*?/\\")
                i = 1
                while sheet in used_names:
                    suffix = f"_{i}"
                    sheet = (f"{base}_p{pno}"[:31 - len(suffix)] + suffix)
                    sheet = "".join(c for c in sheet if c not in "[]:*?/\\")
                    i += 1
                used_names.add(sheet)

                df.to_excel(writer, sheet_name=sheet, index=False)
                self._style(writer.sheets[sheet], df)

    def _style(self, ws, df):
        """套用样式"""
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


def main():
    root = tk.Tk()
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    PDFExtractGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
