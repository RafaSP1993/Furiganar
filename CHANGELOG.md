# Changelog

All notable changes to Furiganar are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Changes in `main` for version 1.1.

### Added

- Paragraph tools: alignment, indentation, first-line indentation, line spacing, bullets, numbering, borders and shading.
- Links (`Ctrl+K`) to web and mail addresses. `Ctrl`+click opens a link in the system browser.
- PNG, JPEG, GIF and WebP images, inserted from a file or pasted, with width, alignment and alternative text. They are
  stored inside the document.
- Tables of up to 50 rows and 10 columns, with furigana, formatting, lists and links inside the cells.
- Offline translation from Japanese to English in a side panel, for the selected paragraphs or the whole document.
- The training and measuring code of the reading model, in `ml/`.

### Changed

- *Edit Reading* (`F2`) opens a short list next to the word instead of a dialog, with a field to type another reading.
- The reading model was trained again, only on corpora whose licence allows publishing the weights. It also uses the word
  types of MeCab.
- The reading model no longer changes the readings of place names, or of 米 as a country name, except in some
  ambiguous cases.
- The reading model checks the whole text after MeCab and gives one reading to words that MeCab splits, such as 魚市場
  and 世界中.
- The reading model knows about 500 more modern words, such as 児相, 物価高 and 旅行会社. They were written by an AI model.
- Words with a kanji that MeCab cannot read, such as 断捨離 and 妊活, get their whole reading when the model knows them.
- Some adjectives at the end of a sentence (丸いです, 四角いです) no longer get a colloquial reading, such as まりい.
- 頃 after a date or a number (三日頃) is always read ごろ.
- Counters after a number written in kanji (三日, 二十一回) follow the same rules as those after digits.

## [0.1.0] - 2026-12-04

First public version: a Windows editor for Japanese with furigana over the kanji, distributed as a per-user
installer.

### Added

- WYSIWYG editor for Japanese with standard ruby furigana (`<ruby>漢字<rt>かんじ</rt></ruby>`), rendered by
  Qt WebEngine and edited with ProseMirror.
- Automatic readings while typing: the kana entered in the Japanese IME is used first, then the counter rule, the
  preferred-reading table, a linear SVM reading model and UniDic.
- *Furigana → Add Furigana* for an existing selection or the whole document, run in the background without blocking
  the editor.
- Manual correction: `F2` offers the reading candidates from the model's lexicon, *Manual Furigana* lets you type a
  reading, and furigana can be removed from a selection or the document.
- Show/hide furigana, automatic furigana while typing, and five furigana sizes (40 %, 45 %, 50 %, 55 %, 60 %).
- Standard HTML documents: open, save, save as, recent files, autosave recovery and plain-text import, with the
  document data stored as JSON inside the file.
- Export to HTML, plain text and PDF.
- Character formatting (bold, underline, strikethrough, emphasis dots 傍点), named highlights, named text colours,
  paragraph styles, spacing and character-type conversion.
- Japanese typography: kinsoku line breaking, 縦中横 for horizontal digits inside vertical text, Japanese symbols,
  and search/replace that can ignore character width and kana.
- A4 page mode on screen with the same breaks as the PDF, page numbering, go to page and zoom that does not change
  the pagination.
- Vertical text, focus mode, formatting marks and a navigation pane for headings.
- Grammar analysis panel that colours parts of speech without modifying the document.
- Interface in Spanish, English and Japanese, switched at run time without losing the document.
- Per-user Windows installer built with PyInstaller (folder mode) and Inno Setup 6, with its own icon and an
  uninstaller.

### Changed

- Renamed the project, Python package, executable and installer to Furiganar (`furiganar`, `Furiganar.exe`,
  `Furiganar-Setup.exe`), including the application IDs used for settings, logs, recovery and document data.
- Furigana sizes outside 40/45/50/55/60 are normalised to the nearest supported value.
- Imported text that starts with a UTF-8 or UTF-16 BOM but contains unreadable bytes now reports the encoding and
  imports with replacement characters instead of failing silently.
- Exported plain text uses explicit CRLF line endings.

### Fixed

- Removing furigana from a word no longer leaves the drawn reading on screen or a gap in the text.
- Unknown keys nested inside the document's style, highlight, colour and page-numbering blocks are preserved when a
  file is opened and saved again.
- Opening or importing a damaged file, and choosing a file the application cannot read, report a translated error
  instead of an untranslated exception.
