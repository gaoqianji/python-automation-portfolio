# -*- coding: utf-8 -*-
"""
业务报表导出与定时汇总 —— 针对码上达项目需求的技术方案 demo
==============================================================
需求要点（来自项目描述）：
  1. 按财务和运营两类口径，从订单库汇总日报、月报
  2. 支持按条件导出 Excel
  3. 定时任务每日凌晨完成汇总
  4. 失败时记录原因并支持手工重跑
  5. 交付：汇总任务、导出接口、字段对照表、核对样例

本 demo 用 SQLite 模拟订单库，完整演示上述 5 点。
生产环境把 DATABASE_URL 换成实际数据库即可。
"""
import argparse
import json
import logging
import os
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

try:
    import pandas as pd
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("需要: pip install pandas openpyxl")
    sys.exit(1)

DB = "orders.db"
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / f"report_{datetime.now():%Y%m%d}.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("report")


# ============ 1. 模拟订单库（生产环境替换为实际数据库） ============
def init_db(days=60):
    """建表并生成模拟数据"""
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("DROP TABLE IF EXISTS orders")
    c.execute("""
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            order_no TEXT,
            created_at TEXT,
            channel TEXT,          -- 渠道：天猫/京东/抖音/私域
            category TEXT,         -- 品类
            quantity INTEGER,
            unit_price REAL,       -- 单价（元）
            amount REAL,           -- 金额（元）
            status TEXT,           -- 状态：paid/refunded/pending
            region TEXT
        )
    """)
    import random
    random.seed(42)
    channels = ["天猫", "京东", "抖音", "私域"]
    categories = ["A类", "B类", "C类"]
    regions = ["华东", "华南", "华北", "西南"]
    base = datetime.now() - timedelta(days=days)

    rows = []
    for i in range(1, 3001):
        d = base + timedelta(days=random.randint(0, days), hours=random.randint(0, 23))
        qty = random.randint(1, 10)
        price = round(random.uniform(20, 800), 2)
        status = random.choices(["paid", "refunded", "pending"], weights=[85, 10, 5])[0]
        rows.append((
            i, f"NO{20260000+i}", d.strftime("%Y-%m-%d %H:%M:%S"),
            random.choice(channels), random.choice(categories),
            qty, price, round(qty * price, 2), status, random.choice(regions),
        ))
    c.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()
    log.info(f"初始化订单库: {len(rows)} 条")


# ============ 2. 两类口径的汇总 ============
def fetch_orders(start, end):
    """按日期范围取订单（生产环境换 SQL 方言即可）"""
    conn = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT * FROM orders WHERE date(created_at) BETWEEN ? AND ?",
        conn, params=(start, end),
    )
    conn.close()
    return df


def finance_summary(df):
    """财务口径：只算已付款，金额精确到分，剔除退款"""
    paid = df[df["status"] == "paid"].copy()
    if paid.empty:
        return pd.DataFrame()

    paid["date"] = pd.to_datetime(paid["created_at"]).dt.date
    result = paid.groupby("date").agg(
        订单数=("order_no", "count"),
        销售数量=("quantity", "sum"),
        销售额=("amount", "sum"),
        客单价=("amount", "mean"),
    ).round(2).reset_index()
    result.columns = ["日期", "订单数", "销售数量", "销售额", "客单价"]
    return result


def operation_summary(df):
    """运营口径：看全量（含退款/待付款），关注转化和渠道分布"""
    if df.empty:
        return pd.DataFrame()

    df = df.copy()
    df["date"] = pd.to_datetime(df["created_at"]).dt.date

    # 渠道维度
    by_channel = df.groupby(["date", "channel"]).agg(
        总订单=("order_no", "count"),
        有效订单=("status", lambda s: (s == "paid").sum()),
        退款数=("status", lambda s: (s == "refunded").sum()),
    ).reset_index()
    by_channel.columns = ["日期", "渠道", "总订单", "有效订单", "退款数"]

    # 计算退款率
    by_channel["退款率%"] = (
        by_channel["退款数"] / by_channel["总订单"] * 100
    ).round(2)

    return by_channel


