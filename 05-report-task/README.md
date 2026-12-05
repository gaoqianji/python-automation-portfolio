# 业务报表导出与定时汇总任务

> 针对「财务+运营双口径日报月报、Excel 导出、定时任务、失败重跑」需求的完整技术方案 demo。
> 本 demo 用 SQLite 模拟订单库，生产环境替换连接即可。

## 需求对照

| 项目需求 | 本 demo 实现 |
|---|---|
| 按财务和运营两类口径汇总 | `finance_summary()` 只算已付款；`operation_summary()` 看全量含退款率 |
| 支持按条件导出 Excel | `--date` 指定日期，输出多 sheet 带格式报表 |
| 定时任务每日凌晨汇总 | `run_task()` 可直接挂 cron / 计划任务 |
| 失败记录原因 | 异常捕获后写入 `task_state.json` 的 `reason` 字段 |
| 支持手工重跑 | `--rerun` 参数，状态标记来源 |
| 字段对照表 | 自动生成 `字段对照表` sheet |
| 核对样例 | `--history` 查看历史记录 |

## 快速开始

```bash
pip install pandas openpyxl

# 1. 初始化模拟订单库（3000 条，60 天数据）
python report_task.py --init-db

# 2. 跑昨天的汇总（默认）
python report_task.py

# 3. 指定日期
python report_task.py --date 2026-12-03

# 4. 手工重跑（标记来源）
python report_task.py --date 2026-12-03 --rerun

# 5. 查看任务历史（排查失败）
python report_task.py --history
```

## 实测输出

```
$ python report_task.py --init-db
[INFO] 初始化订单库: 3000 条

$ python report_task.py
[INFO] [定时任务] 开始处理 2026-12-04
[INFO] 报表已生成: report_2026-12-04.xlsx
[INFO] ✅ 2026-12-04 处理完成，40 条订单
```

生成报表包含 4 个 sheet：

| Sheet | 内容 |
|---|---|
| **概览** | 统计区间、财务订单数、销售额、运营总订单、生成时间 |
| **财务日报** | 日期 / 订单数 / 销售数量 / 销售额 / 客单价（带 SUM 合计行） |
| **运营日报** | 日期 / 渠道 / 总订单 / 有效订单 / 退款数 / 退款率% |
| **字段对照表** | 报表字段 → 来源字段 → 口径说明（需求明确要求交付） |

## 两类口径的区别（关键设计）

**财务口径** —— 只算钱，必须准：
```python
paid = df[df["status"] == "paid"]   # 只统计已付款
销售额 = SUM(amount) WHERE status='paid'
```
退款、待付款一律不计入。

**运营口径** —— 看转化和质量：
```python
总订单 = COUNT(*)                    # 全部状态
有效订单 = COUNT(status='paid')
退款率 = 退款数 / 总订单 * 100
```
按渠道拆分，反映各渠道的健康度。

**为什么要分开**：财务要的是"实际收了多少钱"，运营要的是"哪个渠道转化好"。混在一起两边都不满意。

## 任务状态与重跑机制

`task_state.json` 记录每次执行：

```json
{
  "last_success": "2026-12-04",
  "history": [
    {
      "date": "2026-12-04",
      "status": "success",
      "file": "report_2026-12-04.xlsx",
      "rows": 40,
      "at": "2026-12-05T21:09:32"
    }
  ]
}
```

三种状态：
- `success` —— 成功，记录文件名和行数
- `failed` —— 失败，记录 `reason`（异常信息）
- `skipped` —— 无数据，跳过

**重跑安全**：`--rerun` 只是标记来源，不会重复累加数据（因为是按日期覆盖生成文件）。

## 技术要点

- **双口径分离**：同一份原始数据，两套聚合逻辑，互不干扰
- **字段对照表自动生成**：不是手写文档，是代码里定义好映射关系直接输出，改口径时不会漏更新文档
- **失败可追溯**：所有异常写入状态文件，`--history` 一眼看出哪天失败了、为什么
- **报表格式化**：表头样式、冻结首行、CJK 列宽自适应、合计行用真公式

## 生产环境改造

| 本 demo | 生产环境 |
|---|---|
| SQLite `orders.db` | 换成 MySQL/PostgreSQL，改连接串 |
| `random` 生成数据 | 读实际订单表 |
| `python report_task.py` | 挂 cron / Windows 计划任务 / APScheduler |
| 本地文件输出 | 可加 OSS/S3 上传、邮件推送 |

## 定时任务配置示例

**Linux (crontab)** —— 每天凌晨 2 点跑：
```
0 2 * * * cd /path/to/project && /usr/bin/python3 report_task.py >> logs/cron.log 2>&1
```

**Windows 计划任务**：
```
程序: python.exe
参数: report_task.py
起始位置: C:\path\to\project
触发器: 每天 02:00
```

---

**针对项目**：码上达「业务报表导出与定时汇总任务开发」（¥7000 / 10天）
