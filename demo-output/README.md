# 实测产物

这里保存的是三个项目**真实运行**的输出文件，用来证明代码不是"看着能跑"，而是实际跑通过。

| 文件 | 来自 | 说明 |
|---|---|---|
| `01-spider_repos.csv` | 项目 1 爬虫 | 关键词 `excel automation` 抓 2 页（60 条）真实 GitHub 仓库数据，10 个字段。带 BOM，Excel 双击打开中文不乱码 |
| `02-excel_销售汇总报表.xlsx` | 项目 2 报表生成器 | 4 个分公司表合并 219 行后生成的 6 sheet 报表，含表头样式、列宽自适应、冻结首行、`=SUM()` 汇总公式 |

## 怎么自己复现

```bash
# 项目 1
cd 01-spider
python github_spider.py --keyword "excel automation" --pages 2 --out repos.csv

# 项目 2
cd 02-excel
pip install pandas openpyxl
python excel_report.py --demo
```

> 项目 3（文件整理）的产物是目录结构本身，没有可留档的单文件，效果见 `03-organizer/README.md` 的实测输出。

## 注意

- 爬虫数据是某一时刻的快照，star 数等会随时间变化，属正常现象
- 报表数据是 `--demo` 随机生成的，行数每次不同（实测那次是 219 行）
