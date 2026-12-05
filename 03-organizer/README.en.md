# File Organizer Bot

Your Downloads folder is a mess after three days? This sorts it automatically — **preview by default, moves only when you confirm**.

**Zero dependencies** — Python standard library only. No `pip install` needed.

## What problem it solves

- Downloads pile up with images, documents, installers, archives mixed together — finding files means scrolling
- Manual sorting takes time and risks overwriting same-named files
- Date-based archiving (photos by year/month) requires creating folders one by one

## Features

| Feature | What it does |
|---|---|
| **Safety first** | Dry-run by default — prints what it *would* do. Add `--apply` to actually move |
| **Smart classification** | 8 categories: Images / Documents / Videos / Audio / Archives / Installers / Code / Fonts. Unknown → "Other" |
| **Duplicate protection** | Same-name files auto-renamed `file(1).txt` — **never overwrites** |
| **Date archiving** | `--by-date` sorts into `2026-03` style subfolders |
| **Empty dir cleanup** | Removes folders left empty after sorting |
| **Full logging** | Every operation logged to `.organizer_YYYYMMDD.log` |
| **Watch mode** | `--watch` runs in background, sorts new files as they arrive |

## Quick start

```bash
# 1. Preview first — see what would happen, nothing moves
python file_organizer.py --dir "D:/Downloads"

# 2. Confirm and execute
python file_organizer.py --dir "D:/Downloads" --apply

# 3. Archive by date
python file_organizer.py --dir "D:/Downloads" --apply --by-date

# 4. Watch for new files
python file_organizer.py --dir "D:/Downloads" --watch --apply
```

## Verified output

Input: 12 randomly placed files

```
[Code]
   data.json
   script.py
[Other]
   unknown.xyz
[Archives]
   package.zip
[Images]
   photo1.jpg
   photo2.png
[Installers]
   setup.exe
[Documents]
   report.pdf
   slides.pptx
   budget.xlsx
[Videos]
   video.mp4
[Audio]
   music.mp3
```

12 files all correctly classified, 0 failures.

## Technical notes

- **Reverse lookup table**: builds `extension → category` dict at startup, O(1) per check instead of scanning all categories
- **Skips dangerous files**: dotfiles and `~$` Office temp files are never touched
- **Duplicate handling**: `unique_path()` recursively finds an available name — zero overwrites guaranteed
- **Bottom-up empty dir removal**: `os.walk(topdown=False)` ensures children processed first, so parents can become empty

## Customization

- **Config file**: let users define custom rules (e.g. `.psd` → "Design")
- **Duplicate file detection**: hash-based dedup and cleanup
- **GUI**: tkinter interface for non-technical users

---

**Good for**: personal file organization, asset library management, download folder automation, batch archiving
