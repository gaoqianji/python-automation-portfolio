# Python 自动化开发 · 作品集

> 七个可直接运行的项目，覆盖数据采集、Excel 自动化、文件批处理、UI 还原、PDF 提取等高频外包场景。
> 每个项目都经过实测验证，附带真实运行日志和产物，不是"示例代码"。

![作品集预览](作品集预览.png)

> 也可以直接打开 [`index.html`](index.html) 看网页版作品集（单文件，无依赖，双击即开）。

---

## 项目一览

| 项目 | 技术栈 | 解决什么问题 | 实测结果 | 依赖 |
|---|---|---|---|---|
| [GitHub 数据采集器](01-spider/) | urllib / 断点续传 | 网页数据采集、竞品分析 | 60 条数据，含限流自动恢复 | **零依赖** ★GUI ★exe |
| [Excel 批量报表生成器](02-excel/) | pandas / openpyxl | 多表合并、清洗、汇总 | 4 表合并 219 行，输出 6 sheet | pandas ★GUI ★exe |
| [文件自动整理机器人](03-organizer/) | pathlib / shutil | 下载目录自动分类归档 | 12 文件 100% 正确归类 | **零依赖** |
| [UI 截图还原](04-ui-restore/) | CDP / 像素对比 | 照设计稿还原网页，可验证还原度 | 差异率 19.32% → **8.23%** | — |
| [业务报表汇总任务](05-report-task/) | pandas / SQL | 双口径汇总 + 定时任务 + 失败重跑 | 4 sheet 报表，含字段对照表 | pandas |
| [MQTT 设备采集](06-mqtt-collector/) | paho-mqtt | 报文解析、去重、断线补传 | 200 报文，去重率 4.6% | paho-mqtt |
| [PDF 表格提取](07-pdf-to-excel/) | pdfplumber / pandas | 批量提取 PDF 表格为 Excel | 中文完整提取，多表分 sheet | pdfplumber |

> **★GUI** = 带图形界面，非技术用户双击即用
> **★exe** = 已打包成单文件 exe，客户电脑不用装 Python
> **四个项目零依赖或轻依赖**，clone 下来装完库就能跑

---

## 📦 直接下载 exe（不用装 Python）

