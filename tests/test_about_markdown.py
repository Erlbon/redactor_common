"""gui/about_dialog: the Changelog/About/Credits Markdown viewer shows raw angle brackets as text and loses nothing."""

import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication  # noqa: E402

from redactor_common.gui.about_dialog import _markdown_browser  # noqa: E402

_app = QApplication.instance() or QApplication([])


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]{3,}", text)


def test_a_bare_angle_bracket_phrase_does_not_swallow_the_rest():
    """mp3redactor's 2026-09-04#08 entry said: Shows "<multiple values>" when ...; Qt read that as an HTML tag and
    garbled the rest of the entry and every entry below it."""
    md = '## One\n\n- Shows "<multiple values>" when the selection disagrees.\n- Second item, still here.\n\n## Two\n\n- Third item.\n'
    shown = _markdown_browser(md).toPlainText()
    assert "<multiple values>" in shown
    assert "Second item, still here." in shown and "Third item." in shown


def test_everything_in_a_changelog_style_text_is_shown():
    md = (
        "# Changelog\n\n## 2026-01-01#01 -- A title\n\n"
        "- Item with `code`, **bold** and a <tag> and a <b>bold-ish</b>, then <br> more text after.\n"
        "  - Nested <not closed item and the end of the line.\n"
        "  - Next nested item.\n\n## 2026-01-01#02\n\n- Later entry text.\n"
    )
    shown = _markdown_browser(md).toPlainText()
    for word in ("Item", "code", "bold", "tag", "more", "text", "after", "Nested", "closed", "Next", "Later", "entry"):
        assert word in shown, word


def test_markdown_links_and_formatting_still_render():
    browser = _markdown_browser("A [link](https://example.com) and **bold**.")
    assert "link" in browser.toPlainText()
    assert "https://example.com" in browser.toHtml()


def test_the_erlbon_mark_loads_in_both_colours_and_sizes():
    from redactor_common.gui.about_dialog import MARK_SIZE, erlbon_mark_pixmap

    for dark in (False, True):
        for ratio in (1.0, 2.0):
            pixmap = erlbon_mark_pixmap(dark, ratio)
            assert not pixmap.isNull()
            assert pixmap.width() == round(MARK_SIZE * ratio)
            assert pixmap.deviceIndependentSize().width() == MARK_SIZE


def test_the_mark_is_black_on_light_and_white_on_dark():
    from redactor_common.gui.about_dialog import erlbon_mark_pixmap

    def darkest_opaque(pixmap):
        image = pixmap.toImage()
        values = [image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height())]
        opaque = [c.lightness() for c in values if c.alpha() > 200]
        return sum(opaque) / len(opaque)

    assert darkest_opaque(erlbon_mark_pixmap(False)) < 64
    assert darkest_opaque(erlbon_mark_pixmap(True)) > 192


def test_about_dialog_has_made_by_erlbon_and_the_mark_in_the_bottom_row(tmp_path):
    from PyQt6.QtWidgets import QLabel

    from redactor_common.gui.about_dialog import ERLBON_URL, AboutDialog, _MarkLabel

    about = tmp_path / "ABOUT.md"
    about.write_text("Hello.", encoding="utf-8")
    dialog = AboutDialog("Test", "2026-12-01#01", "", "", str(about))
    bottom = dialog.layout().itemAt(dialog.layout().count() - 1).layout()
    widgets = [bottom.itemAt(i).widget() for i in range(bottom.count()) if bottom.itemAt(i).widget()]
    assert isinstance(widgets[0], QLabel) and "made by erlbon" in widgets[0].text()
    assert ERLBON_URL in widgets[0].text() and widgets[0].openExternalLinks()
    assert isinstance(widgets[-1], _MarkLabel) and widgets[-1].has_mark
    assert ERLBON_URL in widgets[-1].toolTip()
