# Furiganar design notes

This document is a public summary of the main technical decisions behind Furiganar `v0.1.0`. It describes what the
application is, how it is put together and why the current design was chosen. It is not a specification and it does
not cover the training data or how to rebuild the reading model; those are deliberately out of scope for the public
distribution.

## 1. Goals and non-goals

Furiganar exists to solve one concrete problem: writing Japanese on Windows with furigana over the kanji, the way a
printed book does it, without asking the writer to type markup. The furigana must be visible while typing, the
readings must be automatic whenever possible, every reading must remain correctable by hand, and the saved file must
be readable outside the application.

On a personal level, my main goal with this project was to practise my skills in spec-driven development: to take a
complete application from written requirements to a Windows installer, and to end up with an editor I could use
personally. I study Japanese as a hobby, and this is the editor I wanted for it.

The v1 targets these product goals:

- a WYSIWYG editor where furigana is drawn above the kanji and never shown as text;
- automatic readings from the Japanese IME, from a morphological analyser and from a small reading model;
- manual correction that is always one action away;
- standard HTML as the document format;
- a Windows installer that does not require Python.

The non-goals are equally deliberate. Furiganar is not a word processor: no tables, images, columns, footnotes,
comments or DOCX/EPUB export. It does not use a cloud, plugins or auto-update. It runs on Windows 10 and 11 only.
The interface has exactly three languages.

The reading model stays small; language-model or BERT-style approaches were rejected as hundreds of megabytes of
dependencies for a gain the project could not justify.

## 2. Architecture

Furiganar is a Python application built on PySide6, with a web-technology editor inside it. A `QWebEngineView` hosts
an editor written in TypeScript and built on ProseMirror. Python owns the document, the files, the Japanese
analysis, the model and the PDF export; the editor owns the text editing experience and the visual layout.

The Python side follows a model–view–presenter arrangement without a framework:

- **Domain modules** contain the logic and do not import Qt. This is what makes the logic testable without a window.
- **Services** wrap stateful resources: the morphological analyser (with a lock, because fugashi does not release
  the GIL), the reading-model provider, the CSS builder and the background job runner.
- **Presenters** decide what to do and talk to a view through a `Protocol`. They do not import Qt either, so most
  interaction logic is tested with a fake view.
- **Views** are Qt widgets that paint and forward events. The main window stays thin; menus and toolbars are built
  in one module.

The boundary between Python and the editor is a **typed bridge**. An `EditorBridge` object is registered on a
`QWebChannel`; every command Python sends is a JSON object with an id, a function name from a fixed list and its
arguments, validated with pydantic before it leaves Python. Editor events — document changed, furigana requested,
selection moved, pages changed, formatting marks requested — arrive as typed signals. A single `qasync` event loop
joins Qt and asyncio. The bridge makes the contract between the two sides explicit and lets each side be tested
independently. The editor is hidden behind a presenter port, and HTML only crosses the bridge as an opaque string in
the few operations that genuinely need it.

## 3. Document format and the ruby model

A Furiganar document is ordinary HTML. Furigana uses the standard ruby element:

```html
<ruby>漢字<rt>かんじ</rt></ruby>
```

Formatting uses ordinary tags (`<b>`, `<u>`, `<s>`, `<em class="bouten">`). Highlights, text colours and paragraph
styles are referenced by id (`<mark data-r>`, `<span data-c>`, `<div class="e-…">`), and their definitions live in
the document's `<head>` inside a `<script type="application/json" id="furiganar-datos">` block. A pure function
turns those tables into the CSS used both on screen and in the saved file, so the two cannot drift apart.

The document is the source of truth: there is no second internal format and no parser of a proprietary syntax. On
open, a normalisation layer validates the JSON with pydantic, repairs what it can, supplies defaults for old files
and preserves unknown keys, so a newer file does not lose data in an older build. The round-trip property — opening
a file and saving it again yields the same document — is a core test.

