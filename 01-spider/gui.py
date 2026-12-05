# -*- coding: utf-8 -*-
"""
GitHub 仓库采集器 —— 图形界面版
================================
为什么做这个：命令行工具对非技术客户不友好。
这个 GUI 让客户双击就能用，不需要懂命令行。

依赖：仅标准库 tkinter（Python 自带），零额外安装。
"""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# 导入核心逻辑（复用命令行版的代码，不重复实现）
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from github_spider import crawl, export, FIELDS


class SpiderGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("GitHub 仓库采集器")
        self.root.geometry("720x600")
        self.root.minsize(680, 540)

        self.log_queue = queue.Queue()
        self.worker = None

        self._build_ui()
        self._poll_log()

    def _build_ui(self):
        # 顶部参数区
        top = ttk.LabelFrame(self.root, text="采集参数", padding=12)
        top.pack(fill="x", padx=14, pady=(14, 8))

        ttk.Label(top, text="搜索关键词：").grid(row=0, column=0, sticky="w", pady=4)
        self.kw_var = tk.StringVar(value="excel automation")
        ttk.Entry(top, textvariable=self.kw_var, width=34).grid(row=0, column=1, sticky="w", padx=(0, 20))

        ttk.Label(top, text="采集页数：").grid(row=0, column=2, sticky="w", pady=4)
        self.pages_var = tk.StringVar(value="3")
        ttk.Spinbox(top, from_=1, to=50, textvariable=self.pages_var, width=8).grid(row=0, column=3, sticky="w")

        ttk.Label(top, text="（每页 30 条）", foreground="#888").grid(row=0, column=4, sticky="w", padx=(6, 0))

        # 输出格式
        ttk.Label(top, text="输出格式：").grid(row=1, column=0, sticky="w", pady=4)
        self.fmt_var = tk.StringVar(value="CSV")
        fmt_frame = ttk.Frame(top)
        fmt_frame.grid(row=1, column=1, sticky="w", pady=4)
        ttk.Radiobutton(fmt_frame, text="CSV（Excel 可打开）", variable=self.fmt_var,
                        value="CSV").pack(side="left", padx=(0, 14))
        ttk.Radiobutton(fmt_frame, text="JSON", variable=self.fmt_var, value="JSON").pack(side="left")

        # 断点续传
        self.resume_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="断点续传（中断后重跑不重复抓取）",
                        variable=self.resume_var).grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))

        # 按钮区
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", padx=14, pady=8)

        self.start_btn = ttk.Button(btn_frame, text="开始采集", command=self.start)
        self.start_btn.pack(side="left")

        ttk.Button(btn_frame, text="保存到...", command=self.choose_output).pack(side="left", padx=8)

        self.open_btn = ttk.Button(btn_frame, text="打开结果文件夹", command=self.open_folder, state="disabled")
        self.open_btn.pack(side="left")

        self.progress = ttk.Progressbar(btn_frame, mode="indeterminate", length=140)
        self.progress.pack(side="right")

        # 日志区
        log_frame = ttk.LabelFrame(self.root, text="运行日志", padding=8)
        log_frame.pack(fill="both", expand=True, padx=14, pady=(4, 14))

        self.log_text = tk.Text(log_frame, wrap="word", height=16,
                                font=("Consolas", 9), state="disabled",
                                background="#1e1e1e", foreground="#d4d4d4",
                                insertbackground="#d4d4d4")
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        self.log_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 输出路径
        self.out_path = os.path.join(os.getcwd(), "repos.csv")

    def log(self, msg):
        self.log_queue.put(msg)

    def _poll_log(self):
        """定时从队列取日志，避免跨线程操作 UI"""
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

    def choose_output(self):
        fmt = self.fmt_var.get()
        ext = ".csv" if fmt == "CSV" else ".json"
        path = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[("CSV 文件", "*.csv")] if fmt == "CSV" else [("JSON 文件", "*.json")],
            initialfile="repos" + ext,
        )
        if path:
            self.out_path = path
            self.log(f"输出路径已设为: {path}")

    def open_folder(self):
        folder = os.path.dirname(self.out_path)
        if os.path.exists(folder):
            os.startfile(folder) if os.name == "nt" else os.system(f'xdg-open "{folder}"')

    def start(self):
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("提示", "任务正在进行中，请等待完成")
            return

        kw = self.kw_var.get().strip()
        if not kw:
            messagebox.showwarning("提示", "请填写搜索关键词")
            return

        try:
            pages = int(self.pages_var.get())
            if pages < 1 or pages > 50:
                raise ValueError
        except ValueError:
            messagebox.showwarning("提示", "页数请填写 1-50 之间的整数")
            return

        fmt = "json" if self.fmt_var.get() == "JSON" else "csv"
        ext = ".json" if fmt == "json" else ".csv"
        if not self.out_path.lower().endswith(ext):
            self.out_path = os.path.splitext(self.out_path)[0] + ext

        self.start_btn.configure(state="disabled")
        self.open_btn.configure(state="disabled")
        self.progress.start(12)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

        self.worker = threading.Thread(
            target=self._run, args=(kw, pages, fmt, self.resume_var.get()), daemon=True
        )
        self.worker.start()

    def _run(self, kw, pages, fmt, resume):
        """后台线程执行采集"""
        try:
            self.log(f"开始采集：关键词='{kw}' 页数={pages}")
            self.log("-" * 50)

            # 复用命令行版的核心函数
            items = crawl(kw, pages, resume=resume, on_log=self.log)

            self.log("-" * 50)
            self.log(f"采集完成，共 {len(items)} 条")

            export(items, self.out_path, fmt)
            self.log(f"已保存到: {self.out_path}")
            self.log("")
            self.log("✅ 完成！点击「打开结果文件夹」查看")

            self.root.after(0, lambda: self.open_btn.configure(state="normal"))

        except Exception as e:
            self.log(f"❌ 出错: {e}")
            self.root.after(0, lambda: messagebox.showerror("采集失败", str(e)))
        finally:
            self.root.after(0, self.progress.stop)
            self.root.after(0, lambda: self.start_btn.configure(state="normal"))


def main():
    root = tk.Tk()
    try:
        # Windows 高 DPI 适配
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    SpiderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
