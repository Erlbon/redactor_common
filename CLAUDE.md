# redactor_common

Shared interface/UX package for the Redactor apps (epub, mp3, video, cbz). Contains the best-of-breed version of each shared mechanism, generalized via accessor callables rather than tied to one app's data model. Consumed as a pip dependency pinned to a tag: `redactor_common @ git+https://github.com/Erlbon/redactor_common.git@<tag>`. Never pin `@main`.

## Commands
- Test: `pytest` (tests in `tests/`)
- Release a version: `python bump_version.py` (keeps `core/version.py` `REDACTOR_COMMON_VERSION` and `pyproject.toml` in lockstep, format `YYYY-MM-DD#NN`), add the version to `CHANGELOG.md`, commit, `git tag YYYY-MM-DD-NN` (the `#` becomes `-`), then `git push origin main --tags`.
- Then, in each consuming app that needs it: bump the `requirements.txt` pin, run its tests, bump its own `APP_VERSION`, add a `CHANGELOG.md` entry, commit.

## Layout
`README.md` is the short guide; `docs/REFERENCE.md` describes each module, `CHANGELOG.md` the versions.
`core/` (e.g. `pipeline.py` (the Redact engine + `commit_in_place`), `tool_locator.py`, `folder_refresh`, `version.py`), `gui/` (e.g. `redact_dialog.py`, `progress.py` with `run_with_progress()`, `sortable_table`, `menu_builder`, `LookupDialogBase`), `tests/`, `.claude/skills/redactor-conventions/`.

The project skill in `.claude/skills/redactor-conventions/SKILL.md` holds the full family conventions; the summary below is the same content.
## Family conventions (apply to every Redactor repo)
1. **Sync first.** Other Claude sessions, sometimes on other machines, edit these repos concurrently. Before editing, and again right before every `git push`: `git fetch origin -q; git status --porcelain -b`. Confirm you match origin and the tree is clean. Fast-forward if behind; resolve if diverged.
2. **Version bump at check-in.** Any commit that changes real code must, in the same check-in, run `python bump_version.py` and add a matching `CHANGELOG.md` entry, before pushing, without being asked. This was missed twice on epubredactor (2026-09-14, 2026-09-17). `release.ps1` does not bump versions for you.
3. **Progress feedback for everything slow.** Every slow operation (folder scan, load, probe, conversion, network call, reload, any loop over more than a handful of books, including a dialog's preview or scan step) shows a progress dialog: `redactor_common.gui.progress.run_with_progress()` for loops (`cancellable=False` for read-only scans, `True` for applies that mutate), `run_busy()` for a single long call (runs it off the GUI thread). A working Cancel wherever the work can be stopped. Only exception: a live-typing preview (search/replace, rename pattern) whose per-item work is cheap pure string logic, confirmed by a timing check at large N.
4. **Promote to redactor_common first.** A fix or feature useful to more than one app is built and verified in `redactor_common`, version-bumped, tagged, and pushed. Then each app bumps its `requirements.txt` pin plus its own `APP_VERSION` and `CHANGELOG.md`. Flag a stale pin rather than ignoring it.
5. **Landing page honesty.** erlbon.github.io's Formats table must match the app's real menu actions and file-picker filters, not what the underlying library could theoretically do.
6. **Cross-platform goal.** A Linux/Mac port is planned. Avoid new unguarded Windows-only code (registry, hardcoded `C:\` paths, Windows APIs without a `sys.platform` guard). Follow the existing patterns: PATH-based tool lookup (`redactor_common/core/tool_locator.py`), `QSettings` with `IniFormat` and an explicit path, `sys.platform == "win32"` guards.
7. **PowerShell 5.1 pitfall in release scripts.** Under `$ErrorActionPreference = "Stop"`, a native command's stderr becomes a terminating error. Redirect only stdout (`cmd | Out-Null`), never `2>&1`, and reset `$LASTEXITCODE` after reading it. Also, the release script tags and pushes before `gh release create`, so "tag exists, release doesn't" is a resumable state; check with `gh release view <tag>`.

8. **Merge straight to main.** One developer, no reviewer (2026-09-28). Finished work that passes its tests is merged into `main` and pushed, not left waiting on a branch or in a PR. If a PR was opened, merge it once CI is green and delete the branch.

9. **Every lookup/import source is in the right-click menu too.** Anything in an app's Import/lookup menu that acts on the selected files (TMDB, Comic Vine, Google Books, MusicBrainz...) also appears in the table's right-click menu, as a "Look Up" submenu when there are several (2026-09-30). Whole-library reports are exempt. Remembered dialog choices (zero-pad width, ASCII checkbox) persist between runs in every app.

10. **No label wider than 80% of the screen.** A QLabel whose natural single-line width would exceed 80% of the screen's available width MUST word-wrap, so text never runs off the window (2026-10-18; trigger: a ~400-char intro cut off in epubredactor's Remove Running Headers dialog). `redactor_common.gui.label_wrap` enforces it: `run_app()` installs the guard (`install_label_wrap_guard(app)`; call it yourself from a custom bootstrap), which wraps labels on show; `lint_label_wrap(folder)` flags long inline `addWidget(QLabel("..."))` without `setWordWrap`. Still call `setWordWrap(True)` on long intro labels yourself.

11. **Icons instead of text where possible.** A button whose meaning an icon can carry (back, forward, use, stop, cancel, add, remove, search...) gets an icon, with the text kept as tooltip and accessible name (2026-11-19; trigger: cbzredactor's Comic Vine lookup, six long text buttons turned into ◀◀ ▶ ▶▶ ■ ✕). Draw icons in the theme's text colour so they show on light and dark; colour only the most-used action (green) and the one that discards work (red); keep repeated actions within a short mouse reach. Details in the skill.

Full text of these rules: `.claude/skills/redactor-conventions/SKILL.md` in redactor_common.

## Releases and updates
Every app updates through one framework, `docs/update-framework.md` (approved 2026-11-07): each release carries `update-manifest.json`, each copy declares its channel in `update-channel`, installers include `installer/update-contract.iss`, and `python -m redactor_common.release publish` (run in the app's repo, configured by its `[tool.redactor-release]`) publishes a pre-release, runs the gate (the previous release's real copy must update itself to the new one) and only then makes it Latest. Apps not yet moved onto it still use the old machine-local scripts in `_shared-tools` (`release.ps1`, `release-<project>.ps1`, not in git); move them one app at a time.


## Line endings
Text files are stored with LF in git (`.gitattributes`: `* text=auto eol=lf`); only `*.bat`/`*.cmd`/`*.ps1` are checked out as CRLF. Do not hand-convert line endings.
