# The Redactor apps: overview

A short description of the apps and how they fit together, for anyone new to the code.
The repositories have the full and current details.

## What it is

Desktop programs for Windows and Linux that edit the details (metadata) of many files at once.
You open a folder in a table, select files, and edit the fields of all of them together.
A version for macOS is planned. The public site is [erlbon.github.io](https://erlbon.github.io).

| Repository | What it is for |
|---|---|
| [cbzredactor](https://github.com/Erlbon/cbzredactor) | `ComicInfo.xml` in CBZ comic files |
| [epubredactor](https://github.com/Erlbon/epubredactor) | EPUB books, with help for Kobo e-readers |
| [folderredactor](https://github.com/Erlbon/folderredactor) | Folder notes for Pluteus, and clean-up of folder trees |
| [mp3redactor](https://github.com/Erlbon/mp3redactor) | MP3 tags, and checks of the files |
| [videoredactor](https://github.com/Erlbon/videoredactor) | MP4, M4V and MKV files |
| [redactor_common](https://github.com/Erlbon/redactor_common) | The library that all the apps share |
| [redactor-build-tools](https://github.com/Erlbon/redactor-build-tools) | Linux builds, and a Python environment for each app |
| [erlbon.github.io](https://github.com/Erlbon/erlbon.github.io) | The public site |

## The apps

### epubredactor
Bulk EPUB metadata: title, authors, author sort, series and series
number (written both as Calibre's `calibre:series` and as EPUB3
collections), collection, genre, publisher, date, ISBN, DDC, language,
description, cover. Also: validation and fixes on load, Rename/Export by
pattern, Parse Filename → Metadata (with cross-checks against other
files and saved folder metadata), metadata lookups via Google Books, Open
Library and the user's own Calibre install, cover generation and a
"junk cover" flag, Import to EPUB and Polish Book (Calibre
`ebook-convert`/`ebook-polish`), Open with Sigil, Send to Kobo (USB) and
to an eReader (wireless), content scan, missing-space detection,
manifest and navigation repair, image compression. Built for libraries
of 15,000+ books: lazy cover thumbnails and progress dialogs everywhere.
Optional external tools: Calibre, Sigil.

### mp3redactor
Bulk ID3 tag editing (title, artist, album artist, album, track, disc,
year, genre, composer, comment, language, sort fields, AcoustID,
iTunes advisory), with checks: file integrity (`mp3val`), deep decode
check and loudness/ReplayGain (ffmpeg/ffprobe), BPM (`aubio`, in
process), musical key (`keyfinder-cli`), lyrics fetch (LRCLIB) and edit.
Cover art: Cover column with lazy thumbnails, resizable panel preview,
set from an image file or from each file's folder image (`cover.jpg`,
`folder.jpg`, ...), remove, export. Also Import & Convert to MP3,
Rename/Export, Parse Filename, Auto-Numbering. Tags via `mutagen`.

### videoredactor
MP4/MKV metadata with a Content Type filter (Movie / TV / Music Video /
Clip / Misc) that shows only the relevant fields. TMDB lookup (movie and
TV, every match confirmed by hand, with a season/episode picker),
TheTVDB lookup, subtitle download from OpenSubtitles (hash match first),
Remux to MP4, Convert to MP4 (H.264/AAC), Import & Convert other video
formats. Rename/Export, Import from Filename, Case Conversion,
Search/Replace, Auto-Numbering, undo/redo, async thumbnail preview.
External tools, not bundled: ffmpeg and MKVToolNix (found via PATH, a
bundled `tools/` folder, or the default install folder). API keys for
TMDB/TheTVDB/OpenSubtitles are entered by the user.

### cbzredactor
Edits `ComicInfo.xml` (ComicRack/Anansi schema) inside CBZ archives
without touching the page images; creates it on save if missing. Reads
CBR/CBT/CB7 and offers to convert them to CBZ. Lookups via Comic Vine
(needs a free API key; ranked candidates with runner-ups), Bedetheque
and the GCD. Table cover thumbnails (page 1, loaded lazily), async panel
preview, in-process image resizing, Rename/Export, Parse Filename,
Search/Replace, Case Conversion, Auto-Numbering, overwrite review.

## Architecture

Each app is laid out the same way: `core/` holds pure logic with no Qt
(unit-tested without a display), `gui/` holds the PyQt6 windows and
dialogs, `main.py` is the entry point, and tests live in `tests/`
(mp3, video) or at the repo root (epub, cbz).

Each app pins redactor_common to a release tag in `requirements.txt`:

```
redactor_common @ git+https://github.com/Erlbon/redactor_common.git@YYYY-MM-DD-NN
```

Settings live in an app-prefixed `.ini` next to the executable (or the
project root when run from source), never the Windows registry. Frozen
builds use PyInstaller with a `.spec` file (`build_exe.bat`).

## What redactor_common provides

**core/** (no Qt):
- `subprocess_utils.run_tool()`: the one way to run an external tool.
  No console window, `stdin=DEVNULL`, UTF-8 output, a timeout.
- `tool_locator.find_tool()`: override, bundled `tools/`, PATH, then
  well-known install folders.
- `app_paths`, `crash_log`, `version_bump`: per-app paths, crash
  logging, and the `YYYY-MM-DD#NN` version bump.
- Rename and parse engines: `rename_pattern`, `filename_parser`.
- Text operations: `search_replace`, `case_conversion`, `auto_number`,
  `series_numbering`.
- Lists and settings: `managed_list` (hideable defaults plus custom
  entries), `pattern_history`, `table_settings`, and `languages`, one
  ISO 639 table.
- `lookup_client`: HTTP for metadata lookups.
- `undo`, `folder_refresh`, `save_errors`, `error_summary`, `os_utils`.

**gui/** (PyQt6):
- Window shell: `app_bootstrap.run_app()` (startup: crash log, theme,
  icon), `menu_builder` (File / Import / Operations / Settings / Help),
  `standard_shortcuts`, `theme`, `about_dialog`, `context_menu`,
  `column_menu`, `column_settings_dialog`, `collapsible_splitter`,
  `zoom_toolbar`.
- Tables: `sortable_table`, and `visible_rows` + `async_icon_cache`
  (lazy table thumbnails).
- Images: `async_preview` (background image loading), `image_decode`,
  and `image_pane` (the resizable image area in every side panel).
- Progress: `progress` (`run_with_progress`, `ProgressReporter`).
- Shared dialogs: rename/parse, search/replace, case conversion,
  auto-numbering, overwrite review, lookup (`LookupDialogBase`), quick
  pick, list management, single-file rename.

[REFERENCE.md](REFERENCE.md) describes every module.

## Conventions (from the redactor-conventions skill)

1. **Sync first.** Other sessions and machines edit these repos
   concurrently. Before editing and again right before pushing: `git
   fetch origin -q; git status --porcelain -b`.
2. **Version bump at check-in.** Every commit that changes real code
   runs `python bump_version.py` and adds a `CHANGELOG.md` entry in the
   same check-in. Docs-only commits are exempt.
3. **Progress feedback for any per-file loop**, via `run_with_progress()`
   or `ProgressReporter`. `cancellable=False` for read-only scans, `True`
   for applies that change things. The only exception is a live-typing
   preview whose per-item work is cheap string logic.
4. **Promote to redactor_common first.** Anything useful to more than
   one app is built there, version-bumped and tagged, then each app bumps
   its pin, version and changelog.
5. **Landing page honesty.** erlbon.github.io only claims features that
   have shipped, checked against real menus and file filters.
6. **Cross-platform.** No unguarded Windows-only code; guard with
   `sys.platform == "win32"`.
7. **PowerShell 5.1 release-script pitfalls.** Redirect only stdout
   when checking a native command's exit code, and treat "tag exists,
   release doesn't" as a resumable state.
8. **Merge straight to main.** One developer, no reviewer: finished,
   tested work is merged into `main` and pushed, never left waiting on a
   branch or PR.

## Release process

- **redactor_common:** see "Release a new version" in the [README](../README.md).
- **An app:** see [update-framework.md](update-framework.md).

## Testing

Run `pytest` in each repository. Without a screen, set `QT_QPA_PLATFORM=offscreen` first.

## Where to look

- Suite-wide conventions: `redactor_common/.claude/skills/redactor-conventions/SKILL.md`
- Shared code: [REFERENCE.md](REFERENCE.md)
- Setup and rules of an app: `CLAUDE.md` in its repository
- What an app does: its `README.md`
- History: `CHANGELOG.md` in each repository
