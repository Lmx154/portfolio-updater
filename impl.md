### Implementation Steps for Python Desktop App for Blog Post Creation

To develop a Python desktop application that facilitates the creation and editing of blog posts in Markdown (MD) format, proceed incrementally. The application will feature a graphical user interface (GUI) allowing users to input metadata and content, including text, headings, images, and videos. It will support storing all blogs in a configurable central directory (e.g., a "blogs" folder), enabling users to browse, select, edit, and save existing posts by loading and modifying their MD files and associated assets. Upon creation or editing, an export/save function will generate or update a structured folder (e.g., `post-id/`) containing `index.md` with YAML frontmatter and custom syntax for embeds, alongside an `assets/` subfolder for attached files. This scaffold can be directly placed into or updated within the website's `blogs` folder for rendering by the TypeScript interpreter.

The application will utilize PyQt6 for the GUI due to its robustness and support for rich text editing; install it via UV (`uv add pyqt6`) if not present, as UV must be used for all package management to ensure efficient and reproducible dependency handling (UV is a modern, faster alternative to pip for Python projects). The MD structure will mirror the provided example, using YAML frontmatter and custom video embeds (e.g., `[video: relative/path.mp4 | caption | controls=true | ...]`).

#### Step 1: Set Up the Project Environment and Basic Structure
- Initialize a new Python project using UV: Run `uv init` in your project directory to create a virtual environment and `pyproject.toml` for dependency management.
- Create a new Python file (e.g., `blog_maker.py`) and import necessary modules: `import sys`, `from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QLabel, QLineEdit, QTextEdit, QPushButton, QFileDialog, QMessageBox, QFormLayout, QDateEdit, QComboBox, QListWidget`, and `from PyQt6.QtCore import QDate, QSettings`.
- Define a main class `BlogMaker(QMainWindow)` with an `__init__` method to initialize the GUI.
- Use `QSettings` to persist app configurations, such as the central blogs directory (e.g., `self.settings = QSettings('BlogMaker', 'App'); self.blogs_dir = self.settings.value('blogs_dir', '')`).
- Set up the central widget with a vertical layout (`QVBoxLayout`) containing sections for blog list (for stored posts), metadata, and content editing.
- Add a menu or button to set the blogs directory if not configured (e.g., "Set Blogs Folder" using QFileDialog.getExistingDirectory).
- Add a status bar for feedback.
- Test: Run the script to display an empty window (`app = QApplication(sys.argv); window = BlogMaker(); window.show(); sys.exit(app.exec())`). Verify directory setting persists across runs.

#### Step 2: Implement Blog List and Metadata Input Section
- Add a QListWidget (`self.blog_list`) to display existing posts from the configured blogs directory: In `__init__` or a refresh method, use `os.listdir(self.blogs_dir)` to list subfolders (post IDs), populate the list.
- Add a "Refresh List" button to reload the list.
- For metadata, in the layout, add a form (`QFormLayout`) for frontmatter fields:
  - `id`: QLineEdit (suggest auto-generating from title for new posts, e.g., slugified lowercase with dashes; read-only or locked when editing existing).
  - `title`: QLineEdit.
  - `date`: QDateEdit (default to current date, format 'MMMM d, yyyy').
  - `excerpt`: QTextEdit (multi-line for short description).
  - `readTime`: QLineEdit (e.g., '10 min read').
  - `tags`: QLineEdit (comma-separated input; parse into list on export/save).
- Store inputs in instance variables (e.g., `self.title_edit = QLineEdit()`).
- Add validation on save/export (e.g., ensure required fields are non-empty).
- Test: Set a blogs directory, create sample folders, refresh list to see them. Input metadata values and print them to console via a temporary button to verify data capture.

#### Step 3: Implement Content Editor Section
- Add a QTextEdit for the main content (`self.content_edit`), enabling rich text but exporting as plain MD. Set it to plain text mode for direct MD editing (`self.content_edit.setAcceptRichText(False)`).
- Include buttons for inserting elements:
  - "Add Heading": Prompt for text and insert `# Heading Text\n` at cursor.
  - "Add Text": Not needed—users type directly; treat paragraphs as 'text'.
  - "Insert Image": Use QFileDialog to select image file; add to temporary assets list (`self.assets = {}` mapping filenames to paths), insert `![alt](assets/filename.ext)` (prompt for alt text).
  - "Insert Video": Select video file; add to assets, prompt for caption and flags (controls, muted, autoplay, loop via checkboxes), insert `[video: assets/filename.mp4 | caption | controls=true | muted=true | autoplay=false | loop=false]` at cursor.
