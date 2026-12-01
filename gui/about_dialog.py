"""
redactor_common/gui/about_dialog.py

Two small read-only info dialogs: About (logo + version info + the
content of an About/README markdown file) and a Changelog viewer.
Both render real Markdown -- via Qt's own built-in Markdown support
(QTextDocument.setMarkdown(), which QTextBrowser exposes directly),
rather than showing raw ## headers and [link](url) syntax as flat text.
No editing, no external fetches, nothing more complex than reading a
bundled file and letting Qt render it.

Promoted from the epub project's version, which was already almost
fully generic -- only change here is taking app_name/version/
release_label as constructor parameters instead of importing them from
a fixed core.version module, so every project (including one with no
About dialog at all yet, like mp3) can use this directly.

AboutDialog also takes an optional `component_versions` dict, shown
under the app's own version line -- e.g. {"redactor_common": "..."}.
redactor_common is versioned independently of any consuming project's
own APP_VERSION (see core/version.py); this is the one place a person
can glance and notice a project is running an older vendored copy than
its siblings, without having to go compare files by hand.

`repo_url` (the app's own GitHub repo) and `component_repo_urls` (same
shape as `component_versions`, e.g. {"redactor_common": "https://..."})
turn the version line into clickable links back to the source -- for a
person looking at a build wondering "where did this come from".

The bottom row carries the erlbon maker's mark (decision 13, 2026-11-30):
"made by erlbon" on the left, the solid mark in the bottom-right corner,
both opening https://erlbon.github.io. The mark is embedded in
gui/erlbon_mark_data.py, so no app's PyInstaller spec needs a datas entry.
"""

from __future__ import annotations

import base64
import os

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QPixmap, QTextDocument
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QTextBrowser, QVBoxLayout
from redactor_common.gui.erlbon_mark_data import MARK_PNG_BASE64
from redactor_common.gui.owned_dialog import OwnedDialog


