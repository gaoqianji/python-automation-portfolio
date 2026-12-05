# GitHub Data Scraper

A production-grade Python scraper. Not "it runs" tutorial code — this handles what breaks in real use.

**Zero dependencies** — Python standard library only. No `pip install` needed.

## What problem it solves

Clients need to collect public data periodically for market analysis. Most scraper scripts break after two runs: get rate-limited, lose data on network failure, or crash on a different keyword. This one handles all of that.

## Features

| Feature | What it does |
|---|---|
| **Rate-limit adaptive** | Built-in throttling + exponential backoff. On 403/429 it waits and recovers instead of hammering the API |
| **Resumable** | State saved to local JSON. Restart skips already-fetched pages |
| **Structured export** | CSV (with BOM, opens clean in Excel) or JSON |
| **Full logging** | Every step traceable |
| **Configurable** | Keyword, page count, output format, resume — all via CLI |

## Quick start

```bash
# Basic: fetch 3 pages
python github_spider.py --keyword "web scraping" --pages 3

# Export as JSON
python github_spider.py --keyword python --pages 5 --out data.json

# Ignore checkpoint, refetch
python github_spider.py --keyword excel --pages 2 --no-resume
```

**Higher rate limit** (optional): set `GITHUB_TOKEN` environment variable — limit goes from 60/hour to 5000/hour.

## Verified output

```
Starting: keyword='excel automation' pages=2
Fetching page 1/2: excel automation
  30 records collected
Fetching page 2/2: excel automation
[WARNING] Rate limited (HTTP 403), waiting 60s before retry [1/5]
  60 records collected
Exported 60 records to repos.csv
Done in 65.4s
```

Note the **403 → wait → recover** in the middle. That's the difference between production code and a toy script.

## Technical notes

- **Exponential backoff**: `wait = 60 * attempt` for 403/429, `wait = 2 ** attempt` for 5xx/network errors
- **State persistence**: saved after every page, survives process kill
- **Dirty data handling**: skips `~$` Office temp files
- **CSV encoding**: `utf-8-sig` with BOM so Chinese Windows Excel doesn't show garbled text

## Customization

- **Different target site**: change the `API` constant and `parse_item` field mapping
- **Add proxy pool**: inject into `fetch()` headers
- **Add concurrency**: use `concurrent.futures`, keep the throttling

---

**Good for**: data collection outsourcing, competitor analysis, market research, content aggregation
