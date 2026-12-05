# 打包成 exe（Windows）

> 给不懂 Python 的客户：双击就能用，不需要装环境。

## 已打包好的成品

| 文件 | 大小 | 说明 |
|---|---|---|
| `GitHub采集器.exe` | 10.9 MB | 爬虫 GUI，零依赖 |
| `Excel报表生成器.exe` | 42.3 MB | Excel GUI，含 pandas/openpyxl |
| `PDF表格提取器_轻量版.exe` | 53.9 MB | PDF 提取（仅文字版），含 pandas/pdfplumber |
| `PDF表格提取器.exe` | 134.2 MB | PDF 提取（含扫描件 OCR），多了 onnxruntime |

四个都是**单文件 exe**，客户拿到直接双击，不需要装 Python。

## 体积怎么来的（实测数据）

PDF 完整版特别大，拆开看：

| 组件 | 大小 | 说明 |
|---|---|---|
| onnxruntime | **52.2 MB** | OCR 推理引擎，绕不开 |
| OCR 模型（3个） | 15.5 MB | 检测 4.5 + 识别 10.4 + 分类 0.6 |
| pandas + numpy | ~40 MB | 数据处理 |
| Python 运行时 + 其他 | ~26 MB | 基础开销 |

**所以砍掉 OCR 能省 68MB** —— 这就是轻量版的由来。

## 轻量版 vs 完整版怎么选

| | 轻量版（53.9MB） | 完整版（134.2MB） |
|---|---|---|
| 文字版 PDF | ✅ | ✅ |
| 扫描件 PDF | ❌ 提示用完整版 | ✅ OCR |
| 启动速度 | 快 | 首次慢（加载模型） |
| 适合发给客户 | ✅ 邮件/微信能发 | 需要网盘 |

**给客户的建议**：
- 先发轻量版
- 如果客户说"提取不了"，再发完整版（用网盘）

## 怎么打包（自己复现）

### 1. 安装 PyInstaller

```bash
pip install pyinstaller
```

### 2. 爬虫（零依赖，最简单）

```bash
cd 01-spider
pyinstaller --onefile --windowed --name "GitHub采集器" gui.py
```

产物：`dist/GitHub采集器.exe`（约 11 MB）

### 3. Excel（需要 pandas）

```bash
cd 02-excel
pyinstaller --onefile --windowed --name "Excel报表生成器" ^
  --hidden-import pandas --hidden-import openpyxl gui.py
```

产物：`dist/Excel报表生成器.exe`（约 42 MB）

### 4. PDF 轻量版（排除 OCR）

```bash
cd 07-pdf-to-excel
pyinstaller --onefile --windowed --name "PDF表格提取器_轻量版" ^
  --hidden-import pdfplumber --hidden-import pandas --hidden-import openpyxl ^
  --exclude-module rapidocr_onnxruntime ^
  --exclude-module onnxruntime ^
  --exclude-module pypdfium2 ^
  --exclude-module cv2 ^
  gui_lite.py
```

**关键在 `--exclude-module`** —— 不加这些，PyInstaller 会把 OCR 全家桶都打进去。

产物：`dist/PDF表格提取器_轻量版.exe`（约 54 MB）

### 5. PDF 完整版（含 OCR）

```bash
cd 07-pdf-to-excel
pyinstaller --onefile --windowed --name "PDF表格提取器" ^
  --hidden-import pdfplumber --hidden-import pypdfium2 ^
  --hidden-import rapidocr_onnxruntime --hidden-import pandas --hidden-import openpyxl ^
  --collect-data rapidocr_onnxruntime ^
  gui.py
```

**`--collect-data`** 是关键 —— 不加的话 OCR 模型文件不会被打进去，运行时才报错。

产物：`dist/PDF表格提取器.exe`（约 134 MB）

## 验证打包是否成功

不要只看"打包成功"就完事。用 PyInstaller 的归档读取器检查内部文件：

```python
from PyInstaller.archive.readers import CArchiveReader

arch = CArchiveReader(r"dist\PDF表格提取器.exe")
items = list(arch.toc.keys())
print(f"{len(items)} 个文件")

# 检查关键模块是否真打进去了
for m in ['tkinter', 'pandas', 'rapidocr', 'onnxruntime']:
    found = any(m in str(i).lower() for i in items)
    print(f"  {m}: {'✅' if found else '❌'}")
```

**实测结果**：

| exe | 文件数 | tkinter | pandas | OCR |
|---|---|---|---|---|
| GitHub采集器 | 951 | ✅ | — | — |
| Excel报表 | 1667 | ✅ | ✅ | — |
| PDF轻量版 | 1839 | ✅ | ✅ | — |
| PDF完整版 | 1871 | ✅ | ✅ | ✅ |

每个 exe 都包含它需要的模块，轻量版刻意没打 OCR。

## 参数说明

| 参数 | 作用 |
|---|---|
| `--onefile` | 打包成单个 exe，而不是一堆文件 |
| `--windowed` | 不弹黑框命令行窗口（GUI 程序必需） |
| `--name` | exe 文件名 |
| `--hidden-import` | 强制包含某些模块（PyInstaller 静态分析会漏） |
| `--exclude-module` | 强制排除某些模块（瘦身用） |
| `--collect-data` | 收集包里的数据文件（模型、配置等） |
| `--noconfirm` | 覆盖旧产物不询问 |

## 常见问题

### exe 太大

`--onefile` 会把 Python 运行时和所有依赖塞进去，40 MB 属正常。

想减小：
- 用 `--exclude-module` 排除用不到的库
- 或用 `--onedir` 生成文件夹（体积小但文件多，客户要整个文件夹拷走）

### 杀毒软件报警

PyInstaller 打包的 exe 常被误报（因为自解压行为类似病毒）。

**解决办法**：
- 用代码签名证书签名（要钱）
- 或者给客户说明，让他加白名单
- 或者改用 `--onedir` 模式，误报率低一些

### 启动慢

`--onefile` 每次启动要解压到临时目录，3-5 秒属正常。

`--onedir` 模式启动快，但文件多。

### 缺少模块报错

某些库（pandas、numpy）PyInstaller 检测不到，需要手动 `--hidden-import`。

排查方法：看 `build/*/warn-*.txt` 里的 missing module 列表。

## 给客户的说明模板

```
你好，附件里是打包好的工具，不需要安装 Python：

1. 双击 "Excel报表生成器.exe"
2. 选择装了 Excel 的文件夹
3. 点"开始生成报表"
4. 完成后会自动弹出报表

如果 Windows 提示"已保护你的电脑"：
点"更多信息" → "仍要运行"
（这是因为没有购买代码签名证书，不是病毒）

有疑问随时问我。
```

---

*2026-12-05*