Inside the editor, ruby is a ProseMirror **mark** over the kanji. Okurigana stays outside the mark, so a word with
furigana behaves as a unit for selection, deletion and formatting, while its reading is drawn by the browser. The
editor serialises back to exactly the same HTML the file format expects.

## 4. Reading pipeline

A reading is resolved in a fixed order, and the first source that can answer wins:

1. **The IME kana.** While a composition is active, the editor remembers the kana the writer typed. When the
   composition is committed, Python distributes that kana over the kanji, aligning the okurigana. This is the most
   reliable source for ambiguous words, because the writer already chose the reading.
2. **The counter rule.** A numeral followed by a counter gets the counter's reading, and kanji numerals and Arabic
   digits are treated alike, so `三冊` and `3冊` behave the same.
3. **Preferred readings.** A small fixed table settles words whose usual reading is not the dictionary's first
   choice (for example 日本 as にほん).
4. **The reading model.** A linear support-vector model scores the candidate readings of each kanji chunk in its
   context and may override the analyser when its confidence reaches a threshold.
5. **UniDic.** If nothing else applies, the reading comes from the morphological analyser.

The IME path is skipped when there is no kana, when the kana does not fit the kanji, when the split is ambiguous,
when the analyser reads the same thing (its word boundaries are finer) or when the kana is only the beginning of a
predicted reading. The model only decides for chunks that exist in its lexicon; everything else is left to UniDic.
Long operations, such as adding furigana to a whole document or running the grammar analysis, execute in background
jobs: a result is discarded if the document changed in the meantime, and the UI never freezes. The IME path stays on
the UI thread because it must answer immediately.

## 5. The editor

ProseMirror provides the document schema, transactions, undo history, input rules, keymaps and IME handling. The
schema knows paragraphs, the ruby mark, page breaks and a mark for horizontal digits inside vertical text.
Decorations — never document changes — draw the grammar-analysis colours and the optional formatting marks, so
analysis can be recomputed and cleared without touching the text or the undo history. Paste is handled
declaratively: the editor keeps the formatting it understands and drops the rest.

**Page mode** deserves a note. A `contenteditable` area is a continuous flow, and the document cannot be split into
page elements: the IME, the cursor and ruby all need one continuous stream. Furiganar therefore keeps the document
as a single flow and simulates A4 sheets behind it. A TypeScript module measures where each line falls, applies
widow and orphan rules and draws the sheet boundaries in a layer that is not part of the document. The gap between
sheets is produced with screen-only CSS. The paper is A4 portrait with 15 mm margins, with a nominal content height
derived from those measurements.

The on-screen pages and the PDF must agree, so the PDF comes from the same layout and dedicated tests compare the
page breaks. Page numbers are drawn with `@page` margin boxes, which keeps them out of the text. Zoom in page mode
cannot use the browser's zoom, because rounding would move lines between pages; instead the whole view is scaled with
a CSS transform while the text keeps its 100 % layout. In continuous and vertical modes the normal zoom is used.
Vertical text is a CSS writing mode, and 縦中横 is a mark that rotates short runs of digits inside a vertical line.

Composition events mark when an IME composition starts and ends, and every command that writes to the document
checks that flag, so a command cannot corrupt an active composition.

## 6. Internationalization

The interface is available in Spanish, English and Japanese and can be switched at run time. The texts live in a
Qt-free Python table: roughly 410 keys, each with its three versions, and a `t()` function that fills placeholders.
A test fails if a key is missing in any language, if a translation is empty, or if the placeholders differ between
languages.

Switching languages does not rebuild the menus. Each menu action, toolbar label and panel keeps its identity, and a
registry of labelling functions re-applies the texts; shortcuts, checked state, connections and the document are
untouched. Qt's own standard dialogs use Qt's Spanish and Japanese translations, swapped at run time. The editor
receives its messages through the bridge, so its notices switch language too. The chosen language is stored in the
user's settings; first use takes the system language if it is one of the three, otherwise English.

## 7. Packaging and distribution

