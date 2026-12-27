# Third-party notices

Furiganar `v0.1.0` (2026-12-04) is licensed under the MIT License; see [LICENSE](LICENSE).

This file lists the third-party software and data used by, or distributed with, Furiganar, with their licences and
sources. Versions are those of the development environment used to build `v0.1.0` (PySide6 6.12.0, CPython 3.12.0,
Node.js packages from `frontend/package-lock.json`). The translation components (CTranslate2, SentencePiece and the
models of section 6) were added after `v0.1.0`.

## 1. Runtime: Python and libraries

These components are part of the installed application. PyInstaller bundles Python, the libraries and the Qt
libraries inside `dist\Furiganar\`, which the Inno Setup installer copies to `%LOCALAPPDATA%\Programs\Furiganar`.

| Component | Version | Licence | Upstream |
|---|---|---|---|
| Python | 3.12.0 (requires 3.11+) | PSF-2.0 | https://www.python.org/ · https://docs.python.org/3/license.html |
| PySide6 (Essentials, Addons, WebEngine) | 6.12.0 | LGPL-3.0-only (also offered under GPL-2.0-only or GPL-3.0-only) | https://pypi.org/project/PySide6/ · https://code.qt.io/cgit/pyside/pyside-setup.git/ |
| Qt 6.12 and Qt WebEngine 6.12 | 6.12.0 | LGPL-3.0 | https://www.qt.io/ · https://code.qt.io/cgit/qt/ |
| shiboken6 | 6.12.0 | LGPL-3.0-only (also GPL-2.0-only or GPL-3.0-only) | https://code.qt.io/cgit/pyside/pyside-setup.git/ |
| fugashi | 1.5.2 | MIT AND BSD-3-Clause | https://github.com/polm/fugashi |
| unidic-lite | 1.0.8 | MIT (packaging) and BSD-3-Clause (UniDic data, © 2011–2017 The UniDic Consortium) | https://github.com/polm/unidic-lite · https://unidic.ninjal.ac.jp/ |
| pydantic | 2.14.4 | MIT | https://github.com/pydantic/pydantic |
| pydantic-core | 2.50.5 | MIT | https://github.com/pydantic/pydantic-core |
| annotated-types | 0.8.0 | MIT | https://github.com/annotated-types/annotated-types |
| typing-inspection | 0.4.5 | MIT | https://github.com/pydantic/typing-inspection |
| typing_extensions | 4.16.0 | PSF-2.0 | https://github.com/python/typing_extensions |
| lxml | 6.1.3 | BSD-3-Clause | https://github.com/lxml/lxml |
| Jinja2 | 3.1.6 | BSD-3-Clause | https://github.com/pallets/jinja |
| MarkupSafe | 3.0.4 | BSD-3-Clause | https://github.com/pallets/markupsafe |
| qasync | 0.28.0 | BSD-2-Clause | https://github.com/CabbageDevelopment/qasync |
| CTranslate2 (own build, see below) | 4.9.2 | MIT, © 2018 SYSTRAN, © 2019 The OpenNMT Authors | https://github.com/OpenNMT/CTranslate2 |
| SentencePiece | 0.2.3 | Apache-2.0 | https://github.com/google/sentencepiece |

### CTranslate2

Furiganar uses its own build of CTranslate2, made from the unmodified sources by `packaging/build_ctranslate2.py`. It
has no Intel MKL, Intel OpenMP or NVIDIA files. `ctranslate2.dll` contains these libraries:

| Component | Version | Licence | Upstream |
|---|---|---|---|
| oneDNN | 3.5.3 | Apache-2.0 | https://github.com/oneapi-src/oneDNN |
| spdlog | as pinned by CTranslate2 4.9.2 | MIT, © 2016 Gabi Melman | https://github.com/gabime/spdlog |
| cpu_features | as pinned by CTranslate2 4.9.2 | Apache-2.0 | https://github.com/google/cpu_features |

CTranslate2 and SentencePiece need the OpenMP and C++ runtimes of Microsoft Visual C++ (`vcomp140.dll`,
`msvcp140.dll`). They are included unmodified, as the Visual Studio licence terms allow for redistributable files.

### Qt, Qt WebEngine and the LGPL

Qt 6, Qt WebEngine and PySide6 are used under the **GNU Lesser General Public License version 3 (LGPL-3.0)**. The
LGPL-3.0 text is available at https://www.gnu.org/licenses/lgpl-3.0.html.

- Furiganar links to Qt **dynamically**. The Qt DLLs shipped in the application folder are unmodified upstream
  binaries, and they can be replaced with compatible builds of the same libraries.
- The corresponding source code for Qt 6.12 is published by The Qt Company at https://download.qt.io/ and
  https://code.qt.io/cgit/qt/; the source for the PySide6 bindings is at
  https://code.qt.io/cgit/pyside/pyside-setup.git/.
- The Qt translations used by the application (`qtbase_es`, `qtbase_ja`) are part of Qt and covered by the same
  licence.
- Qt WebEngine contains Chromium and other third-party components. Their notices are part of the Qt WebEngine source
  distribution (`src/3rdparty`), available from the Qt source links above.
- Furiganar does not modify Qt. If you modify or relink the Qt libraries, the LGPL-3.0 conditions for the modified
  libraries apply to your distribution.

## 2. Editor

The editor UI is a TypeScript application built with Vite and ProseMirror, and shipped as a single HTML file
(`src/furiganar/ui/editor.html`).

| Component | Version | Licence | Distributed |
|---|---|---|---|
| `@tiptap/pm` | 3.35.1 | MIT | yes, inside `editor.html` |
| ProseMirror (`prosemirror-*` packages) | as locked by `frontend/package-lock.json` (for example `prosemirror-view` 1.44.0, `prosemirror-model` 1.25.13) | MIT | yes, inside `editor.html` |

The following frontend packages are **development tools only** and are not distributed with the application: Vite
8.4.0 (MIT), Vitest 5.1.2 (MIT), jsdom 27.4.0 (MIT), TypeScript 5.9.3 (Apache-2.0), vite-plugin-singlefile 2.3.4
(MIT), Playwright 1.65.2 (Apache-2.0, used by the Chrome checks). The full dependency tree and its licences are
recorded in `frontend/package-lock.json`.

## 3. Build and training tools

These tools are not part of the application's functionality. They are used to produce the build or the model.

| Tool | Version | Licence | Role |
|---|---|---|---|
| PyInstaller | 6.22.3 | GPL-2.0-or-later **with a special exception** that allows building and distributing non-free programs, including the bootloader embedded in generated executables | Builds `dist\Furiganar\` |
| Inno Setup | 6.7.3 | Inno Setup License (https://jrsoftware.org/isinfo.php) | Builds `Furiganar-Setup.exe`; the generated installer contains the Inno Setup setup engine, which its licence permits |
| scikit-learn, NumPy, SciPy | optional `ml` group of `pyproject.toml` | BSD-3-Clause | Train and evaluate the reading model only; not distributed |

PyInstaller itself is not distributed as part of Furiganar. Its bootloader is embedded in `Furiganar.exe`, and the
special exception quoted above covers that use.

## 4. Data

Furiganar's reading model was trained on the corpora below. **None of these corpora is redistributed**: they are not
in this repository, not in `Furiganar-Setup.exe` and not in `src/furiganar/model_readings.json`.

| Data | Source | Licence | Use |
|---|---|---|---|
| Tanaka Corpus | EDRDG / Tatoeba | CC BY (Creative Commons Attribution) | Training and evaluation |
| Aozora Bunko furigana corpus | NDL Lab | No copyright | Cited; not used by the shipped model |
| KWDLC (Kyoto University Web Document Leads Corpus) | Kyoto University, ku-nlp | **No explicit licence** (published for natural-language-processing research) | Cited; not redistributed |
| Wikipedia annotated corpus (`WikipediaAnnotatedCorpus`) | Kyoto University, ku-nlp | CC BY-SA 4.0 | Cited; not redistributed |

- **Tanaka Corpus.** https://www.edrdg.org/wiki/Tanaka_Corpus.html — a collection of short Japanese–English
  example sentences. The project uses it for training and evaluation under its CC BY terms.
- **Aozora Bunko furigana corpus.** https://github.com/ndl-lab/huriganacorpus-aozora — digitised Aozora Bunko
  texts with ruby annotations, published by NDL Lab. The texts carry no copyright. The corpus is credited here, but
  the shipped `v0.1.0` model was trained without it; its literary language did not help the modern-text evaluation.
- **KWDLC.** https://github.com/ku-nlp/KWDLC — the first three sentences of about 5,000 Japanese web documents,
  with readings annotated by Kyoto University. The corpus is published for NLP research and its upstream project
  does not specify a licence. Furiganar cites it and does not redistribute its text.
- **Wikipedia annotated corpus.** https://github.com/ku-nlp/WikipediaAnnotatedCorpus — about 4,000 Japanese
  Wikipedia documents with morphological annotations, by ku-nlp (Kyoto University), under CC BY-SA 4.0. Furiganar
  cites it and does not redistribute its text.

The corpora were downloaded by the project author and are not part of this repository.

## 5. Model weights

`src/furiganar/model_readings.json` (about 1.6 MB) contains the weights of the reading model and is distributed as
part of the Furiganar application.

- The **corpora** used to train it and the **training procedure** are not distributed. The repository does not
  include a data-download or model-reconstruction script, and this notice does not provide one.
- The weights are part of the application. This notice makes no separate licence claim for them beyond that; the
  Furiganar source code is MIT-licensed (see [LICENSE](LICENSE)).
- The file's own `nota` field records the training data and the model type for anyone reading the JSON.

## 6. Translation model

The application includes one translation model. It is a **modified version of an OPUS-MT model** by the Language
Technology Research Group at the University of Helsinki (Helsinki-NLP), under the **Apache License 2.0** that its
model card states.

| Direction | Original model | Revision | Changes made for Furiganar |
|---|---|---|---|
| Japanese to English | https://huggingface.co/Helsinki-NLP/opus-mt-ja-en | `0770961a39ba6bd66305b149c3f4110bcafca2e6` | Fine-tuned, averaged with the original weights and converted to CTranslate2 with int8 weights |

- The modified model keeps the Apache License 2.0. Its text, the notice of changes and a copy of the model card are in
  `src/furiganar/translation_models/`, and the installer puts them next to the model.
- The weights are distributed only inside the application. They are not in this repository.
- The model was fine-tuned on about 19,700 Japanese sentences. The final weights are 55 % of the fine-tuned model and
  45 % of the original one. The English translations of the sentences were **generated by an AI model**, Mistral Large 3
  (`mistral-large-2512`), through the Mistral API. The sentences and translations are not distributed. They come from:

| Source | Licence |
|---|---|
| Wikinews in Japanese, by its contributors: https://ja.wikinews.org | CC BY 2.5 |
| Tatoeba, by its contributors: https://tatoeba.org | CC BY 2.0 FR |
| Aozora Bunko, from `aozorabunko-clean`: https://huggingface.co/datasets/globis-university/aozorabunko-clean | Works in the public domain; compilation under CC BY 4.0 |
| Sentences written by Mistral Large 3 for this project | — |

- OPUS-MT: J. Tiedemann and S. Thottingal, *OPUS-MT – Building open translation services for the World*, EAMT 2020.
  https://github.com/Helsinki-NLP/OPUS-MT-train

## 7. Questions and corrections

If you believe a component is missing from this file or is attributed incorrectly, please open an issue in the
project repository once it is published. Licence texts for the standard licences mentioned here:

- MIT: https://opensource.org/license/mit
- BSD-2-Clause: https://opensource.org/license/bsd-2-clause
- BSD-3-Clause: https://opensource.org/license/bsd-3-clause
- Apache-2.0: https://www.apache.org/licenses/LICENSE-2.0 (full text in
  [src/furiganar/translation_models/LICENSE](src/furiganar/translation_models/LICENSE))
- LGPL-3.0: https://www.gnu.org/licenses/lgpl-3.0.html
- CC BY 2.0 FR: https://creativecommons.org/licenses/by/2.0/fr/
- CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
- CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/
