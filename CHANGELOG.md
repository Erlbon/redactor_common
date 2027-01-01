# Changes

The versions of redactor_common, newest first. The tag of a version has `-` in place of `#`.

## 2026-09-04#10

- Tags in AVIF pictures (also animated ones) and SVG drawings: `image_meta`, `image_tags` and `face_regions` read and write them like the other kinds. New `core/image_avif.py` and `core/image_svg.py`.
- AVIF: the picture data is never touched; places in the file are moved along. `read_shape_bytes` gives the size as shown, always upright.
- SVG: only the `x:xmpmeta` element in `<metadata>` changes, every other byte stays. UTF-16 and compressed SVG (.svgz) are refused.
- `ImageMetaError` now lives in `core/image_error.py`; `image_meta.ImageMetaError` is the same class.

## 2027-01-01#01

Promoted from imageredactor, for any app that edits the tags inside pictures:

- New `core/image_tags.py`: `read_tags`, `read_faces` and `save_tags`. A save keeps the picture's own permissions, dates and extra streams, sends nothing to the Recycle Bin, and refuses when another program changed the same tags meanwhile.
- New `core/file_swap.py`: `swap_bytes` gives a file new contents, all or nothing, without making it another file.
- New `core/face_regions.py`: whose face is where, in the standard form other photo programs use (XMP mwg-rs).
- `core/image_meta.py`: two more fields, `site` (`photoshop:Source`) and `series` (`prism:seriesTitle`), and `read_shape_bytes`, `clean_field` and `verify_edit`. `read_meta` therefore also returns the two fields when a picture has them. `write_meta` works as before.
- Fixed on the way: faces saved in a JPEG with more than 256 KB before its tags were not found.
- `core/temp_names.py` knows the temp names of `file_swap`.

## 2026-12-26#02

- `core/trash.py`: a file in a folder whose name ends in a dot or a space, such as `R.E.M.`, no longer goes to the Recycle Bin. Windows drops the dot, so the bin found nothing or took the file of a folder `R.E.M` beside it, and `trash_with_retries` called the first a success.
- That file is now kept, with a plain message (`TrashUnavailable`), or goes to the fallback folder if one is set.

## 2026-12-26#01

- Clearer messages in the shared dialogs: duplicates, overwrite review, list management, folder notes, rename and undo.
- The message about a path that is too long says "file", not "book": all the apps show it.
- The README is short. The module descriptions are now in `docs/REFERENCE.md`, and this file has the version history.
- No function, option or file format changed.

## 2026-12-11#01

- The new erlbon mark: E and B joined at the top.

## 2026-12-01#01

- The About box gets the erlbon maker's mark: a bottom row with "made by erlbon" on the left and the solid mark, black on light and white on dark, in the bottom-right corner.
- Both open https://erlbon.github.io.
- The mark is embedded in `gui/erlbon_mark_data.py`, so no app spec changes.

## 2026-11-28#01

- Videoredactor review cards 82 and 83: the Identical duplicate tier is described as "The contents were checked and match." and is only for a full hash or full compare, not a sampled fingerprint.
- `AsyncPreviewLoader.cancel()` says plainly that it does not stop or wait for a running load, and `shutdown()` is the call to make before a file operation.

## 2026-11-27#08

- The shared lookup dialog catches an exception from a search per row: the row shows "(error)" with the message and the status line counts it, instead of the exception escaping and losing every result of the batch.
- "Search This Item" is guarded the same way.
- Cbzredactor review card 63.

## 2026-11-27#07

- The overwrite review reads an enum field by its value: `str()` of a text-based enum gives "ContentType.UNSET", so videoredactor's unset Content Type looked like a value to overwrite and every scene lookup opened the review for nothing.

## 2026-11-27#06

- Mp3redactor's review of 2026-11-27, cards 67 and 68: `sanitize_filename` puts "_" before a Windows device name such as CON, AUX or NUL, as `render_filename` already did, so a book titled "Con" no longer becomes a name Windows refuses.
- The folder-cover finder no longer takes Windows Media Player's `albumartsmall.jpg` thumbnail as the album's cover.

## 2026-11-27#05

- Tests only, CI green again: the fake tools in the tests are executable, as `find_tool` now wants on Linux/Mac, and the trash test stubs the pywin32 check.
- No library change from #04.

## 2026-11-27#04

- Review of 2026-11-27, batch 4, the checks found real: on Windows `move_to_trash` refuses (or uses the fallback folder) when send2trash's modern back-end cannot load, because the legacy one deletes a file too big for the Recycle Bin without a word (`trash.windows_bin_is_safe`; apps need pywin32).
- The media preview lets go of its file on Esc and `media_preview.release_previews_of(paths)` frees it before a rename.
- The icon and hash caches use their own pool, drained at quit (`async_icon_cache.cache_pool`).
- The duplicates dialog trashes with progress and Cancel.
- The overwrite review reads numbers and compares stripped values.
- A blank line inside a subtitle cue no longer splits it.
- The ComicInfo reader picks the entry the writer rewrites.
- Default LRCLIB clients share one pace.
- A working translation group resets the failure run.
- MusicBrainz busy waits watch the fetch's `should_cancel`.
- `ColumnFilterHeader.selected_visible_rows()`.
- The CLI refuses an `--output` that is also an input.

## 2026-11-27#03

