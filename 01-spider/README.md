# GitHub 仓库数据采集器

生产级 Python 爬虫示范。不是"能跑就行"的教学代码，而是**能直接交付给客户**的实现。

## 解决什么问题

客户需要定期采集某类项目的公开数据做市场分析。市面上的爬虫脚本大多跑两次就被封、断网就丢数据、换个关键词就报错。这个脚本把生产环境的坑都处理了。

## 核心特性

| 特性        | 说明                                      |
| --------- | --------------------------------------- |
| **限流自适应** | 内置请求节流 + 指数退避，遇到 403/429 自动等待并恢复，不会硬撞封禁 |
| **断点续传**  | 状态存本地 JSON，中断后重跑自动跳过已抓页，不重复请求           |
| **结构化导出** | CSV（带 BOM，Excel 直接打开不乱码）/ JSON 双格式      |
| **完整日志**  | 每步操作可追溯，出问题能定位                          |
| **配置灵活**  | 关键词、页数、输出格式、是否续传全部命令行可控                 |

## 快速开始

### 方式一：图形界面（推荐给非技术用户）

```bash
python gui.py
```

双击即用，不需要记命令：
- 填关键词、选页数、选格式
- 点「开始采集」，实时看日志
- 完成后点「打开结果文件夹」

**零额外依赖** —— tkinter 是 Python 自带的。

### 方式二：命令行

```bash
# 基础用法：采集 3 页
python github_spider.py --keyword "web scraping" --pages 3

# 导出 JSON
python github_spider.py --keyword python --pages 5 --out data.json

# 忽略断点重新抓
python github_spider.py --keyword excel --pages 2 --no-resume
```

**提高限额**（可选）：设置 `GITHUB_TOKEN` 环境变量，限额从 60 次/小时提到 5000 次/小时。

## 实测结果

真实运行输出（`keyword='excel automation'`，2 页，日志时间戳从略）：

```
开始采集: keyword='excel automation' pages=2
抓取第 1/2 页: excel automation
  累计 30 条
抓取第 2/2 页: excel automation
[WARNING] 触发限流 (HTTP 403)，等待 60s 后重试 [1/5]
  累计 60 条
已导出 60 条到 repos.csv
完成，耗时 65.4s
```

注意中间那次 **403 限流 → 自动等待 60s → 恢复成功**，这正是生产环境和玩具脚本的区别。

**实测产物**：[`../demo-output/01-spider_repos.csv`](../demo-output/01-spider_repos.csv)（60 条真实数据，可直接用 Excel 打开验证）。
注意状态文件 `.spider_state.json` 不入库（已加 `.gitignore`），它是本地断点，换个关键词就得清掉。

## 技术要点

- **指数退避**：`wait = 60 * attempt`，失败越多等越久，避免雪崩
- **状态持久化**：每页抓完立即落盘，进程被杀也不丢进度
- **字段映射隔离**：`parse_item()` 单独一层，换数据源只改这一个函数
- **CSV 编码**：用 `utf-8-sig` 带 BOM，中文 Windows 用户 Excel 打开不乱码

## 可扩展方向

- 换成任意目标站点：改 `API` 常量和 `parse_item` 字段映射
- 加代理池：在 `fetch()` 的 headers 里注入
- 加并发：改 `concurrent.futures`，注意保留节流

---

**适合场景**：数据采集外包、竞品分析、市场调研、内容聚合