def _read_text_file(path: str) -> str:
    if not path or not os.path.exists(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


class _SafeBrowser(QTextBrowser):
    """Opens only https:// links, in the system browser, and loads no image that is not bundled (qrc: or data:).
    The update dialog shows a GitHub release body in it (card 24, 2026-11-27): a `file:` link or a UNC image there
    must not reach the OS."""

    def __init__(self) -> None:
        super().__init__()
        self.setOpenLinks(False)                # never navigates inside the browser
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(self._open)

    @staticmethod
    def allowed_link(url: QUrl) -> bool:
        return url.scheme().lower() == "https" and bool(url.host())

    def _open(self, url: QUrl) -> None:
        if self.allowed_link(url):
            QDesktopServices.openUrl(url)

    def loadResource(self, kind: int, url: QUrl):  # noqa: N802 - Qt's name
        image = QTextDocument.ResourceType.ImageResource.value
        if int(getattr(kind, "value", kind)) == image and url.scheme().lower() not in ("qrc", "data"):
            return None
        return super().loadResource(kind, url)


def _markdown_browser(markdown_text: str) -> QTextBrowser:
    browser = _SafeBrowser()                    # https:// links open in the system browser, not in-app
    # MarkdownNoHTML: raw HTML is shown as the text it is. With Qt's default a bare <multiple values> in a
    # changelog line (not in backticks) was read as an HTML tag and swallowed the rest of the entry, which came
    # out as broken blocks and lines of spaces (mp3redactor 2026-09-04#08, 2026-10-15). Nobody's About, Credits
    # or Changelog file uses real HTML tags; links are Markdown links and still work.
    browser.document().setMarkdown(
        markdown_text or "*(nothing to show)*",
        QTextDocument.MarkdownFeature.MarkdownDialectGitHub | QTextDocument.MarkdownFeature.MarkdownNoHTML,
    )
    return browser


class AboutDialog(OwnedDialog):
    def __init__(
        self,
        app_name: str,
        app_version: str,
        release_label: str,
        icon_path: str,
        about_path: str,
        component_versions: dict[str, str] | None = None,
        repo_url: str | None = None,
        component_repo_urls: dict[str, str] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle(f"About {app_name}")
        self.resize(520, 560)

        layout = QVBoxLayout(self)

        if icon_path and os.path.exists(icon_path):
            logo_label = QLabel()
            pixmap = QPixmap(icon_path).scaled(
                96, 96, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            logo_label.setPixmap(pixmap)
            logo_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            layout.addWidget(logo_label)

        version_line = f"{release_label}, ver {app_version}" if release_label else f"ver {app_version}"
        header_html = f"<h2>{app_name}</h2><p>{version_line}</p>"
        if repo_url:
            header_html += f'<p style="font-size: 11px;"><a href="{repo_url}">{repo_url}</a></p>'
        # component_versions surfaces shared-package versions (e.g.
        # redactor_common) separately from the app's own APP_VERSION --
        # these are tracked and bumped independently (redactor_common
        # has its own consumers, on their own update cadence), so
        # showing them together here is the one place to notice at a
        # glance that a project is running an older vendored copy than
        # its siblings. component_repo_urls (same keys) turns each one
        # into a link back to that component's own repo.
        if component_versions:
            def _component_html(name: str, version: str) -> str:
                label = f"{name} {version}"
                url = (component_repo_urls or {}).get(name)
                return f'<a href="{url}">{label}</a>' if url else label

            parts = ", ".join(_component_html(name, version) for name, version in component_versions.items())
            header_html += f'<p style="color: gray; font-size: 11px;">{parts}</p>'
        header = QLabel(header_html)
        header.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        header.setTextFormat(Qt.TextFormat.RichText)
        header.setOpenExternalLinks(True)  # links open in the system browser, not in-app
        layout.addWidget(header)

        about_text = _read_text_file(about_path)
        layout.addWidget(_markdown_browser(about_text), 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        buttons.accepted.connect(self.accept)

        # The maker's mark (Erlend, 2026-11-30, decision 13): the bottom row has "made by erlbon" on the left and the
        # mark in the bottom-right corner; both open the landing site.
        bottom = QHBoxLayout()
        made_by = QLabel(f'<a href="{ERLBON_URL}">made by erlbon</a>')
        made_by.setTextFormat(Qt.TextFormat.RichText)
        made_by.setOpenExternalLinks(True)
        made_by.setToolTip(ERLBON_URL)
        bottom.addWidget(made_by)
        bottom.addStretch(1)
        bottom.addWidget(buttons)
        mark = _MarkLabel(self)
        if mark.has_mark:
            bottom.addWidget(mark)
        layout.addLayout(bottom)


ERLBON_URL = "https://erlbon.github.io"
MARK_SIZE = 24  # logical pixels


def erlbon_mark_pixmap(dark_background: bool, device_pixel_ratio: float = 1.0) -> QPixmap:
    """The solid erlbon mark at MARK_SIZE logical px: white on a dark background, black on a light one.
    Uses the 48 px source on high-DPI screens. An empty QPixmap if the embedded data cannot be read."""
    colour = "white" if dark_background else "black"
    source = 48 if device_pixel_ratio > 1.0 else 24
    pixmap = QPixmap()
    if not pixmap.loadFromData(base64.b64decode("".join(MARK_PNG_BASE64[(colour, source)])), "PNG"):
        return QPixmap()
    side = round(MARK_SIZE * device_pixel_ratio)
    if pixmap.width() != side:
        pixmap = pixmap.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
    pixmap.setDevicePixelRatio(device_pixel_ratio)
    return pixmap


class _MarkLabel(QLabel):
    """The mark as a clickable picture that opens ERLBON_URL in the system browser."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        dark = self.palette().window().color().lightness() < 128
        ratio = parent.devicePixelRatioF() if parent is not None else 1.0
        pixmap = erlbon_mark_pixmap(dark, ratio)
        self.has_mark = not pixmap.isNull()
        self.setPixmap(pixmap)
        self.setToolTip(f"erlbon: {ERLBON_URL}")
        self.setAccessibleName("erlbon")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt's name
        if event.button() == Qt.MouseButton.LeftButton:
            QDesktopServices.openUrl(QUrl(ERLBON_URL))
        super().mouseReleaseEvent(event)


class ChangelogDialog(OwnedDialog):
    def __init__(self, changelog_path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Changelog")
        self.resize(560, 560)

        layout = QVBoxLayout(self)
        text = _read_text_file(changelog_path)
        layout.addWidget(_markdown_browser(text), 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class CreditsDialog(OwnedDialog):
    """Third-party libraries, tools, and APIs a project depends on --
    same bundled-markdown-file pattern as ChangelogDialog, just reading
    CREDITS.md instead. Link-heavy content (the whole point is pointing
    people at the projects being credited), so open links externally
    same as the other two dialogs."""

    def __init__(self, credits_path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Credits")
        self.resize(560, 560)

        layout = QVBoxLayout(self)
        text = _read_text_file(credits_path)
        layout.addWidget(_markdown_browser(text), 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