The application is packaged with PyInstaller in **folder mode**, not as a single file: starting is faster and
antivirus false positives are less likely. The build collects fugashi and the whole UniDic dictionary, copies the
built editor HTML, the model weights, the icons and Qt's Spanish and Japanese translations, and excludes the Qt
modules the application does not use. Qt WebChannel must stay, because the bridge needs it. Inno Setup then builds a
**per-user** installer: no administrator rights, installation under `%LOCALAPPDATA%\Programs\Furiganar`, a Start-menu
entry, an optional desktop shortcut and an uninstaller.

With PySide6 6.12 the application folder measured about 838 MB and the installer about 180 MB; Qt WebEngine and the
UniDic dictionary account for most of it. The executable is unsigned, so Windows SmartScreen shows its standard
warning on first launch; the README explains how to continue. The installer was tested on a clean Windows virtual
machine without Python.

## 8. Testing and quality

Testing follows the architecture rather than fighting it:

- **Logic and presenters** are tested with pytest and fake views, without Qt, which is possible because they do not
  import Qt.
- **Qt views** are tested with pytest-qt against the real application, with a hidden window.
- **The editor** is tested in two ways: Vitest suites for its TypeScript modules, and Playwright checks that load
  the built HTML in Chrome with a fake bridge, so they need neither Qt nor a display.
- **Layout and performance** have their own tests: page breaks against the PDF, timings per keystroke and on page
  recalculation.

Test names describe the behaviour they check, not the requirement they belong to. Tests are kept small: one per
behaviour or fixed defect, not one per input. Static checks are part of the routine: ruff for lint and mypy in strict
mode for the Qt-free domain modules. The IME cannot be simulated meaningfully, so composition-dependent behaviour is
verified by hand on a real Microsoft IME.

## 9. Data and model distribution

The reading model is a linear SVM over candidate readings. It was trained on Japanese text corpora that are not
distributed.

Only the **weights** are distributed: `src/furiganar/model_readings.json`, about 1.6 MB, ships with the application.
The corpora are not in the repository and not in the installer, and the training procedure is not published. There
is no data-download or model-reconstruction script. This is deliberate: the corpora carry their own licences and
are large, the model is what a user needs, and publishing the training procedure is a decision separate from
publishing the editor.

## 10. Licensing

Furiganar's own code is released under the MIT License. Third-party components and data are listed in
`THIRD_PARTY_NOTICES.md`, with versions and upstream links.

The Qt stack — PySide6, Qt and Qt WebEngine — is used under the LGPL-3.0. Furiganar links to it dynamically and ships
unmodified Qt binaries, so the libraries remain replaceable, and the corresponding source is available from the Qt
project. The model weights are part of the application; no separate licence claim is made for them. The training
corpora are not redistributed, and their text is not part of the repository or the installer.

## 11. Trade-offs and rejected alternatives

The current design is the result of several explicit trade-offs.

- **Web engine instead of a native text widget.** Tkinter cannot draw ruby, and drawing ruby by hand with Qt's text
  objects would mean reimplementing a text engine. Chromium already handles ruby, line breaking and the IME, at the
  cost of a much larger installer.
- **ProseMirror instead of a hand-rolled editor.** ProseMirror brings a schema, transactions and a real undo history,
  which keeps the document model predictable. The price is a build step and a JavaScript toolchain, kept out of the
  runtime.
- **A folder build instead of one file.** `--onefile` starts more slowly and triggers more antivirus warnings.
- **Simulated pages instead of a paginated document.** Splitting the document into page elements would break the
  cursor, the IME and ruby. The simulated approach keeps one flow and matches the PDF, at the cost of measuring line
  positions after every change.
- **A small local model instead of a language model.** A BERT-style model would be much larger and would add a heavy
  dependency. The linear model is fast enough to run on every decision and small enough to ship.
- **A standard file format instead of a custom one.** HTML with ruby can be opened anywhere and needs no converter;
  the price is a careful normalisation layer and a set of conventions for the data block.
- **No cloud, plugins or auto-update:** each adds failure modes and a security surface a single-purpose editor does
  not need yet.
