# -*- coding: utf-8 -*-
"""
GitHub 仓库数据采集器
=====================
一个生产级爬虫示范：反爬友好的限速、指数退避重试、增量断点续传、结构化导出。

用法：
    python github_spider.py --keyword "web scraping" --pages 3 --out repos.csv
    python github_spider.py --keyword python --pages 5 --format json

特点：
- 自动限速（GitHub 未认证 API 60 次/小时，脚本内置节流）
- 指数退避重试，遇到 403/429 自动等待
- 断点续传：中断后重跑不重复抓取
- 支持 CSV / JSON 两种输出
- 完整日志，便于排查
"""
import argparse
import csv
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

API = "https://api.github.com/search/repositories"
STATE_FILE = ".spider_state.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("spider")

# 抓取字段（展示用，按需增删）
FIELDS = [
    "full_name", "html_url", "description", "language",
    "stargazers_count", "forks_count", "open_issues_count",
    "created_at", "updated_at", "topics",
]


def load_state():
    """读取断点状态：已抓过的页码"""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"done_pages": [], "items": []}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def fetch(url, max_retries=5):
    """带指数退避的请求。GitHub 403/429 时会返回 reset 时间，这里自动等待。"""
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; RepoSpider/1.0)",
        "Accept": "application/vnd.github+json",
    }
    # 可选：配置 token 提高限额（未配置则 60 次/小时）
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            # 403/429 = 限流；500+ = 服务端抖动。两类都值得重试
            if e.code in (403, 429):
                wait = 60 * attempt
                log.warning(f"触发限流 (HTTP {e.code})，等待 {wait}s 后重试 [{attempt}/{max_retries}]")
                time.sleep(wait)
            elif e.code >= 500:
                wait = 2 ** attempt
                log.warning(f"服务端错误 (HTTP {e.code})，{wait}s 后重试 [{attempt}/{max_retries}]")
                time.sleep(wait)
            else:
                log.error(f"请求失败 HTTP {e.code}: {e.reason}")
                raise
        except (urllib.error.URLError, TimeoutError) as e:
            wait = 2 ** attempt
            log.warning(f"网络异常 ({e})，{wait}s 后重试 [{attempt}/{max_retries}]")
            time.sleep(wait)
    raise RuntimeError(f"重试 {max_retries} 次仍失败: {url}")


def parse_item(raw):
    """从原始响应提取需要的字段"""
    row = {}
    for f in FIELDS:
        v = raw.get(f)
        if f == "topics":
            v = ",".join(v) if isinstance(v, list) else ""
        row[f] = v
    return row


def crawl(keyword, pages, per_page=30, resume=True, on_log=None):
    """主抓取流程：按页遍历，支持断点续传

    on_log: 可选回调，GUI 用来实时显示进度（默认用 logging）
    """
    def emit(msg):
        log.info(msg)
        if on_log:
            on_log(msg)

    state = load_state() if resume else {"done_pages": [], "items": []}
    done = set(state["done_pages"])
    items = state["items"]

    for page in range(1, pages + 1):
        if page in done:
            emit(f"第 {page} 页已抓过，跳过（断点续传）")
            continue

        q = urllib.parse.urlencode({
            "q": keyword,
            "sort": "stars",
            "order": "desc",
            "per_page": per_page,
            "page": page,
        })
        url = f"{API}?{q}"
        emit(f"抓取第 {page}/{pages} 页: {keyword}")

        try:
            data = fetch(url)
        except RuntimeError as e:
            emit(f"错误: {e}")
            break

        batch = data.get("items", [])
        if not batch:
            emit("没有更多数据，提前结束")
            break

        for raw in batch:
            items.append(parse_item(raw))
        done.add(page)

        # 每页保存一次，中断不丢进度
        state["done_pages"] = sorted(done)
        state["items"] = items
        save_state(state)
        emit(f"  累计 {len(items)} 条")

        # 礼貌延迟：未认证 API 建议 ≥1s/请求
        time.sleep(1.2)

    return items


def export(items, out_path, fmt):
    """导出为 CSV 或 JSON"""
    if fmt == "json":
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
    else:
        with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(items)
    log.info(f"已导出 {len(items)} 条到 {out_path}")


def main():
    ap = argparse.ArgumentParser(description="GitHub 仓库采集器")
    ap.add_argument("--keyword", default="web scraping", help="搜索关键词")
    ap.add_argument("--pages", type=int, default=3, help="抓取页数（每页30条）")
    ap.add_argument("--out", default="repos.csv", help="输出文件")
    ap.add_argument("--format", choices=["csv", "json"], default=None, help="输出格式（默认按扩展名推断）")
    ap.add_argument("--no-resume", action="store_true", help="忽略断点，重新抓取")
    args = ap.parse_args()

    fmt = args.format or ("json" if args.out.endswith(".json") else "csv")

    log.info(f"开始采集: keyword='{args.keyword}' pages={args.pages}")
    t0 = time.time()
    items = crawl(args.keyword, args.pages, resume=not args.no_resume)
    export(items, args.out, fmt)
    log.info(f"完成，耗时 {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
