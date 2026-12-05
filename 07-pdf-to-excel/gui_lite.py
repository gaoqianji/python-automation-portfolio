# -*- coding: utf-8 -*-
"""
PDF 表格提取器 —— 轻量版 GUI
============================
只支持文字版 PDF（不含 OCR），体积小、启动快。

和完整版的区别：
  - 不含 rapidocr / onnxruntime（省 68MB）
  - 扫描件会提示"请用完整版"

适用：客户明确知道自己的 PDF 是文字版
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
    import pdfplumber
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("缺少依赖", f"请先安装：\n\npip install pdfplumber pandas openpyxl\n\n错误: {e}")
    sys.exit(1)


HEADER_FILL = PatternFill("solid", fgColor="2E5C8A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


class PDFExtractLiteGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF 表格提取器（轻量版）")
        self.root.geometry("760x600")
        self.root.minsize(700, 540)

        self.log_queue = queue.Queue()
        self.worker = None
        self.input_dir = ""
        self.output_path = ""

        self._build_ui()
        self._poll_log()

    def _build_ui(self):
        ttk.Label(
            self.root,
            text="提取 PDF 里的表格到 Excel —— 适用于文字版 PDF（可选择文字）",
            foreground="#555",
        ).pack(pady=(14, 10), padx=16, anchor="w")

        # 输入
        f1 = ttk.LabelFrame(self.root, text="1. 选择 PDF 所在文件夹", padding=12)
        f1.pack(fill="x", padx=14, pady=6)
        self.dir_var = tk.StringVar(value="（未选择）")
        ttk.Label(f1, textvariable=self.dir_var, foreground="#0066cc",
                  width=58, anchor="w").pack(side="left")
        ttk.Button(f1, text="浏览...", command=self.choose_dir).pack(side="right")

        # 输出
        f2 = ttk.LabelFrame(self.root, text="2. 结果保存位置", padding=12)
        f2.pack(fill="x", padx=14, pady=6)
        self.out_var = tk.StringVar(value="（自动保存到输入文件夹）")
        ttk.Label(f2, textvariable=self.out_var, foreground="#0066cc",
                  width=58, anchor="w").pack(side="left")
        ttk.Button(f2, text="另存为...", command=self.choose_output).pack(side="right")

        # 提示
        tip = ttk.Label(
            self.root,
            text="提示：如果 PDF 是扫描件（无法选中文字），请使用完整版提取器",
            foreground="#cc6600",
        )
        tip.pack(padx=16, pady=(8, 0), anchor="w")

        # 按钮
        btn = ttk.Frame(self.root)
        btn.pack(fill="x", padx=14, pady=10)
        self.start_btn = ttk.Button(btn, text="开始提取", command=self.start)
        self.start_btn.pack(side="left")
        self.open_btn = ttk.Button(btn, text="打开结果", command=self.open_result, state="disabled")
        self.open_btn.pack(side="left", padx=8)
        self.progress = ttk.Progressbar(btn, mode="indeterminate", length=150)
        self.progress.pack(side="right")

        # 日志
        lf = ttk.LabelFrame(self.root, text="处理过程", padding=8)
        lf.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        self.log_text = tk.Text(lf, wrap="word", height=14, font=("Consolas", 9),
                                state="disabled", background="#1e1e1e", foreground="#d4d4d4")
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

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
            n = len([f for f in os.listdir(d) if f.lower().endswith(".pdf")])
            self.log(f"已选择: {d}")
            self.log(f"检测到 {n} 个 PDF")

    def choose_output(self):
        p = filedialog.asksaveasfilename(
            defaultextension=".xlsx", filetypes=[("Excel 文件", "*.xlsx")],
            initialfile="提取结果.xlsx")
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
            messagebox.showwarning("提示", "请先选择 PDF 文件夹")
            return

        out = self.output_path or os.path.join(self.input_dir, "提取结果.xlsx")
        self.output_path = out

        self.start_btn.configure(state="disabled")
        self.open_btn.configure(state="disabled")
        self.progress.start(12)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

        self.worker = threading.Thread(target=self._run, args=(self.input_dir, out), daemon=True)
        self.worker.start()

    def _run(self, input_dir, output):
        try:
            pdfs = sorted({f for f in os.listdir(input_dir) if f.lower().endswith(".pdf")})
            if not pdfs:
                self.log("文件夹里没有 PDF")
                return

            self.log(f"找到 {len(pdfs)} 个 PDF")
            self.log("=" * 50)

            all_tables = []
            scanned = []

            for name in pdfs:
                path = os.path.join(input_dir, name)
                self.log(f"\n处理: {name}")

                if not self._has_text_layer(path):
                    self.log("  [跳过] 这是扫描件，无法提取文字")
                    self.log("  请使用完整版提取器（含 OCR）")
                    scanned.append(name)
                    continue

                try:
                    tables = self._extract(path)
                    for pno, tbl in tables:
                        all_tables.append((name, pno, tbl))
                    self.log(f"  提取 {len(tables)} 个表格")
                except Exception as e:
                    self.log(f"  失败: {e}")

            if scanned:
                self.log("\n" + "!" * 50)
                self.log(f"有 {len(scanned)} 个扫描件无法处理：")
                for s in scanned:
                    self.log(f"  - {s}")

            if not all_tables:
                self.log("\n没有提取到表格")
                return

            self.log("\n" + "=" * 50)
            self.log("生成 Excel...")
            self._write(all_tables, output)
            self.log(f"\n完成！{len(all_tables)} 个表格")
            self.log(f"保存到: {output}")

            self.root.after(0, lambda: self.open_btn.configure(state="normal"))
            self.root.after(0, lambda: messagebox.showinfo(
                "完成", f"提取完成！\n\n{len(all_tables)} 个表格\n{output}"
                        + (f"\n\n注意：{len(scanned)} 个扫描件被跳过" if scanned else "")))

        except Exception as e:
            self.log(f"\n出错: {e}")
            import traceback
            self.log(traceback.format_exc())
            self.root.after(0, lambda: messagebox.showerror("出错", str(e)))
        finally:
            self.root.after(0, self.progress.stop)
            self.root.after(0, lambda: self.start_btn.configure(state="normal"))

    def _has_text_layer(self, path):
        try:
            with pdfplumber.open(path) as pdf:
                if not pdf.pages:
                    return False
                text = pdf.pages[0].extract_text() or ""
                return len(text.strip()) > 20
        except Exception:
            return False

    def _extract(self, path):
        results = []
        with pdfplumber.open(path) as pdf:
            for pno, page in enumerate(pdf.pages, 1):
                for table in page.extract_tables():
                    if not table or len(table) < 2:
                        continue
                    results.append((pno, table))
        return results

    def _write(self, all_tables, output):
        used = set()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            ov = pd.DataFrame([{
                "源文件": n, "页码": p,
                "行数": len(t), "列数": len(t[0]) if t else 0
            } for n, p, t in all_tables])
            ov.to_excel(writer, sheet_name="概览", index=False)
            self._style(writer.sheets["概览"], ov)

            for n, pno, tbl in all_tables:
                if not tbl:
                    continue
                header = [str(c).strip() if c else f"列{i+1}" for i, c in enumerate(tbl[0])]
                data = tbl[1:] if len(tbl) > 1 else []
                data = [list(r) + [""] * (len(header) - len(r)) for r in data]
                df = pd.DataFrame(data, columns=header) if data else pd.DataFrame(columns=header)

                base = os.path.splitext(n)[0][:16]
                sheet = "".join(c for c in f"{base}_p{pno}" if c not in "[]:*?/\\")[:31]
                i = 1
                while sheet in used:
                    sheet = ("".join(c for c in f"{base}_p{pno}" if c not in "[]:*?/\\")[:28] + f"_{i}")
                    i += 1
                used.add(sheet)

                df.to_excel(writer, sheet_name=sheet, index=False)
                self._style(writer.sheets[sheet], df)

    def _style(self, ws, df):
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
            ml = len(str(col))
            for v in df[col].head(50):
                w = sum(2 if ord(ch) > 127 else 1 for ch in str(v))
                ml = max(ml, w)
            ws.column_dimensions[get_column_letter(c)].width = min(ml + 3, 45)
        ws.freeze_panes = "A2"


def main():
    root = tk.Tk()
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    PDFExtractLiteGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
