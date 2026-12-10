# PDFForge

Windows desktop app for PDF encryption, decryption, merge, split, watermark, page export, images-to-PDF, embedded image extraction, and a local task queue. Built with Python, PySide6, and PyMuPDF.

Windows 桌面工具：PDF 打开密码加密 / 解密 / 合并 / 拆分 / 加水印 / 按页导出图片 / 按图出页 / 抽取嵌入图片，串行任务队列与任务列表。基于 Python、PySide6、PyMuPDF。

## Features / 功能

- Encrypt PDF with an open password（打开密码加密，输出新文件）
- Decrypt PDF（解密，输出新文件）
- Export pages as PNG or JPG at 72 / 144 / 300 / 600 DPI（按页导出图片；超大页会预检并建议更低 DPI）
- Merge PDFs in list order（按列表顺序合并整份 PDF；不支持加密文件）
- Split a PDF by page, every N pages, or page ranges（拆分：每一页 / 每 N 页 / 页码区间；不支持加密文件）
- Add a diagonal text watermark to each page（加水印：默认可编辑文案「内部资料」；密码选填；输出可打开密码）
- Extract embedded images from PDF（抽取嵌入图片资源，非按页渲染；按 xref 去重）
- Convert images to a single PDF（按图出页：多张 PNG/JPG 合成一个 PDF，每图一页；页尺寸随图；EXIF 转正）
- Serial task queue + sidebar task list + running-task bar（串行任务队列；侧栏「任务列表」固定每页 8 条与详情、「共 N 条」；已结束任务落盘至 `%USERPROFILE%\.pdfforge\task_history.json`；底部运行中/取消中摘要，取消前确认）
- Safe single-file overwrite（单文件写出临时文件再替换，失败保留原文件；解密拒未加密 PDF）
- Offline, local processing only（离线本地处理）

## Clone

1. 安装 **Python 3.11+**（建议 3.12）
2. 克隆并进入仓库：

```powershell
git clone https://github.com/ZxsForward/PDFForge.git
cd PDFForge
```

3. 创建虚拟环境并安装依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

4. 启动（推荐直接用 `.venv` 里的解释器，无需先 `Activate`）：

```powershell
.\scripts\run.ps1
# 或
.\.venv\Scripts\python.exe main.py
# 或双击 / 命令行
.\scripts\run.bat
```

5. 跑测试（若仓库含 `tests/` 时）：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Setup / 安装（本机已有仓库时）

Requires Python 3.11+ on Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run / 运行

优先使用虚拟环境中的 Python，避免误用系统全局解释器：

```powershell
.\scripts\run.ps1
```

等价写法：

```powershell
.\.venv\Scripts\python.exe main.py
```

CMD：

```bat
scripts\run.bat
```

## Build / 打包

PyInstaller onedir portable folder（默认便携目录，无控制台窗口）:

```powershell
.\scripts\build_windows.ps1
```

Output: `dist/PDFForge/PDFForge.exe` — copy the whole `dist/PDFForge/` folder to run on another Windows machine. `dist/` and `build/` are gitignored.