- Maintain a dictionary for attached files (`self.assets = {}`) to track filenames to original paths for copying on save.
- Support drag-and-drop on QTextEdit (override `dragEnterEvent` and `dropEvent` to handle file drops, prompting for type/image/video and inserting accordingly).
- Test: Add content, insert media, and preview the raw text via a button (e.g., `print(self.content_edit.toPlainText())`). Verify insertions maintain MD syntax.

#### Step 4: Implement Export/Save Functionality
- Add a "Save/Export" QPushButton connected to a method `save_post` (use "Save" if editing existing, "Export" for new).
- In `save_post`:
  - Validate inputs (e.g., `if not self.title_edit.text(): QMessageBox.warning(...)`).
  - Generate slug/ID if new (e.g., `id = self.title_edit.text().lower().replace(' ', '-')`); use existing ID when editing.
  - Construct frontmatter as YAML string: Use `import yaml`; `frontmatter = yaml.dump({ 'id': id, 'title': ..., 'tags': self.tags_edit.text().split(', ') })`; wrap in `---\n{yaml_str}\n---\n`. (Install yaml via `uv add pyyaml` if needed.)
  - Get content from QTextEdit as plain text.
  - If new post, prompt for export directory or use configured blogs dir; if editing, use the existing post's folder.
  - Create/update folder structure: `post_folder = os.path.join(blogs_dir, id)`; `os.makedirs(os.path.join(post_folder, 'assets'), exist_ok=True)`.
  - Write/update `index.md`: Open file, write frontmatter + content.
  - Copy/update assets: For each in `self.assets`, `shutil.copy(src, os.path.join(post_folder, 'assets', filename))`; remove deleted assets if tracked.
- Import additional modules: `import os`, `import shutil`, `import yaml`, `import re` (for parsing embeds during load).
- Test: Create a new post and export; then edit an existing one by selecting from list, modify, save, verify updates to MD and assets.

#### Step 5: Implement Edit Feature for Existing Posts
- Add an "Open/Edit" button or double-click handler on `self.blog_list` connected to `load_post`.
- In `load_post`:
  - Get selected post ID from list.
  - Load `index.md` path: `md_path = os.path.join(self.blogs_dir, id, 'index.md')`.
  - Read file content, parse frontmatter with `yaml.safe_load` (split by '---' to isolate YAML).
  - Populate metadata fields: e.g., `self.title_edit.setText(data['title'])`, parse date to QDate, tags to comma-separated string.
  - Set content: `self.content_edit.setPlainText(md_body)`.
  - Scan assets folder: List files in `assets/`, add to `self.assets`.
  - Parse embeds from MD to verify/repopulate: Use regex for images (r'!\[(.*?)\]\(assets/(.*?)\)') and videos (r'\[video: assets/(.*?) \| (.*?) \| (.*?)\]'), update assets dict if paths mismatch.
  - Switch button to "Save" mode, track as editing (e.g., `self.is_editing = True; self.current_id = id`).
- On save, if editing, overwrite existing files; refresh blog list after save.
- Test: Create a post, save to blogs dir; refresh list, select and load, edit content/metadata/assets, save, confirm changes persisted without duplicating folder.

#### Step 6: Enhance Usability and Preview Features
- Add a "Preview" button: Generate temporary MD, use `markdown` library (`uv add markdown`) to convert to HTML, display in QWebEngineView (requires `from PyQt6.QtWebEngineWidgets import QWebEngineView`; install via `uv add pyqt6-webengine`).
- Implement undo/redo in QTextEdit (`self.content_edit.setUndoRedoEnabled(True)`).
- Add clear/reset button to reset form for new posts.
- Handle file conflicts: On save, if folder exists for new post, prompt to overwrite or rename.
- Add delete feature: Button to remove selected post folder after confirmation.
- Test: Create, edit, preview a full post; export/save, drop/update in blogs folder to confirm frontend compatibility.

#### Step 7: Add Advanced Features and Polish
- Auto-save drafts using JSON serialization to a temp file.
- Customize UI: Add stylesheets for professional appearance (e.g., `self.setStyleSheet("background-color: #f0f0f0;")`).
- Error handling: Wrap operations in try-except, show user-friendly messages (e.g., for missing blogs dir or invalid MD).
- Test edge cases: Large files, invalid inputs, special characters in titles/tags, concurrent edits.
- Ensure all storage operations use the central blogs directory for seamless management.

#### Step 8: Package and Deploy
- Make executable: Use PyInstaller (`uv add pyinstaller`; `pyinstaller --onefile blog_maker.py`).
- Document usage: Add help menu or tooltips explaining storage, editing workflow.
- Verify: Run the app, store multiple posts in the blogs dir, edit existing ones, and integrate updates with the TypeScript frontend to ensure seamless rendering.

Proceed sequentially, testing each step to maintain stability. Use UV exclusively for managing all dependencies to leverage its speed and lockfile features for consistent environments. If code execution is required for validation, utilize available tools accordingly.