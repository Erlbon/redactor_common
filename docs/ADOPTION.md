# Which app uses what (2026-09-23)

> [!NOTE]
> This is a record from September 2026. The apps changed after that date. Look in the code of an app for its state today.

## Adoption (as of 2026-09-23)

Every app pins `2026-09-23-01` and uses the shared menu bar, shortcuts,
theme, About dialogs, context/column menus, collapsible side panel,
progress dialogs, app bootstrap (crash log, icon, theme), app paths,
subprocess/tool lookup where it shells out, pattern history and the
version bump. Beyond that:

| Module | cbz | epub | mp3 | video |
|---|---|---|---|---|
| Rename/Export + Parse Filename dialogs | ✓ | Rename ✓; Parse keeps its richer local dialog on the shared engine | ✓ | ✓ |
| Search/Replace, Case Conversion dialogs | ✓ | ✓ | — | ✓ |
| Auto-Numbering dialog | ✓ | — | ✓ | ✓ |
| `undo` | ✓ | ✓ | ✓ | ✓ |
| `rename_single_file`, `folder_refresh` | ✓ | ✓ | ✓ | ✓ |
| `sortable_table` | own sort (list-position rows) | ✓ | ✓ | ✓ |
| `column_settings_dialog` (field-key) | ✓ | ✓ (index-based settings migrated once) | ✓ | ✓ |
| `manage_list_dialog` + `managed_list` | ✓ | ✓ | ✓ | own vocabulary editor |
| `quick_pick_dialog` | ✓ | ✓ | ✓ | — |
| `lookup_client` | ✓ | ✓ | — | ✓ |
| `lookup_dialog` | ✓ | ✓ | — | own search/episode pickers |
| Table covers (`visible_rows` + `async_icon_cache`) | ✓ | ✓ | ✓ | — |
| Panel preview (`async_preview`) | ✓ | — | ✓ | ✓ |

History of how the earlier promotions landed is in each app's own
CHANGELOG.md; the two write-ups below are kept for the reasoning they
record.

### The tool_locator promotion, specifically

mp3's original `find_tool()` checked override → bundled `tools/` copy
→ PATH. video's `external_tools.py` only checked override → PATH —
no bundled-dir tier at all, so there was no way to offer video as a
fully portable, no-install-needed distribution the way mp3 could, even
though both projects have the identical "shell out to a real CLI tool"
philosophy (ffmpeg/MKVToolNix for video, mp3val/keyfinder-cli for mp3).

Promoted the three-tier lookup into `core/tool_locator.py`, generalized
so it doesn't need to know anything about a project's own frozen-vs-
dev-mode path resolution (each project still supplies its own
`tools_dir`). Wired video's `get_executable_path()` /
`is_executable_available()` onto it, and added the matching optional
`tools\` → `dist\tools` copy step to video's `build_exe.bat` (mirroring
mp3's) so the new capability is actually reachable, not just present in
code with no way to populate it.

Caught and fixed a real regression while wiring this in: video's
`get_executable_path()` originally returned a configured override
string verbatim, with no existence check at that layer (existence-
gating was `is_executable_available()`'s separate job — a stale
override should fail loudly via the subprocess call itself, not
silently substitute something else). Routing straight through the
shared `find_tool()` broke that, since `find_tool()`'s override
handling gates on existence. Fixed by keeping the "return override
as-is" short-circuit in `get_executable_path()` itself, only handing
off to `find_tool()` for the bundled-dir/PATH fallback when no override
is set. Caught by video's own existing test suite
(`test_override_takes_priority_in_resolved_path`), which is exactly
the point of running it rather than assuming the generalization was
safe. Added two new tests (`TestBundledToolsDir`) proving the new tier
genuinely works — found without PATH or an override, using a real
temp-directory bundled copy, not a mock.

### CollapseToggleButton's missing minimum width (found 2026-09-05)

`CollapseToggleButton.__init__` called `setMaximumWidth(width)` but
never `setMinimumWidth(width)` -- Qt's auto-computed `minimumSizeHint()`
for a `QPushButton` is based on style padding around its glyph, which
on some styles is well over the button's intended ~26px visual width.
A `QSplitter` clamps `setSizes()` against each pane's minimum size, so
`SplitterPaneCollapser.toggle()`'s requested `collapsed_width` (e.g.
32) silently got overridden back up to that larger, invisible floor:
the pane still visibly shrank (so the bug was easy to miss at a
glance), but never actually reached `collapsed_width`, so
`is_collapsed()` never reported `True` and the button got stuck,
unable to toggle back open.

Found while wiring cbzredactor's own side panel onto this (its cover
thumbnail's 60px minimum width made the mismatch large enough to
notice immediately), but the root cause is in this shared button
itself -- every consuming project's collapse toggle is affected until
its pin is bumped past this fix. Also worth checking each project's
own `collapsed_width` constant against whatever its actual panel
content's true minimum width turns out to be (a panel with a wide
minimum-width child, like a cover preview, may need a larger
`collapsed_width` than 32 to actually be reachable -- see cbzredactor's
own `PANEL_COLLAPSED_WIDTH` for the reasoning) -- fixing this button
alone doesn't guarantee 32 is achievable for every panel shape.

## Build scripts

All four projects' `build_exe.bat` now share the same shape: CRLF line
endings (only video's was previously correct for a `.bat` file),
`.spec`-file-based PyInstaller invocation (`python -m PyInstaller
<name>.spec --noconfirm` — epub and mp3 previously used long inline CLI
flag lists), the same failure-message wording (including a PyQt6-install
hint on PyInstaller failure), and the same "this script does NOT bump
the version — run `bump_version.py` yourself first" discipline note
(previously only in video's).

`requirements.txt` dependency floors standardized across all of them:
`PyQt6>=6.6`, `pyinstaller>=6.3` (mp3's had no version pins at all
before).

## Still open

Deliberately left as they are after the 2026-09-23 consolidation --
each is a design decision rather than a copy to delete:

- **epub's Parse Filename dialog** runs on the shared parsing engine but
  keeps its own dialog: it cross-checks each assignment for repetition
  across the batch, sibling files and saved folder metadata, which the
  shared `ParseFilenameDialog` has no equivalent of. Promoting those
  checks into the shared dialog is the natural next step.
- **video's Genre/Language editor** (`gui/vocabulary_editor_dialog.py`)
  is one flat editable list, a simpler model than `ManageListDialog`'s
  hideable-defaults-plus-custom split. Two competing designs for one
  feature; pick one deliberately rather than forcing either.
- **video's TMDB/TheTVDB dialogs** are an interactive search → pick →
  episode-picker flow, not `LookupDialogBase`'s batch "search every row,
  tick Apply" shape. Their HTTP code is on `lookup_client`.
- **"Hiding a column also hides its panel field"** exists twice (cbz's
  form-layout panel, video's grid panel) with different widget
  architectures; sharing it needs design work first.
- **mp3** has no Search/Replace or Case Conversion (no obvious tag use
  case yet).