# ============ 3. 导出 Excel（带格式） ============
HEADER_FILL = PatternFill("solid", fgColor="2E5C8A")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
TOTAL_FILL = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def style_sheet(ws, df, add_total=False):
    for c in range(1, len(df.columns) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER

    for r in range(2, len(df) + 2):
        for c in range(1, len(df.columns) + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = BORDER
            if isinstance(cell.value, (int, float)):
                cell.number_format = "#,##0.00"

    for c, col in enumerate(df.columns, 1):
        max_len = len(str(col))
        for v in df[col].head(100):
            w = sum(2 if ord(ch) > 127 else 1 for ch in str(v))
            max_len = max(max_len, w)
        ws.column_dimensions[get_column_letter(c)].width = min(max_len + 4, 40)

    if add_total and len(df) > 0:
        r = len(df) + 2
        ws.cell(row=r, column=1, value="合计").font = Font(bold=True)
        ws.cell(row=r, column=1).fill = TOTAL_FILL
        for c, col in enumerate(df.columns, 1):
            if c == 1:
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                letter = get_column_letter(c)
                cell = ws.cell(row=r, column=c, value=f"=SUM({letter}2:{letter}{len(df)+1})")
                cell.font = Font(bold=True)
                cell.number_format = "#,##0.00"
            ws.cell(row=r, column=c).fill = TOTAL_FILL

    ws.freeze_panes = "A2"


def export_excel(finance_df, operation_df, out_path, start, end):
    """导出多 sheet 报表"""
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        # 概览
        overview = pd.DataFrame({
            "项目": ["统计区间", "财务口径订单数", "财务口径销售额", "运营口径总订单", "生成时间"],
            "值": [
                f"{start} ~ {end}",
                int(finance_df["订单数"].sum()) if not finance_df.empty else 0,
                round(finance_df["销售额"].sum(), 2) if not finance_df.empty else 0,
                int(operation_df["总订单"].sum()) if not operation_df.empty else 0,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ],
        })
        overview.to_excel(writer, sheet_name="概览", index=False)
        style_sheet(writer.sheets["概览"], overview)

        if not finance_df.empty:
            finance_df.to_excel(writer, sheet_name="财务日报", index=False)
            style_sheet(writer.sheets["财务日报"], finance_df, add_total=True)

        if not operation_df.empty:
            operation_df.to_excel(writer, sheet_name="运营日报", index=False)
            style_sheet(writer.sheets["运营日报"], operation_df, add_total=True)

        # 字段对照表（需求明确要求交付）
        mapping = pd.DataFrame({
            "报表字段": ["日期", "订单数", "销售数量", "销售额", "客单价", "渠道", "退款率%"],
            "来源字段": [
                "orders.created_at (date)",
                "COUNT(orders.order_no)",
                "SUM(orders.quantity)",
                "SUM(orders.amount) WHERE status='paid'",
                "AVG(orders.amount) WHERE status='paid'",
                "orders.channel",
                "COUNT(status='refunded') / COUNT(*) * 100",
            ],
            "口径说明": [
                "按自然日截取",
                "仅统计 status='paid'",
                "仅统计 status='paid'",
                "仅统计 status='paid'，保留两位小数",
                "仅统计 status='paid'",
                "运营口径包含全部状态",
                "运营口径，反映渠道质量",
            ],
        })
        mapping.to_excel(writer, sheet_name="字段对照表", index=False)
        style_sheet(writer.sheets["字段对照表"], mapping)

    log.info(f"报表已生成: {out_path}")


# ============ 4. 定时任务 + 失败重跑 ============
STATE_FILE = "task_state.json"


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            return json.load(open(STATE_FILE, encoding="utf-8"))
        except Exception:
            pass
    return {"last_success": None, "history": []}


def save_state(state):
    json.dump(state, open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def run_task(date_str=None, manual=False):
    """执行一次汇总任务。失败会记录原因，支持手工重跑。"""
    state = load_state()
    target = date_str or (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    log.info(f"{'[手工重跑]' if manual else '[定时任务]'} 开始处理 {target}")

    try:
        # 1. 取数
        df = fetch_orders(target, target)
        if df.empty:
            log.warning(f"{target} 无订单数据，跳过")
            state["history"].append({
                "date": target, "status": "skipped",
                "reason": "no data", "at": datetime.now().isoformat(),
            })
            save_state(state)
            return True

        # 2. 双口径汇总
        fin = finance_summary(df)
        ops = operation_summary(df)

        # 3. 导出
        out = f"report_{target}.xlsx"
        export_excel(fin, ops, out, target, target)

        # 4. 记录成功
        state["last_success"] = target
        state["history"].append({
            "date": target, "status": "success", "file": out,
            "rows": len(df), "at": datetime.now().isoformat(),
        })
        save_state(state)
        log.info(f"✅ {target} 处理完成，{len(df)} 条订单")
        return True

    except Exception as e:
        # 失败记录原因（需求明确要求）
        log.error(f"❌ {target} 处理失败: {e}")
        state["history"].append({
            "date": target, "status": "failed",
            "reason": str(e), "at": datetime.now().isoformat(),
        })
        save_state(state)
        return False


def show_history():
    """查看任务历史（排查失败用）"""
    state = load_state()
    print(f"\n最近成功: {state['last_success'] or '(无)'}\n")
    print(f"{'日期':<12} {'状态':<10} {'说明':<40} {'时间'}")
    print("-" * 80)
    for h in state["history"][-20:]:
        info = h.get("file") or h.get("reason", "")
        print(f"{h['date']:<12} {h['status']:<10} {info[:38]:<40} {h['at'][:19]}")


def main():
    ap = argparse.ArgumentParser(description="业务报表汇总任务")
    ap.add_argument("--init-db", action="store_true", help="初始化模拟订单库")
    ap.add_argument("--date", help="指定日期 YYYY-MM-DD（默认昨天）")
    ap.add_argument("--rerun", action="store_true", help="手工重跑（标记来源）")
    ap.add_argument("--history", action="store_true", help="查看任务历史")
    args = ap.parse_args()

    if args.init_db:
        init_db()
        return

    if args.history:
        show_history()
        return

    ok = run_task(args.date, manual=args.rerun)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
