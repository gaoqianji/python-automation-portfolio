# Python Automation Portfolio

> Four runnable projects covering the most common freelance scenarios: data scraping, Excel automation, file processing, and UI restoration.
> Every project has been tested with real runs — actual logs and outputs included, not just "example code".

![Portfolio preview](作品集预览.png)

> Or open [`index.html`](index.html) for the web version (single file, no dependencies, just double-click).

---

## Projects

| Project | Stack | Solves | Verified result | Deps |
|---|---|---|---|---|
| [GitHub Data Scraper](01-spider/) | urllib / resumable crawl | Web data collection, competitor analysis | 60 records, auto-recovered from rate limit | **None** |
| [Excel Batch Report Generator](02-excel/) | pandas / openpyxl | Multi-file merge, cleaning, aggregation | 4 files → 219 rows, 6 sheets output | pandas, openpyxl |
| [File Organizer Bot](03-organizer/) | pathlib / shutil | Auto-sort download folders | 12 files, 100% correctly classified | **None** |
| [UI Screenshot Restoration](04-ui-restore/) | CDP / pixel diff | Rebuild web pages from screenshots, verifiable | Diff rate 19.32% → **8.23%** | — |

> **Two of four projects have zero dependencies** (scraper, file organizer — Python stdlib only). Clone and run `python xxx.py` directly, no `pip install` needed.

## What I can do for you

**Data scraping** — collect data from websites and APIs, export to Excel/CSV/JSON. Handles anti-bot measures, rate limits, and resume-on-failure.

**Excel automation** — merge dozens of spreadsheets in 30 seconds, clean data, generate formatted reports with pivot summaries. What takes you half a day, done in seconds.

**File processing** — batch rename, auto-classify, scheduled tasks. Preview mode by default so nothing gets deleted by accident.

**UI restoration** — give me a screenshot, get back working HTML/CSS with a pixel-diff report proving the accuracy. Not "looks about right" — measured.

## Why these projects

I built these because they're the tasks clients actually ask for. Each one:

- **Runs as-is** — no external services, no API keys to configure
- **Has a README** explaining what problem it solves, how to run it, and real output
- **Handles the edge cases** that break naive implementations (rate limits, duplicate filenames, encoding issues)

## Technical skills

**Language**: Python 3.7+
**Data**: pandas, openpyxl, csv, json
**Network**: urllib, requests, rate limiting, retry with backoff
**Filesystem**: pathlib, shutil, batch operations
**Engineering**: CLI argument parsing, logging, state persistence, exception handling, dry-run safety mode
**Frontend**: HTML/CSS, Chrome DevTools Protocol, pixel-level visual verification

## Directory structure

```
portfolio/
├── index.html            # Web portfolio (single file)
├── 作品集预览.png         # Rendered preview
├── 服务卡_竖版.html/.png   # Service card (for freelance platforms)
├── demo-output/          # Real run outputs (proof it works)
├── 01-spider/            # Web scraper
├── 02-excel/             # Excel report generator
├── 03-organizer/         # File organizer
└── 04-ui-restore/        # UI restoration with pixel verification
```

## Contact

Message me on the platform to discuss your requirements. Happy to show a demo before you commit.

---

*Available for: data scraping, Excel automation, Python scripting, web scraping, data cleaning, UI restoration*
