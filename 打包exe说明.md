# 打包成 exe（Windows）

> 给不懂 Python 的客户：双击就能用，不需要装环境。

## 已打包好的成品

| 文件 | 大小 | 说明 |
|---|---|---|
| `GitHub采集器.exe` | 10.9 MB | 爬虫 GUI，零依赖 |
| `Excel报表生成器.exe` | 42.3 MB | Excel GUI，含 pandas/openpyxl |

两个都是**单文件 exe**，客户拿到直接双击，不需要装 Python。

## 怎么打包（自己复现）

### 1. 安装 PyInstaller

```bash
pip install pyinstaller
```

### 2. 爬虫（零依赖，简单）

```bash
cd 01-spider
pyinstaller --onefile --windowed --name "GitHub采集器" gui.py
```

产物：`dist/GitHub采集器.exe`（约 11 MB）

### 3. Excel（需要 pandas，复杂）

```bash
cd 02-excel
pyinstaller --onefile --windowed --name "Excel报表生成器" ^
  --hidden-import pandas --hidden-import openpyxl gui.py
```

产物：`dist/Excel报表生成器.exe`（约 42 MB）

## 参数说明

| 参数 | 作用 |
|---|---|
| `--onefile` | 打包成单个 exe，而不是一堆文件 |
| `--windowed` | 不弹黑框命令行窗口（GUI 程序必需） |
| `--name` | exe 文件名 |
| `--hidden-import` | 强制包含某些模块（pandas 有时会被漏掉） |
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
