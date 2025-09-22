# Portfolio Updater (Blog Maker)

Python desktop app scaffold for creating/editing blog posts in Markdown.

## Prerequisites
- Python 3.10+
- uv (https://github.com/astral-sh/uv)

## Setup
```powershell
# From the project root
uv sync           # install dependencies from pyproject + uv.lock
```

## Run
```powershell
uv run python .\blog_maker.py
# or via the script entry
uv run blog-maker
```

The app stores the blogs directory path using QSettings under the organization "BlogMaker" and application "App". Use the "Set Blogs Folder" button to choose your central blogs directory. The selection persists across runs.

## Package (Step 8)
Use PyInstaller to build a single-file executable.

```powershell
# Ensure dependencies are installed
uv sync

# Build one-file exe (Windows)
uv run pyinstaller --noconfirm --onefile --name BlogMaker .\blog_maker.py

# Output appears under .\dist\BlogMaker.exe
```

Notes:
- PyQt6 WebEngine is required for preview. Ensure `pyqt6-webengine` is installed (it is in pyproject).
- If WebEngine resources are missing in the built exe, try building as one-folder to include resources:
	```powershell
	uv run pyinstaller --noconfirm --onedir --name BlogMaker .\blog_maker.py
	```
- You may need to add WebEngine data via PyInstaller hooks automatically bundled with `pyinstaller` for PyQt6; if preview fails, prefer the `--onedir` build.

## Help
- Use the Help menu in the app for About and Usage.