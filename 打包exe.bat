@echo off
chcp 65001 >nul
REM ============================================
REM 一键打包两个 GUI 为 exe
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
echo [1/2] 打包 GitHub 采集器...
cd /d "%~dp001-spider"
pyinstaller --onefile --windowed --name "GitHub采集器" --noconfirm gui.py
if errorlevel 1 (
    echo [X] 爬虫打包失败
) else (
    echo [OK] 爬虫打包成功
)

echo.
echo [2/2] 打包 Excel 报表生成器...
cd /d "%~dp002-excel"
pyinstaller --onefile --windowed --name "Excel报表生成器" --hidden-import pandas --hidden-import openpyxl --noconfirm gui.py
if errorlevel 1 (
    echo [X] Excel 打包失败
) else (
    echo [OK] Excel 打包成功
)

echo.
echo ========================================
echo   完成！exe 文件在各自的 dist 目录下
echo ========================================
echo.
echo 01-spider\dist\GitHub采集器.exe
echo 02-excel\dist\Excel报表生成器.exe
echo.
pause
