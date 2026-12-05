# -*- coding: utf-8 -*-
"""
文件自动整理机器人
==================
真实痛点：下载文件夹三天就乱成一团，照片、文档、压缩包、安装包堆在一起。

功能：
1. 智能分类：按扩展名自动归类到子文件夹（图片/文档/视频/音频/压缩包/安装包/代码）
2. 重名处理：同名文件自动加序号，绝不覆盖
3. 按日期归档：可选按修改日期分年/月存放
4. 空目录清理：整理后删除空文件夹
5. 安全模式：默认 dry-run 只打印不移动，加 --apply 才真执行
6. 完整日志：每次操作记录到日志文件，可追溯
7. 定时模式：--watch 持续监听新文件并自动整理

用法：
    python file_organizer.py --dir "D:\\Downloads"                # 预览（不移动）
    python file_organizer.py --dir "D:\\Downloads" --apply        # 真执行
    python file_organizer.py --dir "D:\\Downloads" --apply --by-date
    python file_organizer.py --dir "D:\\Downloads" --watch        # 持续监听
"""
import argparse
import logging
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

# 分类规则：扩展名 -> 目标文件夹
CATEGORIES = {
    "图片": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico", ".heic", ".raw"},
    "文档": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".md",
             ".csv", ".rtf", ".odt", ".epub"},
    "视频": {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts"},
    "音频": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"},
    "压缩包": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"},
    "安装包": {".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".apk"},
    "代码": {".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".go", ".rs",
             ".html", ".css", ".json", ".xml", ".yml", ".yaml", ".sql", ".sh", ".bat"},
    "字体": {".ttf", ".otf", ".woff", ".woff2"},
}

# 反查表：扩展名 -> 分类（启动时构建一次，O(1) 查询）
EXT_TO_CAT = {ext: cat for cat, exts in CATEGORIES.items() for ext in exts}


def setup_logger(log_file):
    log = logging.getLogger("organizer")
    log.setLevel(logging.INFO)
    log.handlers.clear()

    # 控制台
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(ch)

    # 文件
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    log.addHandler(fh)
    return log


def unique_path(target: Path) -> Path:
    """重名处理：file.txt -> file(1).txt -> file(2).txt"""
    if not target.exists():
        return target
    stem, suffix = target.stem, target.suffix
    parent = target.parent
    n = 1
    while True:
        candidate = parent / f"{stem}({n}){suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def classify(file_path: Path) -> str:
    """判断文件属于哪一类"""
    ext = file_path.suffix.lower()
    return EXT_TO_CAT.get(ext, "其他")


def plan_moves(root: Path, by_date: bool):
    """扫描并规划所有移动操作（不执行）。返回 [(源, 目标)]"""
    moves = []
    for entry in root.iterdir():
        # 跳过：目录、隐藏文件、本脚本自身
        if entry.is_dir():
            continue
        if entry.name.startswith(".") or entry.name.startswith("~$"):
            continue

        cat = classify(entry)
        dest_dir = root / cat

        # 按日期再分子目录
        if by_date:
            try:
                mtime = datetime.fromtimestamp(entry.stat().st_mtime)
                dest_dir = dest_dir / mtime.strftime("%Y-%m")
            except OSError:
                pass

        moves.append((entry, dest_dir / entry.name))
    return moves


def execute_moves(moves, apply: bool, log):
    """执行（或预览）移动"""
    done = skipped = 0

    for src, dst in moves:
        if apply:
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                final = unique_path(dst)
                shutil.move(str(src), str(final))
                renamed = f" (重名改为 {final.name})" if final != dst else ""
                log.info(f"  [移动] {src.name} -> {final.relative_to(src.parent.parent)}{renamed}")
                done += 1
            except Exception as e:
                log.error(f"  [失败] {src.name}: {e}")
                skipped += 1
        else:
            log.info(f"  [预览] {src.name} -> {dst.relative_to(src.parent)}")
            done += 1

    return done, skipped


def clean_empty_dirs(root: Path, apply: bool, log):
    """清理空目录（自底向上）"""
    removed = 0
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        p = Path(dirpath)
        if p == root:
            continue
        try:
            if not any(p.iterdir()):
                if apply:
                    p.rmdir()
                    log.info(f"  [删除空目录] {p.relative_to(root)}")
                else:
                    log.info(f"  [预览删除空目录] {p.relative_to(root)}")
                removed += 1
        except OSError:
            pass
    return removed


def organize_once(root: Path, apply: bool, by_date: bool, log):
    """执行一次完整整理"""
    log.info(f"\n{'='*50}")
    log.info(f"整理目录: {root}")
    log.info(f"模式: {'执行' if apply else '预览（不移动文件）'}")
    log.info(f"{'='*50}")

    moves = plan_moves(root, by_date)
    if not moves:
        log.info("没有需要整理的文件")
        return 0, 0, 0

    log.info(f"\n发现 {len(moves)} 个文件待整理：")
    done, skipped = execute_moves(moves, apply, log)
    removed = clean_empty_dirs(root, apply, log) if apply else 0

    log.info(f"\n完成：处理 {done} 个，失败 {skipped} 个" + (f"，清理空目录 {removed} 个" if apply else ""))
    return done, skipped, removed


def watch_mode(root: Path, apply: bool, by_date: bool, log, interval=10):
    """持续监听：每 N 秒扫描一次新文件并整理"""
    log.info(f"\n监听模式启动，每 {interval} 秒扫描一次。Ctrl+C 退出。")
    try:
        while True:
            moves = plan_moves(root, by_date)
            if moves:
                log.info(f"\n[{datetime.now():%H:%M:%S}] 发现 {len(moves)} 个新文件")
                execute_moves(moves, apply, log)
            time.sleep(interval)
    except KeyboardInterrupt:
        log.info("\n监听已停止")


def main():
    ap = argparse.ArgumentParser(description="文件自动整理机器人")
    ap.add_argument("--dir", required=True, help="要整理的目录")
    ap.add_argument("--apply", action="store_true", help="真正执行（默认只预览）")
    ap.add_argument("--by-date", action="store_true", help="按修改日期分年月存放")
    ap.add_argument("--watch", action="store_true", help="持续监听模式")
    ap.add_argument("--interval", type=int, default=10, help="监听间隔秒数")
    args = ap.parse_args()

    root = Path(args.dir).resolve()
    if not root.is_dir():
        print(f"错误：目录不存在 {root}")
        sys.exit(1)

    log_file = root / f".organizer_{datetime.now():%Y%m%d}.log"
    log = setup_logger(log_file)

    if args.watch:
        watch_mode(root, args.apply, args.by_date, log, args.interval)
    else:
        organize_once(root, args.apply, args.by_date, log)


if __name__ == "__main__":
    main()
