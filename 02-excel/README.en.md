# Excel Batch Report Generator

Turns "merge dozens of branch spreadsheets by hand" — half a day of work — into **30 seconds**.

## What problem it solves

Finance and sales teams do this every month: collect dozens of slightly different Excel files, copy-paste, deduplicate, verify, build pivot tables, format. Tedious, error-prone, and a common source of overtime.

One command does it all: **merge → clean → aggregate → output formatted report**.

## Features

| Feature | What it does |
|---|---|
| **Batch merge** | Auto-scans directory for xlsx/xls, skips Excel temp files (`~$`) |
| **Smart cleaning** | Removes empty rows, dedupes, standardizes dates, casts numbers, drops outliers |
| **Auto recalculate** | Recomputes amount = quantity × unit price, fixing broken formulas in source files |
| **Multi-dimensional summary** | Four pivot tables: by month / region / product / top salespeople |
| **Professional formatting** | Multi-sheet, header styling, CJK-aware column widths, frozen header, SUM formulas in totals |

## Requirements

```bash
pip install pandas openpyxl
```

## Quick start

```bash
# Demo mode (generates sample data automatically)
python excel_report.py --demo

# Process real data
python excel_report.py --input "D:/monthly-reports" --output "summary.xlsx"
```

## Verified output

Input: 4 branch files (219 rows total)

```
=== Merging files ===
  Read branch1.xlsx: 61 rows × 8 cols
  Read branch2.xlsx: 43 rows × 8 cols
  Read branch3.xlsx: 60 rows × 8 cols
  Read branch4.xlsx: 55 rows × 8 cols
Merged: 219 rows

=== Cleaning data ===
Cleaned: 219 rows -> 219 rows (0 removed)

=== Generating summaries ===
  By month: 12 rows
  By region: 4 rows
  By product: 4 rows
  Sales TOP10: 10 rows

Report generated: summary.xlsx
  6 sheets included
```

Output contains 6 sheets: `Overview` / `Detail` / `By Month` / `By Region` / `By Product` / `Sales TOP10`

## Technical notes

- **Column-name alignment**: merges correctly even when source files have columns in different order (matches by name, not position)
- **Real formulas in totals**: writes `=SUM(...)` instead of pre-computed values, so client edits recalculate automatically
- **CJK column widths**: uses `ord(ch) > 127` to count Chinese chars as 2 units wide, preventing cramped columns
- **Large data protection**: detail sheet capped at 50,000 rows to keep file openable

## Customization

- **Add charts**: openpyxl supports bar/line charts, can generate trend visuals
- **Add email delivery**: auto-send to specified address after processing
- **Add validation report**: compare against historical data, flag anomalies

---

**Good for**: financial report aggregation, sales statistics, multi-store/multi-branch data merging, monthly/quarterly report automation
