# 上传到 GitHub 步骤

本机**没有安装 git**（`git --version` 报"无法识别"，常见安装路径 `C:\Program Files\Git`、scoop、chocolatey 均无），所以仓库还没初始化。下面两条路，任选一条。

---

## 方法一：网页上传（不装任何东西，5 分钟搞定）

### 1. 新建仓库

1. 浏览器打开 https://github.com/new
2. **Repository name** 填 `python-automation-portfolio`（或你喜欢的名字）
3. **Description** 建议填：`三个 Python 自动化项目：GitHub 数据采集 / Excel 批量报表 / 文件自动整理`
4. 选 **Public**（作品集要给客户看，别选 Private）
5. **不要**勾 "Add a README file"、"Add .gitignore"、"Choose a license" —— 三个都留空，否则会和本地文件冲突
6. 点 **Create repository**

### 2. 拖拽上传

创建完页面会显示 "Quick setup"，找到 **uploading an existing file** 链接，或者直接访问：

```
https://github.com/<你的用户名>/python-automation-portfolio/upload/main
```

然后把 `E:\ai\dsh\portfolio\` 里的东西拖进去。

**关键：拖拽时注意保持目录结构**

- 拖 **整个文件夹**（`01-spider`、`02-excel`、`03-organizer`、`demo-output`），GitHub 会自动保留内部层级
- 顶层的文件单独拖：`README.md`、`index.html`、`作品集预览.png`、`服务卡_竖版.html`、`服务卡_竖版.png`、`上传GitHub步骤.md`
- ⚠️ **`.gitignore` 是隐藏文件**，Windows 资源管理器默认不显示。先开「查看 → 显示 → 隐藏的项目」，或者干脆先别管它，用第 4 步补上

**二进制文件没问题**：`作品集预览.png`（153KB）、`服务卡_竖版.png`（116KB）、`demo-output/02-excel_销售汇总报表.xlsx`（20KB）网页上传完全支持，不用转格式、不用 Git LFS。单个文件 GitHub 限制 100MB，这些远远不到。

### 3. 填 commit 信息

页面底部 "Commit changes"：
- 标题填 `Initial commit: Python 自动化作品集`
- 描述可以不填
- 点 **Commit changes**

### 4. 补上 .gitignore（如果第 2 步没传成功）

1. 进入仓库，点 **Add file → Create new file**
2. 文件名输入 `.gitignore`（前面那个点别漏）
3. 把本地 `E:\ai\dsh\portfolio\.gitignore` 的内容整个粘进去
4. Commit

---

## 方法二：装 Git 后用命令行（推荐，以后好维护）

### 1. 装 Git

下载 https://git-scm.com/download/win ，选 "64-bit Git for Windows Setup"，一路 Next 默认即可。

装完**必须新开一个 PowerShell 窗口**（旧窗口读不到新 PATH），验证：

```powershell
git --version
```

能打印版本号（如 `git version 2.x.x`）就成功了。

### 2. 首次配置身份（只需一次）

```powershell
git config --global user.name "你的GitHub用户名"
git config --global user.email "你的GitHub邮箱"
```

### 3. 初始化仓库并提交

```powershell
cd E:\ai\dsh\portfolio

git init
git branch -M main

git add .
git status          # 确认 .gitignore 生效：不该看到 data/、test_downloads/、__pycache__

git commit -m "Initial commit: Python 自动化作品集（爬虫 / Excel 报表 / 文件整理）"
```

### 4. 在 GitHub 建空仓库

同方法一第 1 步：https://github.com/new → 名字 → Public → **三个初始化选项都不勾** → Create。

### 5. 关联远程并推送

把下面 `<你的用户名>` 和 `<仓库名>` 换成实际值：

```powershell
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

首次 push 会弹浏览器让你登录 GitHub 授权，点同意即可。

### 6. 验证

刷新仓库页面，应该能看到：

```
01-spider/    02-excel/    03-organizer/    demo-output/
.gitignore    README.md    index.html    作品集预览.png
服务卡_竖版.html    服务卡_竖版.png    上传GitHub步骤.md
```

---

## 上传后建议做的事

1. **改仓库 About**：仓库页右上角 ⚙️ → Description 填一句项目简介，Topics 加 `python`、`automation`、`web-scraping`、`excel`、`pandas`
2. **开启 GitHub Pages 展示 index.html**（可选，但很加分）：
   - Settings → Pages → Source 选 `Deploy from a branch` → Branch 选 `main` / `/ (root)` → Save
   - 等 1-2 分钟，访问 `https://<你的用户名>.github.io/<仓库名>/index.html` 就是在线作品集
   - 然后把顶层 README 里 `index.html` 的链接换成这个在线地址，客户点开就能看
3. **检查 README 里的图片**：`作品集预览.png` 在 README 顶部，推送后刷新仓库首页应该能看到预览图

---

## 常见坑

| 问题 | 原因 | 解决 |
|---|---|---|
| 中文文件名在 GitHub 显示正常，但下载后乱码 | Windows 编码问题，不是仓库问题 | 不用管，浏览器下载正常 |
| `git add .` 后看到 `data/`、`test_downloads/` | `.gitignore` 没生效 | 确认 `.gitignore` 在**仓库根目录**，且文件名就是 `.gitignore`（无扩展名） |
| push 报 `rejected` / `non-fast-forward` | 建仓库时勾了 README | `git pull origin main --allow-unrelated-histories` 再 push |
| push 要求输密码 | GitHub 已不支持密码认证 | 用弹窗的浏览器授权，或申请 Personal Access Token 当密码 |
| `git` 命令还是找不到 | 装完没重开终端 | 关掉 PowerShell 重新打开 |
