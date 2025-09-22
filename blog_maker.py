import sys
import os
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QFileDialog,
    QLabel,
    QStatusBar,
    QListWidget,
    QFormLayout,
    QLineEdit,
    QTextEdit,
    QDateEdit,
    QInputDialog,
    QDialog,
    QDialogButtonBox,
    QCheckBox,
    QMenuBar,
    QMenu,
    QMessageBox,
)
from PyQt6.QtCore import QSettings, QDate, QUrl, QTimer
import shutil
import yaml
import re
import json
from pathlib import Path
import markdown as md
from PyQt6.QtWebEngineWidgets import QWebEngineView


# Ensure 'tags' are emitted in YAML flow style: ["tag1", "tag2"]
class FlowList(list):
    pass


def _represent_flow_sequence(dumper, data):
    return dumper.represent_sequence('tag:yaml.org,2002:seq', data, flow_style=True)


yaml.add_representer(FlowList, _represent_flow_sequence)
yaml.add_representer(FlowList, _represent_flow_sequence, Dumper=yaml.SafeDumper)


class BlogMaker(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Blog Maker")

        self.settings = QSettings("BlogMaker", "App")
        self.blogs_dir = str(self.settings.value("blogs_dir", ""))
        self.is_editing = False
        self.assets = {}
        self.current_id = None
        # Autosave config
        self._autosave_path = os.path.join(str(Path.home()), ".blog_maker_draft.json")
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(1000)
        self._autosave_timer.timeout.connect(self._autosave_now)

        central = QWidget(self)
        layout = QVBoxLayout(central)

        self.blogs_label = QLabel(self)
        self._update_blogs_label()
        layout.addWidget(self.blogs_label)

        self.set_dir_btn = QPushButton("Set Blogs Folder", self)
        self.set_dir_btn.clicked.connect(self.choose_blogs_folder)
        self.set_dir_btn.setToolTip("Choose the central folder where posts are stored")
        layout.addWidget(self.set_dir_btn)

        # Blog list section
        list_controls = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh List", self)
        self.refresh_btn.clicked.connect(self.refresh_blog_list)
        self.refresh_btn.setToolTip("Reload post folders from the blogs directory")
        self.open_btn = QPushButton("Open/Edit", self)
        self.open_btn.clicked.connect(self.open_selected_post)
        self.open_btn.setToolTip("Open the selected post for editing")
        list_controls.addWidget(QLabel("Existing Posts:", self))
        list_controls.addWidget(self.refresh_btn)
        list_controls.addWidget(self.open_btn)
        layout.addLayout(list_controls)

        self.blog_list = QListWidget(self)
        self.blog_list.itemDoubleClicked.connect(self.on_post_double_clicked)
        layout.addWidget(self.blog_list)

        # Metadata form section
        form = QFormLayout()
        self.id_edit = QLineEdit(self)
        self.id_edit.setReadOnly(True)
        self.id_edit.setToolTip("Auto-generated from Title for new posts")
        self.title_edit = QLineEdit(self)
        self.title_edit.setToolTip("Enter the post title")
        self.date_edit = QDateEdit(self)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setToolTip("Publication date (used in frontmatter)")
        self.excerpt_edit = QTextEdit(self)
        self.excerpt_edit.setToolTip("Short description used as excerpt")
        self.read_time_edit = QLineEdit(self)
        self.read_time_edit.setToolTip("e.g., '10 min read'")
        self.tags_edit = QLineEdit(self)
        self.tags_edit.setToolTip("Comma-separated tags: tag1, tag2")
        self.tags_edit.setPlaceholderText("tag1, tag2")

        form.addRow("ID:", self.id_edit)
        form.addRow("Title:", self.title_edit)
        form.addRow("Date:", self.date_edit)
        form.addRow("Excerpt:", self.excerpt_edit)
        form.addRow("Read Time:", self.read_time_edit)
        form.addRow("Tags:", self.tags_edit)
        layout.addLayout(form)

        # Temporary test button to print metadata
        self.test_print_btn = QPushButton("Print Metadata to Console", self)
        self.test_print_btn.clicked.connect(self._print_metadata)
        layout.addWidget(self.test_print_btn)

        # Content editor controls
        editor_toolbar = QHBoxLayout()
        self.add_heading_btn = QPushButton("Add Heading", self)
        self.add_heading_btn.clicked.connect(self.insert_heading)
        self.add_heading_btn.setToolTip("Insert a Markdown H1 heading at the cursor")
        self.insert_image_btn = QPushButton("Insert Image", self)
        self.insert_image_btn.clicked.connect(self.insert_image)
        self.insert_image_btn.setToolTip("Select an image and insert a Markdown image with asset tracking")
        self.insert_video_btn = QPushButton("Insert Video", self)
        self.insert_video_btn.clicked.connect(self.insert_video)
        self.insert_video_btn.setToolTip("Select a video and insert a custom [video: ...] embed")
        self.preview_raw_btn = QPushButton("Preview Raw", self)
        self.preview_raw_btn.clicked.connect(self.preview_raw)
        self.preview_raw_btn.setToolTip("Render a live HTML preview of the current Markdown")
        editor_toolbar.addWidget(self.add_heading_btn)
        editor_toolbar.addWidget(self.insert_image_btn)
        editor_toolbar.addWidget(self.insert_video_btn)
        editor_toolbar.addWidget(self.preview_raw_btn)
        layout.addLayout(editor_toolbar)

        # Content editor
        self.content_edit = ContentEdit(self)
        self.content_edit.setAcceptRichText(False)
        self.content_edit.setUndoRedoEnabled(True)
        layout.addWidget(self.content_edit)

        # Save/Export button
        self.save_btn = QPushButton("Export", self)
        self.save_btn.clicked.connect(self.save_post)
        self.save_btn.setToolTip("Create or update the post folder with index.md and assets")
        layout.addWidget(self.save_btn)

        # New/Reset and Delete controls
        actions_bar = QHBoxLayout()
        self.new_btn = QPushButton("New", self)
        self.new_btn.clicked.connect(self.reset_form)
        self.new_btn.setToolTip("Clear the form to start a new post")
        self.delete_btn = QPushButton("Delete Post", self)
        self.delete_btn.clicked.connect(self.delete_post)
        self.delete_btn.setToolTip("Delete the selected post folder (irreversible)")
        actions_bar.addWidget(self.new_btn)
        actions_bar.addWidget(self.delete_btn)
        layout.addLayout(actions_bar)

        # Preview widget (hidden until used)
        self.preview = QWebEngineView(self)
        self.preview.setVisible(False)
        layout.addWidget(self.preview)

        self.setCentralWidget(central)

        status = QStatusBar(self)
        self.setStatusBar(status)
        status.showMessage("Ready")

        # Help menu (About & Usage)
        mb: QMenuBar = self.menuBar()
        if mb is None:
            mb = QMenuBar(self)
            self.setMenuBar(mb)
        help_menu: QMenu = mb.addMenu("Help")
        act_about = help_menu.addAction("About")
        act_usage = help_menu.addAction("Usage")
        act_about.triggered.connect(self._show_about)
        act_usage.triggered.connect(self._show_usage)

        # Auto-generate ID when title changes (only if not editing)
        self.title_edit.textChanged.connect(self._maybe_update_id_from_title)
        
        # Step 7: Wire autosave triggers on edits
        try:
            self.title_edit.textChanged.connect(lambda *_: self._schedule_autosave())
            self.excerpt_edit.textChanged.connect(lambda *_: self._schedule_autosave())
            self.read_time_edit.textChanged.connect(lambda *_: self._schedule_autosave())
            self.tags_edit.textChanged.connect(lambda *_: self._schedule_autosave())
            self.date_edit.dateChanged.connect(lambda *_: self._schedule_autosave())
            self.content_edit.textChanged.connect(lambda *_: self._schedule_autosave())
        except Exception:
            pass

        # Step 7: Apply global stylesheet for polish
        self.setStyleSheet(
            """
            QWidget { font-size: 13px; }
            QPushButton { padding: 6px 10px; }
            QLineEdit, QTextEdit, QDateEdit { padding: 6px; }
            QListWidget { min-height: 120px; }
            """
        )

        # Initial population of blog list
        self.refresh_blog_list()
        # Restore autosaved draft if present at startup
        self._maybe_restore_autosave()

    # ----- Step 5: Load existing posts -----
    def on_post_double_clicked(self, item) -> None:
        if item:
            self.load_post(item.text())

    def open_selected_post(self) -> None:
        item = self.blog_list.currentItem()
        if item:
            self.load_post(item.text())
        else:
            self._warn("Select a post to open.")

    def load_post(self, post_id: str) -> None:
        if not self.blogs_dir:
            self._warn("Please set a Blogs Folder first.")
            return
        post_dir = os.path.join(self.blogs_dir, post_id)
        md_path = os.path.join(post_dir, "index.md")
        if not os.path.isfile(md_path):
            self._warn(f"index.md not found for '{post_id}'.")
            return
        try:
            with open(md_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            self._warn(f"Failed to read index.md: {e}")
            return


        fm_data, body = self._parse_frontmatter(content)

        # Populate metadata
        self.id_edit.setText(post_id)
        title = fm_data.get("title", "")
        self.title_edit.setText(title)

        date_str = fm_data.get("date", "")
        qd = QDate.fromString(str(date_str), "MMMM d, yyyy")
        if not qd.isValid():
            qd = QDate.currentDate()
        self.date_edit.setDate(qd)
        self.excerpt_edit.setPlainText(fm_data.get("excerpt", ""))
        self.read_time_edit.setText(fm_data.get("readTime", ""))
        tags = fm_data.get("tags", [])
        if isinstance(tags, list):
            self.tags_edit.setText(", ".join(str(t) for t in tags))
        else:
            self.tags_edit.setText(str(tags))

        # Content
        self.content_edit.setPlainText(body)

        # Assets: rebuild from folder and embeds
        self.assets.clear()
        assets_dir = os.path.join(post_dir, "assets")
        if os.path.isdir(assets_dir):
            for name in os.listdir(assets_dir):
                full = os.path.join(assets_dir, name)
                if os.path.isfile(full):
                    self.assets[name] = full

        # Also parse embeds to ensure mapping covers references
        for img_match in re.finditer(r"!\[[^\]]*\]\((?:assets/|assets\\\\)([^)]+)\)", body):
            name = os.path.basename(img_match.group(1))
            if name not in self.assets and os.path.isdir(assets_dir):
                candidate = os.path.join(assets_dir, name)
                if os.path.isfile(candidate):
                    self.assets[name] = candidate
        for vid_match in re.finditer(r"\[video:\s*(assets/[^|\s]+)[^\]]*\]", body):
            name = os.path.basename(vid_match.group(1))
            if name not in self.assets and os.path.isdir(assets_dir):
                candidate = os.path.join(assets_dir, name)
                if os.path.isfile(candidate):
                    self.assets[name] = candidate

        # Set editing state
        self.is_editing = True
        self.save_btn.setText("Save")
        if self.statusBar():
            self.statusBar().showMessage(f"Loaded post '{post_id}'", 4000)

    # ----- Autosave -----
    def _schedule_autosave(self) -> None:
        self._autosave_timer.start()

    def _autosave_now(self) -> None:
        try:
            data = {
                "meta": self._collect_metadata(),
                "content": self.content_edit.toPlainText(),
                "assets": self.assets,
                "is_editing": self.is_editing,
                "current_id": self.current_id,
                "blogs_dir": self.blogs_dir,
            }
            with open(self._autosave_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _maybe_restore_autosave(self) -> None:
        try:
            if not os.path.isfile(self._autosave_path):
                return
            from PyQt6.QtWidgets import QMessageBox
            m = QMessageBox(self)
            m.setWindowTitle("Restore Draft?")
            m.setText("A draft was found. Restore it?")
            yes = m.addButton("Restore", QMessageBox.ButtonRole.AcceptRole)
            no = m.addButton("Discard", QMessageBox.ButtonRole.RejectRole)
            m.exec()
            if m.clickedButton() != yes:
                os.remove(self._autosave_path)
                return
            with open(self._autosave_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            meta = data.get("meta", {})
            self.id_edit.setText(meta.get("id", ""))
            self.title_edit.setText(meta.get("title", ""))
            qd = QDate.fromString(meta.get("date", ""), "MMMM d, yyyy")
            self.date_edit.setDate(qd if qd.isValid() else QDate.currentDate())
            self.excerpt_edit.setPlainText(meta.get("excerpt", ""))
            self.read_time_edit.setText(meta.get("readTime", ""))
            self.tags_edit.setText(", ".join(meta.get("tags", [])))
            self.content_edit.setPlainText(data.get("content", ""))
            self.assets = data.get("assets", {})
            self.is_editing = bool(data.get("is_editing", False))
            self.current_id = data.get("current_id")
            if data.get("blogs_dir"):
                self.blogs_dir = data["blogs_dir"]
                self.settings.setValue("blogs_dir", self.blogs_dir)
                self._update_blogs_label()
            if self.is_editing:
                self.save_btn.setText("Save")
            if self.statusBar():
                self.statusBar().showMessage("Draft restored", 4000)
        except Exception:
            pass

    @staticmethod
    def _parse_frontmatter(text: str) -> tuple[dict, str]:
        if text.startswith("---\n"):
            end = text.find("\n---\n", 4)
            if end != -1:
                yaml_part = text[4:end]
                body = text[end + 5 :]
                try:
                    data = yaml.safe_load(yaml_part) or {}
                except Exception:
                    data = {}
                if not isinstance(data, dict):
                    data = {}
                return data, body
        return {}, text

    def _collect_metadata(self) -> dict:
        return {
            "id": self.id_edit.text().strip(),
            "title": self.title_edit.text().strip(),
            "date": self.date_edit.date().toString("MMMM d, yyyy"),
            "excerpt": self.excerpt_edit.toPlainText().strip(),
            "readTime": self.read_time_edit.text().strip(),
            "tags": FlowList([t.strip() for t in self.tags_edit.text().split(",") if t.strip()]),
        }

    def _update_blogs_label(self) -> None:
        if self.blogs_dir and os.path.isdir(self.blogs_dir):
            self.blogs_label.setText(f"Blogs folder: {self.blogs_dir}")
        else:
            self.blogs_label.setText("Blogs folder not set")

    def choose_blogs_folder(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Select Blogs Folder", self.blogs_dir or os.path.expanduser("~"))
        if directory:
            self.blogs_dir = directory
            self.settings.setValue("blogs_dir", self.blogs_dir)
            self._update_blogs_label()
            if self.statusBar():
                self.statusBar().showMessage(f"Blogs folder set: {self.blogs_dir}", 5000)
            self.refresh_blog_list()

    def refresh_blog_list(self) -> None:
        self.blog_list.clear()
        if not (self.blogs_dir and os.path.isdir(self.blogs_dir)):
            return
        try:
            entries = [
                name
                for name in os.listdir(self.blogs_dir)
                if os.path.isdir(os.path.join(self.blogs_dir, name))
            ]
            for name in sorted(entries, key=str.lower):
                self.blog_list.addItem(name)
        except Exception as e:
            if self.statusBar():
                self.statusBar().showMessage(f"Failed to list blogs: {e}", 8000)

    def _print_metadata(self) -> None:
        data = self._collect_metadata()
        print("Captured metadata:")
        print(data)

    def _maybe_update_id_from_title(self, title: str) -> None:
        if self.is_editing:
            return
        slug = self._slugify(title)
        self.id_edit.setText(slug)

    @staticmethod
    def _slugify(text: str) -> str:
        # Simple slugify: lowercase, replace non-alnum with dashes, collapse repeats
        import re
        text = text.strip().lower()
        text = re.sub(r"[^a-z0-9]+", "-", text)
        text = re.sub(r"-+", "-", text).strip("-")
        return text

    def save_post(self) -> None:
        try:
            # Validate
            meta = self._collect_metadata()
            if not meta["title"]:
                self._warn("Title is required.")
                return

            if not self.blogs_dir or not os.path.isdir(self.blogs_dir):
                self._warn("Please set a valid Blogs Folder first.")
                return

            # Determine target id and handle conflicts for new posts
            target_id = meta["id"]
            post_dir = os.path.join(self.blogs_dir, target_id)
            if not self.is_editing and os.path.exists(post_dir):
                choice = self._prompt_overwrite_or_rename(target_id)
                if choice == "cancel":
                    return
                elif choice == "rename":
                    new_id = self._prompt_new_id(target_id)
                    if not new_id:
                        return
                    target_id = new_id
                    self.id_edit.setText(target_id)
                    post_dir = os.path.join(self.blogs_dir, target_id)
            assets_dir = os.path.join(post_dir, "assets")
            os.makedirs(assets_dir, exist_ok=True)

            # YAML frontmatter
            fm = {
                "id": meta["id"],
                "title": meta["title"],
                "date": meta["date"],
                "excerpt": meta["excerpt"],
                "readTime": meta["readTime"],
                "tags": meta["tags"],
            }
            yaml_str = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True)

            body = self.content_edit.toPlainText()
            md_text = f"---\n{yaml_str}---\n\n{body}"

            md_path = os.path.join(post_dir, "index.md")
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(md_text)

            # Copy assets
            for name, src in self.assets.items():
                try:
                    dst = os.path.join(assets_dir, name)
                    if os.path.abspath(src) != os.path.abspath(dst):
                        shutil.copy2(src, dst)
                except Exception as e:
                    if self.statusBar():
                        self.statusBar().showMessage(f"Failed to copy asset {name}: {e}", 8000)

            # Optional cleanup of unreferenced assets
            self._maybe_cleanup_unreferenced_assets(os.path.join(post_dir, "assets"), body)

            # Update state
            self.is_editing = True
            self.current_id = target_id
            self.save_btn.setText("Save")
            if self.statusBar():
                self.statusBar().showMessage(f"Post saved to {post_dir}", 5000)
            self.refresh_blog_list()
            # Clear autosave draft on successful save
            try:
                if os.path.isfile(self._autosave_path):
                    os.remove(self._autosave_path)
            except Exception:
                pass
        except Exception as e:
            self._warn(f"Failed to save: {e}")
        # Generate id from title if empty
        if not meta["id"]:
            meta["id"] = self._slugify(meta["title"]) or "post"
            self.id_edit.setText(meta["id"])
        if not self.blogs_dir or not os.path.isdir(self.blogs_dir):
            self._warn("Please set a valid Blogs Folder first.")
            return

        # Determine target id and handle conflicts for new posts
        target_id = meta["id"]
        post_dir = os.path.join(self.blogs_dir, target_id)
        if not self.is_editing and os.path.exists(post_dir):
            choice = self._prompt_overwrite_or_rename(target_id)
            if choice == "cancel":
                return
            elif choice == "rename":
                new_id = self._prompt_new_id(target_id)
                if not new_id:
                    return
                target_id = new_id
                self.id_edit.setText(target_id)
                post_dir = os.path.join(self.blogs_dir, target_id)
        assets_dir = os.path.join(post_dir, "assets")
        os.makedirs(assets_dir, exist_ok=True)

        # YAML frontmatter
        fm = {
            "id": meta["id"],
            "title": meta["title"],
            "date": meta["date"],
            "excerpt": meta["excerpt"],
            "readTime": meta["readTime"],
            "tags": meta["tags"],
        }
        yaml_str = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True)

        body = self.content_edit.toPlainText()
        md_text = f"---\n{yaml_str}---\n\n{body}"

        md_path = os.path.join(post_dir, "index.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_text)

        # Copy assets
        for name, src in self.assets.items():
            try:
                dst = os.path.join(assets_dir, name)
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.copy2(src, dst)
            except Exception as e:
                if self.statusBar():
                    self.statusBar().showMessage(f"Failed to copy asset {name}: {e}", 8000)

        # Optional cleanup of unreferenced assets
        self._maybe_cleanup_unreferenced_assets(os.path.join(post_dir, "assets"), body)

        # Update state
        self.is_editing = True
        self.current_id = target_id
        self.save_btn.setText("Save")
        if self.statusBar():
            self.statusBar().showMessage(f"Post saved to {post_dir}", 5000)
        self.refresh_blog_list()

    def _warn(self, msg: str) -> None:
        QMessageBox.warning(self, "Validation", msg)

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "About Blog Maker",
            "Blog Maker\n\nA PyQt-based tool to create and edit Markdown blog posts with assets and preview."
        )

    def _show_usage(self) -> None:
        QMessageBox.information(
            self,
            "Usage",
            (
                "1) Set Blogs Folder to your site's blogs directory.\n"
                "2) Fill metadata (Title auto-generates ID).\n"
                "3) Write Markdown content; insert images/videos via toolbar or drag-and-drop.\n"
                "4) Preview to check rendering.\n"
                "5) Export/Save to write index.md and copy assets under the post folder.\n"
                "6) Open/Edit existing posts from the list."
            ),
        )

    def _prompt_overwrite_or_rename(self, existing_id: str) -> str:
        from PyQt6.QtWidgets import QMessageBox
        m = QMessageBox(self)
        m.setIcon(QMessageBox.Icon.Warning)
        m.setWindowTitle("Folder Exists")
        m.setText(f"A post folder '{existing_id}' already exists. What would you like to do?")
        overwrite = m.addButton("Overwrite", QMessageBox.ButtonRole.AcceptRole)
        rename = m.addButton("Rename", QMessageBox.ButtonRole.ActionRole)
        cancel = m.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        m.exec()
        if m.clickedButton() == overwrite:
            return "overwrite"
        if m.clickedButton() == rename:
            return "rename"
        return "cancel"

    def _prompt_new_id(self, current: str) -> str | None:
        new_id, ok = QInputDialog.getText(self, "Rename Post ID", "New ID:", text=current)
        if not ok:
            return None
        new_id = self._slugify(new_id)
        if not new_id:
            self._warn("Invalid ID.")
            return None
        new_dir = os.path.join(self.blogs_dir, new_id)
        if os.path.exists(new_dir):
            self._warn("That ID already exists. Choose another.")
            return None
        return new_id

    def _maybe_cleanup_unreferenced_assets(self, assets_dir: str, body: str) -> None:
        from PyQt6.QtWidgets import QMessageBox
        if not os.path.isdir(assets_dir):
            return
        referenced: set[str] = set()
        for m in re.finditer(r"!\[[^\]]*\]\((?:assets/|assets\\\\)([^)]+)\)", body):
            referenced.add(os.path.basename(m.group(1)))
        for m in re.finditer(r"\[video:\s*(assets/[^|\s]+)[^\]]*\]", body):
            referenced.add(os.path.basename(m.group(1)))
        present = {n for n in os.listdir(assets_dir) if os.path.isfile(os.path.join(assets_dir, n))}
        unref = sorted(present - referenced)
        if not unref:
            return
        m = QMessageBox(self)
        m.setIcon(QMessageBox.Icon.Question)
        m.setWindowTitle("Cleanup Assets")
        m.setText("Remove unreferenced asset files?\n" + "\n".join(unref))
        yes = m.addButton("Delete", QMessageBox.ButtonRole.AcceptRole)
        keep = m.addButton("Keep", QMessageBox.ButtonRole.RejectRole)
        m.exec()
        if m.clickedButton() == yes:
            for name in unref:
                try:
                    os.remove(os.path.join(assets_dir, name))
                except Exception:
                    pass

    # ----- Step 3: Content editor actions -----
    def insert_heading(self) -> None:
        text, ok = QInputDialog.getText(self, "Add Heading", "Heading text:")
        if ok and text:
            cursor = self.content_edit.textCursor()
            insert = f"# {text.strip()}\n"
            cursor.insertText(insert)

    def insert_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image",
            self.blogs_dir or os.path.expanduser("~"),
            "Images (*.png *.jpg *.jpeg *.gif *.bmp *.webp *.svg);;All Files (*)",
        )
        if not path:
            return
        alt, ok = QInputDialog.getText(self, "Image Alt Text", "Alt text:")
        if not ok:
            return
        filename = os.path.basename(path)
        asset_name = self._unique_asset_name(filename, src=path)
        self.assets[asset_name] = path
        cursor = self.content_edit.textCursor()
        cursor.insertText(f"![{alt}]({os.path.join('assets', asset_name).replace('\\', '/')})\n")
        self._schedule_autosave()

    def insert_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video",
            self.blogs_dir or os.path.expanduser("~"),
            "Videos (*.mp4 *.webm *.mov *.mkv *.avi);;All Files (*)",
        )
        if not path:
            return
        dlg = VideoOptionsDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        caption = dlg.caption_edit.text().strip()
        flags = {
            "controls": dlg.controls_chk.isChecked(),
            "muted": dlg.muted_chk.isChecked(),
            "autoplay": dlg.autoplay_chk.isChecked(),
            "loop": dlg.loop_chk.isChecked(),
        }
        filename = os.path.basename(path)
        asset_name = self._unique_asset_name(filename, src=path)
        self.assets[asset_name] = path
        parts = [
            f"video: {os.path.join('assets', asset_name).replace('\\', '/')} ",
            f"| {caption} ",
            "| " + " | ".join(f"{k}={'true' if v else 'false'}" for k, v in flags.items()),
        ]
        embed = "[" + "".join(parts) + "]\n"
        self.content_edit.textCursor().insertText(embed)
        self._schedule_autosave()

    def preview_raw(self) -> None:
        raw = self.content_edit.toPlainText()
        print("Raw content:\n" + raw)
        html = self._render_preview_html(raw)
        # Base URL lets relative paths like assets/ work in preview
        base_dir = self._current_post_dir() or self.blogs_dir or os.getcwd()
        if not base_dir:
            base_dir = os.getcwd()
        self.preview.setHtml(html, baseUrl=QUrl.fromLocalFile(os.path.join(base_dir, "")))
        self.preview.setVisible(True)
        if self.statusBar():
            self.statusBar().showMessage("Preview updated", 3000)

    def handle_file_drop(self, paths: list[str]) -> None:
        for path in paths:
            ext = os.path.splitext(path)[1].lower()
            if ext in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg"}:
                alt = os.path.splitext(os.path.basename(path))[0]
                filename = os.path.basename(path)
                asset_name = self._unique_asset_name(filename, src=path)
                self.assets[asset_name] = path
                self.content_edit.textCursor().insertText(
                    f"![{alt}]({os.path.join('assets', asset_name).replace('\\', '/')})\n"
                )
                self._schedule_autosave()
            elif ext in {".mp4", ".webm", ".mov", ".mkv", ".avi"}:
                dlg = VideoOptionsDialog(self)
                if dlg.exec() != QDialog.DialogCode.Accepted:
                    continue
                caption = dlg.caption_edit.text().strip()
                flags = {
                    "controls": dlg.controls_chk.isChecked(),
                    "muted": dlg.muted_chk.isChecked(),
                    "autoplay": dlg.autoplay_chk.isChecked(),
                    "loop": dlg.loop_chk.isChecked(),
                }
                filename = os.path.basename(path)
                asset_name = self._unique_asset_name(filename, src=path)
                self.assets[asset_name] = path
                parts = [
                    f"video: {os.path.join('assets', asset_name).replace('\\', '/')} ",
                    f"| {caption} ",
                    "| " + " | ".join(f"{k}={'true' if v else 'false'}" for k, v in flags.items()),
                ]
                embed = "[" + "".join(parts) + "]\n"
                self.content_edit.textCursor().insertText(embed)
                self._schedule_autosave()

    def _unique_asset_name(self, name: str, src: str) -> str:
        base, ext = os.path.splitext(name)
        candidate = name
        i = 1
        while candidate in self.assets and self.assets.get(candidate) != src:
            candidate = f"{base}-{i}{ext}"
            i += 1
        return candidate

    # ----- Step 6 helpers -----
    def _render_preview_html(self, text: str) -> str:
        # Convert custom video embeds to HTML5 video tags before Markdown
        def repl_video(m: re.Match) -> str:
            src = m.group(1)
            caption = m.group(2).strip()
            flags_str = m.group(3) or ""
            attrs = {k: v for k, v in (p.split("=") for p in [s.strip() for s in flags_str.split("|") if s.strip()]) if len(k) and len(v)} if flags_str else {}
            bool_attr = lambda k: " " + k if attrs.get(k, "false").lower() == "true" else ""
            video_html = f"<video src=\"{src}\"{bool_attr('controls')}{bool_attr('muted')}{bool_attr('autoplay')}{bool_attr('loop')} style=\"max-width:100%\"></video>"
            if caption:
                return f"<figure>{video_html}<figcaption>{caption}</figcaption></figure>"
            return video_html

        pattern = re.compile(r"\[video:\s*([^|\s]+)\s*\|\s*([^|\]]*)\s*(?:\|\s*(.*?))?\]", re.IGNORECASE)
        text = pattern.sub(lambda m: repl_video(m), text)
        html = md.markdown(text, extensions=["fenced_code", "tables", "toc"])  # basic Markdown
        css = (
            "body{font-family:sans-serif;max-width:850px;margin:1.5rem auto;padding:0 1rem;}"
            " img,video{max-width:100%;height:auto;}"
            " pre{background:#f6f8fa;padding:.75rem;border-radius:6px;overflow:auto;}"
            " blockquote{border-left:4px solid #ddd;margin:1rem 0;padding:.5rem 1rem;color:#555;}"
        )
        return "<html><head><meta charset='utf-8'><style>" + css + "</style></head><body>" + html + "</body></html>"

    def _current_post_dir(self) -> str | None:
        if self.is_editing and self.current_id and self.blogs_dir:
            return os.path.join(self.blogs_dir, self.current_id)
        return None

    def reset_form(self) -> None:
        self.is_editing = False
        self.current_id = None
        self.id_edit.clear()
        self.title_edit.clear()
        self.date_edit.setDate(QDate.currentDate())
        self.excerpt_edit.clear()
        self.read_time_edit.clear()
        self.tags_edit.clear()
        self.content_edit.clear()
        self.assets.clear()
        self.save_btn.setText("Export")
        self.preview.setVisible(False)
        if self.statusBar():
            self.statusBar().showMessage("New post", 3000)
        try:
            if os.path.isfile(self._autosave_path):
                os.remove(self._autosave_path)
        except Exception:
            pass

    def delete_post(self) -> None:
        from PyQt6.QtWidgets import QMessageBox
        if not self.blogs_dir:
            self._warn("Set a Blogs Folder first.")
            return
        item = self.blog_list.currentItem()
        if not item:
            self._warn("Select a post to delete.")
            return
        post_id = item.text()
        post_dir = os.path.join(self.blogs_dir, post_id)
        if not os.path.isdir(post_dir):
            self._warn("Post folder does not exist.")
            return
        m = QMessageBox(self)
        m.setIcon(QMessageBox.Icon.Warning)
        m.setWindowTitle("Delete Post")
        m.setText(f"Delete post '{post_id}'? This cannot be undone.")
        yes = m.addButton("Delete", QMessageBox.ButtonRole.AcceptRole)
        cancel = m.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        m.exec()
        if m.clickedButton() == yes:
            try:
                shutil.rmtree(post_dir)
                if self.statusBar():
                    self.statusBar().showMessage(f"Deleted '{post_id}'", 4000)
                self.refresh_blog_list()
                self.reset_form()
            except Exception as e:
                self._warn(f"Failed to delete: {e}")


class ContentEdit(QTextEdit):
    def __init__(self, owner: "BlogMaker") -> None:
        super().__init__(owner)
        self.owner = owner
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event) -> None:
        md = event.mimeData()
        if md.hasUrls() and any(u.isLocalFile() for u in md.urls()):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event) -> None:
        md = event.mimeData()
        urls = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        if urls:
            self.owner.handle_file_drop(urls)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class VideoOptionsDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Video Options")
        v = QVBoxLayout(self)
        self.caption_edit = QLineEdit(self)
        v.addWidget(QLabel("Caption:"))
        v.addWidget(self.caption_edit)
        self.controls_chk = QCheckBox("controls", self)
        self.controls_chk.setChecked(True)
        self.muted_chk = QCheckBox("muted", self)
        self.autoplay_chk = QCheckBox("autoplay", self)
        self.loop_chk = QCheckBox("loop", self)
        for w in (self.controls_chk, self.muted_chk, self.autoplay_chk, self.loop_chk):
            v.addWidget(w)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        v.addWidget(btns)


def main() -> int:
    app = QApplication(sys.argv)
    window = BlogMaker()
    window.resize(900, 700)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