**[→ 下载页 Release v1.0.0](https://github.com/gaoqianji/python-automation-portfolio/releases/tag/v1.0.0)**

| 文件 | 大小 | 说明 |
|---|---|---|
| [GitHub-Scraper.exe](https://github.com/gaoqianji/python-automation-portfolio/releases/download/v1.0.0/GitHub-Scraper.exe) | 10.9 MB | 采集 GitHub 仓库数据 |
| [Excel-Report-Generator.exe](https://github.com/gaoqianji/python-automation-portfolio/releases/download/v1.0.0/Excel-Report-Generator.exe) | 42.3 MB | 合并多个 Excel 生成汇总报表 |
| [PDF-Table-Extractor-Lite.exe](https://github.com/gaoqianji/python-automation-portfolio/releases/download/v1.0.0/PDF-Table-Extractor-Lite.exe) | 53.9 MB | 提取文字版 PDF 表格 |
| [PDF-Table-Extractor-OCR.exe](https://github.com/gaoqianji/python-automation-portfolio/releases/download/v1.0.0/PDF-Table-Extractor-OCR.exe) | 134.2 MB | 含扫描件 OCR |

> 双击即用，无需安装任何东西。SmartScreen 提示时点「更多信息」→「仍要运行」。
> 使用说明见 [客户交付包说明.md](客户交付包说明.md)

## 目录结构

```
portfolio/
├── index.html            # 网页版作品集（单文件）
├── 作品集预览.png         # 网页版渲染预览
├── 服务卡_竖版.html/.png   # 服务报价卡（接单平台用，非代码）
├── 上传GitHub步骤.md       # 本仓库上传指引
├── demo-output/          # 实测产物（证明真跑过，可直接打开看）
│   ├── 01-spider_repos.csv          # 爬虫导出的 60 条真实数据
│   └── 02-excel_销售汇总报表.xlsx    # 报表生成器输出的 6 sheet 报表
├── 01-spider/
│   ├── github_spider.py
│   └── README.md
├── 02-excel/
│   ├── excel_report.py
│   └── README.md
├── 03-organizer/
│   ├── file_organizer.py
│   └── README.md
└── 04-ui-restore/
    ├── rebuilt_tailwind.html        # Tailwind 官网首屏还原（差异 8.23%）
    ├── rebuilt_dark.html            # 深色页面还原（差异 3.71%）
    ├── showcase.html                # 案例展示页
    ├── 还原案例展示.png              # 展示页渲染图
    ├── 参考图_tailwind.png           # 还原目标
    ├── 还原结果_tailwind.png         # 还原结果
    ├── 方法论.md                     # 完整工作流
    └── README.md
├── 05-report-task/       # 业务报表汇总任务
├── 06-mqtt-collector/    # MQTT 设备数据采集
└── 07-pdf-to-excel/      # PDF 表格提取
```

> `demo-output/` 里的两个文件是真实运行的输出，特意保留；中间产物（`data/`、`test_downloads/`、`.spider_state.json`、`.organizer_*.log`）都可一键重新生成，已写进 `.gitignore`。

---

## 1. GitHub 数据采集器

**核心价值**：不是"能跑就行"的教学爬虫，是**扛得住生产环境**的实现。

**关键设计**：
- 限流自适应 —— 遇到 403/429 指数退避自动等待，实测触发一次限流后自动恢复
- 断点续传 —— 每页落盘，进程被杀不丢进度
- CSV 带 BOM —— 中文 Windows 用 Excel 打开不乱码

**实测输出**：
```
开始采集: keyword='excel automation' pages=2
抓取第 1/2 页: excel automation
  累计 30 条
抓取第 2/2 页: excel automation
[WARNING] 触发限流 (HTTP 403)，等待 60s 后重试 [1/5]
  累计 60 条
已导出 60 条到 repos.csv
```

📁 [`01-spider/github_spider.py`](01-spider/github_spider.py) · 详细说明见 [`01-spider/README.md`](01-spider/README.md)

---

## 2. Excel 批量报表生成器

**核心价值**：把"收几十个表 → 手工合并汇总"这件半天活，压缩到 30 秒。

**关键设计**：
- 列名对齐（不是按位置）—— 各分公司表格列顺序不同也能正确合并
- 汇总行用真公式 —— 写入 `=SUM(...)` 而非算好的数字，客户改数据自动重算
- 中文列宽自适应 —— 按双字符宽计算，不会挤成一坨

**实测输出**：4 个文件合并 219 行 → 6 个 sheet（概览/明细/按月/按地区/按产品/TOP10）

📁 [`02-excel/excel_report.py`](02-excel/excel_report.py) · 详细说明见 [`02-excel/README.md`](02-excel/README.md)

---

## 3. 文件自动整理机器人

**核心价值**：安全第一 —— **默认只预览不移动**，确认后才真动手，绝不误伤。

**关键设计**：
- 8 大类智能分类 + 未知归"其他"
- 重名自动加序号，**绝不覆盖**
- 跳过隐藏文件和 Office 临时文件（`~$`开头）
- 支持按日期归档、持续监听新文件

**实测输出**：12 个乱文件 → 7 个分类目录，100% 正确

📁 [`03-organizer/file_organizer.py`](03-organizer/file_organizer.py) · 详细说明见 [`03-organizer/README.md`](03-organizer/README.md)

---

## 快速开始

```bash
git clone <你的仓库地址>
cd portfolio
```

然后按项目分别运行：

```bash
# 项目 1：爬虫（零第三方依赖，标准库即可跑）
cd 01-spider
python github_spider.py --keyword "excel automation" --pages 2
cd ..

# 项目 2：报表（需要 pandas + openpyxl）
pip install pandas openpyxl
cd 02-excel
python excel_report.py --demo
cd ..

# 项目 3：文件整理（零第三方依赖，默认 dry-run 安全）
cd 03-organizer
python file_organizer.py --dir "D:/Downloads"           # 先预览
python file_organizer.py --dir "D:/Downloads" --apply   # 确认后执行
```

**环境**：Python 3.7+（在 Windows 10 上实测）。只有项目 2 需要额外依赖（`pandas` + `openpyxl`），其余两个只用标准库。

---

## 技术能力

- **语言**：Python 3.7+（本机 3.7.8 实测）
- **数据处理**：pandas、openpyxl、csv、json
- **网络**：urllib、限流重试、指数退避、Token 鉴权
- **文件系统**：pathlib、shutil、批量处理、安全重命名
- **工程实践**：CLI 参数解析、日志记录、状态持久化、异常处理、dry-run 安全模式

---

## 交付说明

- 全部代码可直接运行，无外部服务依赖（除项目 2 的两个 pip 包）
- 每个项目自带 README：解决什么问题、快速开始、实测输出、技术要点、可扩展方向
- `demo-output/` 保留了真实运行产物，可先看效果再决定
- 支持按需定制：改数据源、加字段、换输出格式、加定时任务、打包 exe

**联系**：可在平台内私信沟通需求，先看 demo 再决定。
