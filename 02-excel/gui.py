# -*- coding: utf-8 -*-
"""
Excel 批量报表生成器 —— 图形界面版
====================================
目标用户：财务、行政、运营 —— 他们不会用命令行。

操作流程：
  1. 选一个装 Excel 的文件夹
  2. 点「开始生成」
  3. 等着，完成后自动打开报表

依赖：tkinter（自带）+ pandas + openpyxl
"""
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from excel_report import merge_files, clean, summarize, write_report, make_demo_data
except ImportError as e:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("缺少依赖", f"请先安装依赖：\n\npip install pandas openpyxl\n\n错误: {e}")
    sys.exit(1)


class ExcelReportGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Excel 批量报表生成器")
        self.root.geometry("760x620")
        self.root.minsize(700, 560)

        self.log_queue = queue.Queue()
        self.worker = None
        self.input_dir = ""
        self.output_path = ""

        self._build_ui()
        self._poll_log()

    def _build_ui(self):
        # 说明
        intro = ttk.Label(
            self.root,
            text="把几十个 Excel 合并成一份带格式的汇总报表 —— 原本半天的活，30 秒完成",
            foreground="#555",
        )
        intro.pack(pady=(14, 10), padx=16, anchor="w")

        # 输入目录
        dir_frame = ttk.LabelFrame(self.root, text="1. 选择 Excel 所在文件夹", padding=12)
        dir_frame.pack(fill="x", padx=14, pady=6)

        self.dir_var = tk.StringVar(value="（未选择）")
        ttk.Label(dir_frame, textvariable=self.dir_var, foreground="#0066cc",
                  width=56, anchor="w").pack(side="left")
        ttk.Button(dir_frame, text="浏览...", command=self.choose_dir).pack(side="right")

        # 输出文件
        out_frame = ttk.LabelFrame(self.root, text="2. 报表保存位置", padding=12)
        out_frame.pack(fill="x", padx=14, pady=6)

        self.out_var = tk.StringVar(value="（自动保存到输入文件夹）")
        ttk.Label(out_frame, textvariable=self.out_var, foreground="#0066cc",
                  width=56, anchor="w").pack(side="left")
        ttk.Button(out_frame, text="另存为...", command=self.choose_output).pack(side="right")

        # 按钮区
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", padx=14, pady=10)

        self.start_btn = ttk.Button(btn_frame, text="开始生成报表", command=self.start)
        self.start_btn.pack(side="left")

        self.demo_btn = ttk.Button(btn_frame, text="生成示例数据试试", command=self.make_demo)
        self.demo_btn.pack(side="left", padx=8)

        self.open_btn = ttk.Button(btn_frame, text="打开报表", command=self.open_report, state="disabled")
        self.open_btn.pack(side="left")

        self.progress = ttk.Progressbar(btn_frame, mode="indeterminate", length=150)
        self.progress.pack(side="right")

        # 日志
        log_frame = ttk.LabelFrame(self.root, text="处理过程", padding=8)
        log_frame.pack(fill="both", expand=True, padx=14, pady=(4, 14))

        self.log_text = tk.Text(log_frame, wrap="word", height=16,
                                font=("Consolas", 9), state="disabled",
                                background="#1e1e1e", foreground="#d4d4d4")
        sb = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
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
        d = filedialog.askdirectory(title="选择包含 Excel 文件的文件夹")
        if d:
            self.input_dir = d
            self.dir_var.set(d)
            # 数一下有多少 Excel
            count = len([f for f in os.listdir(d)
                         if f.lower().endswith((".xlsx", ".xls")) and not f.startswith("~$")])
            self.log(f"已选择: {d}")
            self.log(f"检测到 {count} 个 Excel 文件")

    def choose_output(self):
        p = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel 文件", "*.xlsx")],
            initialfile="汇总报表.xlsx",
        )
        if p:
            self.output_path = p
            self.out_var.set(p)

    def make_demo(self):
        """生成示例数据，让用户先体验"""
        d = filedialog.askdirectory(title="选择生成示例数据的文件夹")
        if not d:
            return
        self.log(f"正在 {d} 生成示例数据...")
        try:
            make_demo_data(d, files=4)
            self.log("✅ 示例数据已生成，可以点「开始生成报表」了")
            self.input_dir = d
            self.dir_var.set(d)
        except Exception as e:
            self.log(f"❌ 生成失败: {e}")

    def open_report(self):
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
            messagebox.showwarning("提示", "请先选择包含 Excel 的文件夹")
            return

        out = self.output_path or os.path.join(self.input_dir, "汇总报表.xlsx")
        self.output_path = out

        self.start_btn.configure(state="disabled")
        self.demo_btn.configure(state="disabled")
        self.open_btn.configure(state="disabled")
        self.progress.start(12)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

        self.worker = threading.Thread(target=self._run, args=(self.input_dir, out), daemon=True)
        self.worker.start()

    def _run(self, input_dir, output_path):
        try:
            self.log("=== 步骤 1/4：合并文件 ===")
            df = merge_files(input_dir, on_log=self.log)

            self.log("")
            self.log("=== 步骤 2/4：清洗数据 ===")
            df = clean(df, on_log=self.log)

            self.log("")
            self.log("=== 步骤 3/4：生成汇总 ===")
            summaries = summarize(df, on_log=self.log)

            self.log("")
            self.log("=== 步骤 4/4：输出报表 ===")
            write_report(df, summaries, output_path, on_log=self.log)

            self.log("")
            self.log(f"✅ 完成！报表已保存到：")
            self.log(f"   {output_path}")
            self.log("")
            self.log("点击「打开报表」查看结果")

            self.root.after(0, lambda: self.open_btn.configure(state="normal"))
            self.root.after(0, lambda: messagebox.showinfo(
                "完成", f"报表已生成！\n\n{output_path}\n\n共 {len(df)} 行数据"))

        except Exception as e:
            self.log(f"❌ 出错: {e}")
            import traceback
            self.log(traceback.format_exc())
            self.root.after(0, lambda: messagebox.showerror("处理失败", str(e)))
        finally:
            self.root.after(0, self.progress.stop)
            self.root.after(0, lambda: self.start_btn.configure(state="normal"))
            self.root.after(0, lambda: self.demo_btn.configure(state="normal"))


def main():
    root = tk.Tk()
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    ExcelReportGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
