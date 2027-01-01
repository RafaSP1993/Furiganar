# Furiganar

Furiganar is a Windows desktop editor for writing Japanese with **furigana over the kanji**, the way a book prints
it. It is WYSIWYG: the readings appear above the kanji as you type, and you never see markup or brackets.

## Status

Latest release: [`v1.1.0`](https://github.com/RafaSP1993/Furiganar/releases/tag/v1.1.0) (2026-12-30) · Windows 10 and 11.

## Features

- **Furigana while you type.** The reading comes from the kana you typed in the Japanese IME, so ambiguous words are
  read the way you meant them.
- **Automatic furigana for existing text.** *Furigana → Add Furigana* analyses the selection (or the whole document)
  with MeCab/UniDic and a small reading model trained for this app.
- **Manual correction.** Press `F2` on a word to pick a reading from a short list next to it, or type your own there.
  You can also remove furigana from a selection or from the whole document.
- **Formatting that suits Japanese.** Paragraph styles, named highlights, named text colours, bold, underline,
  strikethrough and emphasis dots (傍点), plus furigana size.
- **Paragraph tools.** Alignment, indentation, line spacing, bullets, numbering, borders and shading.
- **Links, images and tables.** Images are stored inside the document, and table cells accept furigana and formatting.
- **Vertical text and page mode.** Write 縦書き, switch to A4 pages on screen, number the pages and export the
  document to PDF with the same layout.
- **Japanese typography helpers.** Character-width conversion, kinsoku line breaking, 縦中横 for horizontal digits
  inside vertical text, Japanese symbols, search and replace that ignores width and kana.
- **Grammar analysis.** A side panel colours the parts of speech without touching the document.
- **Offline translation.** *Translate* turns the selected paragraphs, or the whole document, into English in
  a side panel, on your computer and without a connection. It helps to understand a text, but it makes mistakes.
- **Three interface languages.** Spanish, English and Japanese, switched from the View menu without restarting.
- **Standard HTML files.** A saved document is ordinary HTML with `<ruby>`; it opens in any browser.

## Requirements

| What | Version |
|---|---|
| Operating system | Windows 10 or 11 |
| Python (development only) | 3.11 or newer |
| Node.js (to build the editor) | 22.12+ or 24+ |
| Inno Setup (to build the installer) | 6 |

## Install

Furiganar is distributed as `Furiganar-Setup.exe`. The latest build is published on the
[Releases page](https://github.com/RafaSP1993/Furiganar/releases); the steps to build it from source are below.

- The installer is **per user**: it needs no administrator rights and installs under
  `%LOCALAPPDATA%\Programs\Furiganar`.
- It adds a Start-menu entry and, optionally, a desktop shortcut; the uninstaller is listed in
  **Settings → Apps**. Uninstalling keeps your documents, and also the settings, the recovery copies and the log of the
  application: registry key `HKCU\Software\Furiganar` and the folders `%APPDATA%\Furiganar` and `%LOCALAPPDATA%\Furiganar`.
- The executable is not code-signed yet, so the first launch may show **“Windows protected your PC”**. This is
  normal for an unsigned program: choose **More info → Run anyway**. The warning disappears once the build is
  signed.

## Run from source

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m furiganar.main
```

The editor is already built in `src/furiganar/ui/editor.html`, so no Node.js step is needed just to run the app.
Translating needs the translation model, which is not in the repository; everything else works without it. To download
it (about 80 MB), run `python packaging/fetch_translation_model.py`.
Use the Python 3.11+ version installed on your machine in the first command (for example `py -3.12`).

## Build the editor and the installer

The editor is a TypeScript project in `frontend/`. Its build produces the single `src/furiganar/ui/editor.html` that
the application loads.

```powershell
cd frontend
npm ci
npm run build
cd ..
python -m PyInstaller packaging\furiganar.spec
ISCC.exe packaging\installer.iss
```

- `ISCC.exe` is the Inno Setup compiler; if it is not on `PATH`, run it from
  `%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe` or `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`.
- PyInstaller stops if a translation model file is missing or has another SHA-256 than
  `packaging/translation_models.json` says, or if there is another model. The model goes in
  `src/furiganar/translation_models/en/`; `python packaging/fetch_translation_model.py` downloads it and checks it.
- PyInstaller also stops unless `ctranslate2` is the build made with `packaging/build_ctranslate2.py`. The PyPI package
  contains Intel and NVIDIA components that are not open source.
- PyInstaller also stops if the application folder has a package or a part of Qt that is not in the lists of
  `packaging/build_checks.py`, or if a Qt library is missing.
- The version is only in `src/furiganar/__init__.py`. PyInstaller writes it in `Furiganar.exe`, and Inno Setup reads it from
  there.
- PyInstaller leaves the application folder in `dist\Furiganar\` (`dist\Furiganar\Furiganar.exe`).
- Inno Setup leaves the installer in `packaging\salida\Furiganar-Setup.exe`.
- The application folder takes about 740 MB and the installer about 205 MB. Most of that is Qt WebEngine, the UniDic
  dictionary and the translation model.

The published installer is built by GitHub Actions ([build.yml](.github/workflows/build.yml)), with the exact package
versions of `packaging/requirements.txt`.

## Keyboard shortcuts

The table is extracted from the menus in `src/furiganar/ui/actions.py` and from the keys the editor handles itself;
**Help → Keyboard Shortcuts** is built from the same menus at run time.

### File

| Action | Shortcut |
|---|---|
| New | `Ctrl+N` |
| Open… | `Ctrl+O` |
| Open Recent | — |
| Import Text… | — |
| Save | `Ctrl+S` |
| Save As… | `Ctrl+Shift+S` |
| Export → HTML / PDF / Text | — |

### Edit

| Action | Shortcut |
|---|---|
| Undo | `Ctrl+Z` |
| Redo | `Ctrl+Y` |
| Cut | `Ctrl+X` |
| Copy | `Ctrl+C` |
| Paste | `Ctrl+V` |
| Select All | `Ctrl+A` |
| Find… | `Ctrl+F` |
| Replace… | `Ctrl+H` |
| Go to Page… | `Ctrl+G` |

### Furigana

| Action | Shortcut |
|---|---|
| Add Furigana | `Ctrl+Shift+F` |
| Edit Reading… | `F2` |
| Manual Furigana… | `Ctrl+Shift+M` |
| Remove Furigana | `Ctrl+Shift+Q` |
| Show Furigana | `Ctrl+Shift+H` |
| Automatic Furigana While Typing | — |

### Insert

| Action | Shortcut |
|---|---|
| Page Break | `Ctrl+Enter` |
| Link… | `Ctrl+K` |
| Remove Link | — |
| Image… | — |
| Image Properties… | — |
| Table… | — |
| Edit Table → rows and columns | — |
| Japanese symbols | — |

### Format

| Action | Shortcut |
|---|---|
| Bold | `Ctrl+B` |
| Underline | `Ctrl+U` |
| Emphasis Dots (傍点) | `Ctrl+Shift+P` |
| Strikethrough | `Ctrl+Shift+X` |
| Clear Formatting | `Ctrl+Space` |
| Align Left / Center / Align Right / Justify | `Ctrl+L` / `Ctrl+E` / `Ctrl+R` / `Ctrl+J` |

Spacing, character type, 縦中横, furigana size, page numbering, highlights and colours, paragraph styles, indentation,
line spacing, lists, borders and shading are chosen from the Format menu and the format toolbar; they have no default
keyboard shortcut.

### Translate

| Action | Shortcut |
|---|---|
| Translate to English | — |
| Translation Pane | — |

### View

| Action | Shortcut |
|---|---|
| Zoom In | `Ctrl++` or `Ctrl+=` |
| Zoom Out | `Ctrl+-` |
| Reset Zoom | `Ctrl+0` |
| Vertical Text | `Ctrl+Alt+V` |
| Page Mode | `Ctrl+Alt+P` |
| Focus Mode | `F11` (`Esc` leaves it) |
| Formatting Marks | `Ctrl+Shift+8` |
| Grammar Analysis | `Ctrl+Shift+G` |
| Navigation Pane | — |
| Statistics… | — |
| Theme / Language | — |

### Help

| Action | Shortcut |
|---|---|
| Keyboard Shortcuts | `F1` |
| About | — |

Outside the menus: **double-click a word** to edit its reading, and **`Alt+Shift`** switches the input mode of the
Windows Japanese IME.

## File format

A Furiganar document is plain HTML. Furigana is the standard ruby markup:

```html
<ruby>漢字<rt>かんじ</rt></ruby>
```

The document's own data (paragraph styles, highlights, text colours, page numbering) lives in the `<head>`, inside a
single `<script type="application/json" id="furiganar-datos">` block. Formatting uses ordinary tags and attributes
(`<b>`, `<u>`, `<s>`, `<em class="bouten">`, `<mark data-r>`, `<span data-c>`). Because nothing is proprietary, a
saved file opens and reads correctly in a browser, and exporting HTML is essentially a copy of the document.

## Data and model

The reading model was trained only on openly licensed Japanese corpora: Tanaka and Tatoeba (CC BY 2.0 FR), the Aozora Bunko
furigana corpus of NDL Lab, ITA and ROHAN. The **model weights** (`src/furiganar/model_readings.json`) have the
licence of the project. The training code is public, in [ml/](ml/README.md); the corpora are not distributed.

The translator uses an OPUS-MT model by the University of Helsinki (Helsinki-NLP), under the Apache License 2.0,
fine-tuned with translations generated by Mistral Large 3 and converted to int8. It is distributed inside the application
and in the release [`translation-model-1`](https://github.com/RafaSP1993/Furiganar/releases/tag/translation-model-1).

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the licences and attributions of the third-party software
and data.

## Development checks

```powershell
pytest -m "not slow"
pytest
```

```powershell
cd frontend
npm test
cd ..
```

```powershell
ruff check src tests ml
mypy src/furiganar ml
```

`pytest -m "not slow"` runs the application and Qt tests; `pytest` also runs the slow tests: performance and
translation with the real model, which needs its files. The pytest
markers are `mecab`, `slow`, `data` and `qt`. The editor tests are Vitest suites in `frontend/test/`.

## Project layout

| Path | Contents |
|---|---|
| `src/furiganar/` | Python application: document model, reading pipeline, presenters, services and Qt views |
| `frontend/` | TypeScript editor (ProseMirror) built into one HTML file |
| `packaging/` | PyInstaller spec, Inno Setup script and entry point |
| `tests/` | pytest suites, Chrome checks and Qt tests |
| `ml/` | Training and measuring code of the reading model, with its tests; see [ml/README.md](ml/README.md) |
| `docs/` | Public design notes, including `docs/design.md` |

## License

© 2026 RafaSP1993. Furiganar is released under the MIT License. See [LICENSE](LICENSE). Third-party software and data are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