- Review of 2026-11-27, batch 3, crashes and wrong results: an error before the QApplication exists is printed instead of a silent abort.
- One natural sort key (`core/path_column.natural_sort_key`, `isdecimal`) so "Track 10²" sorts.
- Search & Replace catches a missing `\g<name>`, waits 250 ms after typing and stops a regex pass that runs over a second.
- Series numbers take a decimal comma and refuse exponents, Infinity and NaN (`series_numbering.parse_series_value`), and the quick prompt asks again.
- PageCount counts tif/avif/jxl and is never written as 0.
- The overwrite review keeps same-named files apart.
- Local database names keep combining marks and NFC-match, and a UNC database opens (`local_db.sqlite_ro_uri`).
- MySQL `_binary '...'` is one value.
- Unclosed links in notes are linear.
- An odd journal line is skipped and journaling never blocks a save.
- Dump reading errors (zlib too) are "Couldn't read" and the caller's own errors keep their message.
- MusicBrainz, Wikipedia and Discogs answers of the wrong shape are their module's error.
- Identical subtitle cues count as translated.
- Deep JSON in a settings file is refused.
- The settings export drops more secret names at every depth and the import keeps value types.
- A keyring entry that cannot be replaced no longer hides the fallback copy.
- Pasted keys are stripped.
- A folder is not a tool.
- ID3 v2.3 takes a year for a year-month date.
- ComicInfo extras lose a default namespace.
- Quick Pick never returns a hidden row.
- COM¹-LPT³ are reserved.
- "Spider-Man" keeps its dash.

## 2026-11-27#02

- Review of 2026-11-27, batch 2, release and update: `publish` stops when an existing tag is not on HEAD, refuses a stale build under `--skip-build`, and builds its notes from every CHANGELOG section since the Latest release (`core/release_notes.build_notes`).
- `gate`/`promote` accept only a release tag.
- On Linux/Mac the gate stops a program's whole process group.
- A cut-off download is "could not download".
- An installer update downloads into a `mkdtemp` folder, is hashed again right before it runs (`selfupdate.verify_download`) and day-old installer folders are cleared at start-up.
- `UpdateSettings.update` is locked and returns False instead of raising.
- The release notes browser opens only https links and loads no outside image.
- The post-update relaunch runs as the original user (`runasoriginaluser`).
- `bump_version.py` never moves the version backwards.
- The pre-commit hook checks the staged blobs.

## 2026-11-27#01

- Review of 2026-11-27, batch 1, files at risk: a cross-volume move compares every byte of the copy before the original goes to the Recycle Bin, and can be cancelled mid-file (`move_plan.MoveCancelled`).
- Move into Folders runs on a worker thread and logs each move for Undo as it happens (`RenameLog.open_batch`).
- `RenameLog.record` returns False and never writes over a log it could not read.
- The "not duplicates" store and the undo log set a damaged file aside as `.damaged`.
- Cancel in a threaded Redact keeps the window blocked until the file in hand is done (`work_progress.run_work_with_progress(on_cancel=)`).
- The quarantine-folder fallback leaves no copies behind on a locked file.
- Notes undo works in folders ending in a dot.
- The duplicates guard compares physical files.
- `.redactor-*` audio temp files are hidden.
- `rewrite_archive` refuses an existing other target unless `overwrite=True` (cbzredactor's Save As must pass it).
- Saves keep the read-only flag and creation time (`os_utils.apply_file_attributes`).
- A database build that cannot replace the old one is kept as `.partial`.
- A busy notes cache is no longer deleted.
- The Redact report lists a skipped file's changes under NOT SAVED.
- A case-only change in Move into Folders is done.

## 2026-11-26#02

- The Delete key in an app with Delete Files asks "Remove from List / Delete Files (Recycle Bin) / Cancel", with Remove from List as the default button: `gui/remove_or_delete.py` (`ask_remove_or_delete`) and `standard_menus.remove_or_delete_action(slot)` for the app's hidden list. In such an app Remove from List has no shortcut.
- Shift+Delete stays Delete Files. Apps without Delete Files keep Delete = Remove from List.

## 2026-11-26#01

- MusicBrainz's `_get` is one request again, as before `#05`: mp3redactor's notes flow imports it as its single attempt and runs its own announced retries, and the extra layer made them multiply and wait silently. The 503 retries now live in `_get_retrying`, used by `search_releases`, `fetch_release` and `release_ids_from_link`, and a fetch's `on_busy(seconds)` hook is told before each wait.

## 2026-11-25#05

- MusicBrainz: a 503 "currently busy" answer is retried after 2, 5 and 10 seconds instead of failing the lookup (`fetch_json(retry_503=)`).
- The search also tries album artist + album as one title ("Bloodstains Across" + "Switzerland", where the album alone finds 371 other "Switzerland"s) and the album under "Various Artists".
- "VA" is searched as "Various Artists".
- `is_various()` now lives in `lookups/musicbrainz.py`.

## 2026-11-25#04

- Discogs finds compilations whose album artist is a series name or a band, such as "Bloodstains Across": after artist + title it searches the free text, then the title under "Various", then the title alone.
- "VA" / "V/A" / "Various Artists" are one artist.
- A Various release looked for under another name is exact when the files' titles are its tracks' titles, and its album may be that name + the Album tag ("Bloodstains Across" + "Switzerland"). The lookup dialogs' "Search This Item" now sends a cleared query field as blank instead of reusing the default.

## 2026-11-25#03

- A pasted Discogs "link" of junk digits, such as thousands of them or a superscript, is "not a Discogs link" instead of a ValueError.

## 2026-11-25#02

- `%dummy%` in parse patterns skips text and may repeat.
- Discogs and MusicBrainz read a pasted release link: `parse_discogs_link()` / `release_from_link()`, `parse_musicbrainz_link()` / `release_ids_from_link()`.

## 2026-11-25#01

- The Parse dialog can parse a tag field, not just the filename (`source_fields` + `get_field_text`).
