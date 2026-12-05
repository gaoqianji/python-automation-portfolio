@echo off
chcp 65001 >nul
REM ============================================
REM 一键打包所有 GUI 为 exe
REM 需要先: pip install pyinstaller
REM ============================================

echo ========================================
echo   打包 Python GUI 工具为 exe
echo ========================================
echo.

REM 检查 PyInstaller
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [!] 未安装 PyInstaller，正在安装...
    pip install pyinstaller
    if errorlevel 1 (
        echo [X] 安装失败，请手动运行: pip install pyinstaller
        pause
        exit /b 1
    )
)

echo.
echo [1/4] 打包 GitHub 采集器...
cd /d "%~dp001-spider"
pyinstaller --onefile --windowed --name "GitHub采集器" --noconfirm gui.py
if errorlevel 1 (echo [X] 失败) else (echo [OK] 成功)

echo.
echo [2/4] 打包 Excel 报表生成器...
cd /d "%~dp002-excel"
pyinstaller --onefile --windowed --name "Excel报表生成器" --hidden-import pandas --hidden-import openpyxl --noconfirm gui.py
if errorlevel 1 (echo [X] 失败) else (echo [OK] 成功)

echo.
echo [3/4] 打包 PDF 表格提取器（轻量版，不含 OCR）...
cd /d "%~dp007-pdf-to-excel"
pyinstaller --onefile --windowed --name "PDF表格提取器_轻量版" --hidden-import pdfplumber --hidden-import pandas --hidden-import openpyxl --exclude-module rapidocr_onnxruntime --exclude-module onnxruntime --exclude-module pypdfium2 --exclude-module cv2 --noconfirm gui_lite.py
if errorlevel 1 (echo [X] 失败) else (echo [OK] 成功)

echo.
echo [4/4] 打包 PDF 表格提取器（完整版，含 OCR）...
pyinstaller --onefile --windowed --name "PDF表格提取器" --hidden-import pdfplumber --hidden-import pypdfium2 --hidden-import rapidocr_onnxruntime --hidden-import pandas --hidden-import openpyxl --collect-data rapidocr_onnxruntime --noconfirm gui.py
if errorlevel 1 (echo [X] 失败) else (echo [OK] 成功)

echo.
echo ========================================
echo   完成！exe 文件在各项目的 dist 目录
echo ========================================
echo.
echo 预计体积：
echo   GitHub采集器.exe         ~11 MB
echo   Excel报表生成器.exe      ~42 MB
echo   PDF表格提取器_轻量版.exe  ~54 MB
echo   PDF表格提取器.exe        ~134 MB
echo.
pause
