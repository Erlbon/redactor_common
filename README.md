# redactor_common

The shared library of the Redactor apps. Each app uses it for its windows, dialogs, file handling and updates.

It is for the developer of an app. If you want to use an app, go to [erlbon.github.io](https://erlbon.github.io).

These apps use it:
[cbzredactor](https://github.com/Erlbon/cbzredactor),
[epubredactor](https://github.com/Erlbon/epubredactor),
[folderredactor](https://github.com/Erlbon/folderredactor),
[mp3redactor](https://github.com/Erlbon/mp3redactor) and
[videoredactor](https://github.com/Erlbon/videoredactor).

## What is in it

| Folder | What it has |
|---|---|
| `core/` | The logic, without PyQt6: rename patterns, undo, safe saves, lookups, settings, updates |
| `gui/` | The PyQt6 windows, dialogs, tables and menus |
| `cli/` | The shared command-line part of the apps |
| `installer/` | The Inno Setup part that all the installers include |
| `release.py` | The release tool of the apps |

[docs/REFERENCE.md](docs/REFERENCE.md) describes each module, with examples.

## Install it in an app

You need Python 3.10 or newer.

1. Add this line to the `requirements.txt` of the app. Use the newest [tag](https://github.com/Erlbon/redactor_common/tags).

   ```
   redactor_common @ git+https://github.com/Erlbon/redactor_common.git@2026-12-11-01
   ```

2. Install the requirements in the environment of the app:

   ```
   python -m pip install -r requirements.txt
   ```

3. Import what you need:

   ```python
   from redactor_common.gui.progress import run_with_progress
   ```

> [!IMPORTANT]
> Always use a tag. Do not use `@main`: one bad change here then breaks all the apps at once.

PyInstaller finds the package automatically. The `.spec` file of the app needs no change.

## Run the tests

```
python -m pip install . pytest send2trash
python -m pytest
```

On a computer without a screen, set `QT_QPA_PLATFORM=offscreen` first.

## Release a new version

1. Run the tests.
2. Run `python bump_version.py`. It writes the new version to `core/version.py` and `pyproject.toml`.
3. Add the version and its changes to [CHANGELOG.md](CHANGELOG.md).
4. Commit the changes.
5. Make a tag. For version `2026-12-11#01`, the tag is `2026-12-11-01`.

   ```
   git tag 2026-12-11-01
   git push origin main 2026-12-11-01
   ```

6. In each app that needs the change, put the new tag in `requirements.txt`. Install the requirements, run the tests of the app and commit.

Push the tag here before you change an app. Otherwise, the app cannot install its requirements.

### The two forms of the version

| Where | Form | Example |
|---|---|---|
| `core/version.py`, and the About window of each app | `YYYY-MM-DD#NN` | `2026-12-11#01` |
| `pyproject.toml`, for pip | `YYYY.M.D.N` | `2026.12.11.1` |

## More documents

- [CHANGELOG.md](CHANGELOG.md): what changed in each version
- [docs/REFERENCE.md](docs/REFERENCE.md): each module and how to use it
- [docs/update-framework.md](docs/update-framework.md): how the apps update themselves, and how a release is checked
- [docs/REDACTOR_SUITE_OVERVIEW.md](docs/REDACTOR_SUITE_OVERVIEW.md): the apps and how they fit together
- [docs/ADOPTION.md](docs/ADOPTION.md): which app used what in September 2026, and why

## Licence

[GNU General Public License, version 3 or later](LICENSE).
The `gui/` part uses PyQt6, which has the same licence, or a paid licence from Riverbank Computing.
