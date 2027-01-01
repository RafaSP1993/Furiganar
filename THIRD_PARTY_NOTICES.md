# Third-party notices

Furiganar is © 2026 RafaSP1993 and is licensed under the MIT License; see [LICENSE](LICENSE).

This file lists the third-party software and data used by, or distributed with, Furiganar, with their licences and
sources. Versions are those used to build `v1.1.0`: `packaging/requirements.txt` for the Python packages and
`frontend/package-lock.json` for the Node.js ones. The translation components (CTranslate2, SentencePiece and the
model of section 6) are not in `v0.1.0`.

## 1. Runtime: Python and libraries

These components are part of the installed application. PyInstaller bundles Python, the libraries and the Qt
libraries inside `dist\Furiganar\`, which the Inno Setup installer copies to `%LOCALAPPDATA%\Programs\Furiganar`.

| Component | Version | Licence | Upstream |
|---|---|---|---|
| Python | 3.12.10 (requires 3.11+) | PSF-2.0 | https://www.python.org/ · https://docs.python.org/3/license.html |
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

### Libraries inside the components above

| Component | Version | Licence | Where it is |
|---|---|---|---|
| OpenSSL | 3.0.16 | Apache-2.0 | `libcrypto-3.dll` and `libssl-3.dll`, from Python · https://openssl-library.org/ |
| libffi | 3.4.4 | MIT | `libffi-8.dll`, from Python · https://github.com/libffi/libffi |
| zlib | 1.3.1 in Python, 1.3.2 in lxml | Zlib | Python and lxml · https://zlib.net/ |
| bzip2 | 1.0.8 | bzip2-1.0.6 | `_bz2.pyd`, from Python · https://sourceware.org/bzip2/ |
| XZ Utils (liblzma) | 5.2.5 | Public domain | `_lzma.pyd`, from Python · https://tukaani.org/xz/ |
| Expat | 2.7.1 | MIT | `pyexpat.pyd`, from Python · https://github.com/libexpat/libexpat |
| MeCab | 0.996 | BSD-3-Clause (chosen; also offered under GPL or LGPL) | `fugashi.libs\libmecab-*.dll` · https://taku910.github.io/mecab/ |
| libxml2 | 2.11.9 | MIT | lxml · https://gitlab.gnome.org/GNOME/libxml2 |
| libxslt and libexslt | 1.1.45 | MIT | lxml · https://gitlab.gnome.org/GNOME/libxslt |
| GNU libiconv | as built by lxml 6.1.3 | LGPL-2.1-or-later | lxml · https://www.gnu.org/software/libiconv/ |
| Mesa 3D (llvmpipe) | 11.2.2 | MIT | `PySide6\opengl32sw.dll`, from Qt · https://mesa3d.org/ |
| LLVM | 3.6.2 | University of Illinois/NCSA | `PySide6\opengl32sw.dll`, from Qt · https://llvm.org/ |

GNU libiconv is linked inside the `lxml` modules of the official lxml package, which Furiganar does not modify. The lxml
sources, with the scripts that build those modules with any version of libiconv, are at
https://github.com/lxml/lxml/tree/lxml-6.1.3.

### Microsoft runtimes

Python, Qt, CTranslate2 and SentencePiece need the C, C++ and OpenMP runtimes of Microsoft (`ucrtbase.dll`,
`api-ms-win-*.dll`, `vcruntime140*.dll`, `msvcp140*.dll` and `vcomp140*.dll`). They are included unmodified, as the licence
terms of Visual Studio and of the Windows SDK allow for redistributable files. They are not open source.

### CTranslate2

Furiganar uses its own build of CTranslate2, made from the unmodified sources by `packaging/build_ctranslate2.py`. It
has no Intel MKL, Intel OpenMP or NVIDIA files. `ctranslate2.dll` contains these libraries:

| Component | Version | Licence | Upstream |
|---|---|---|---|
| oneDNN | 3.5.3 | Apache-2.0 | https://github.com/oneapi-src/oneDNN |
| spdlog | as pinned by CTranslate2 4.9.2 | MIT, © 2016 Gabi Melman | https://github.com/gabime/spdlog |
| cpu_features | as pinned by CTranslate2 4.9.2 | Apache-2.0 | https://github.com/google/cpu_features |

### Qt, Qt WebEngine and the LGPL

Qt 6, Qt WebEngine and PySide6 are used under the **GNU Lesser General Public License version 3 (LGPL-3.0)**. The
LGPL-3.0 text is available at https://www.gnu.org/licenses/lgpl-3.0.html.

- Furiganar links to Qt **dynamically**. The Qt DLLs shipped in the application folder are unmodified upstream
  binaries, and they can be replaced with compatible builds of the same libraries.
- The application only includes these Qt libraries: Core, Gui, Widgets, Network, Print Support, SVG, OpenGL, Positioning,
  WebChannel, WebEngine Core, WebEngine Widgets, Qml, Qml Meta, Qml Models, Qml Worker Script, Quick and Quick Widgets. The
  Qt modules that are only offered under the GPL are not included.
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

Furiganar's reading model was trained on the corpora below. **None of them is redistributed**: they are not in this
repository, not in `Furiganar-Setup.exe` and not in `src/furiganar/model_readings.json`. [ml/README.md](ml/README.md)
describes how they were filtered and used.

| Data | Source | Licence | Use |
|---|---|---|---|
| Tanaka Corpus | EDRDG / Tatoeba | CC BY 2.0 FR | Training |
| Tatoeba transcriptions | Tatoeba | CC BY 2.0 FR | Training |
| Aozora Bunko furigana corpus | NDL Lab | No known copyright restrictions | Training |
| ITA corpus | M. Morise and others | Public domain (Unlicense) | Training |
| ROHAN | Masanori Morise | CC0 1.0 | Training |
| KWDLC (Kyoto University Web Document Leads Corpus) | Kyoto University, ku-nlp | No explicit licence | Measuring only |
| Wikipedia annotated corpus (`WikipediaAnnotatedCorpus`) | Kyoto University, ku-nlp | CC BY-SA 4.0 | Measuring only |

- **Tanaka Corpus.** https://www.edrdg.org/wiki/Tanaka_Corpus.html — compiled by Professor Yasuhito Tanaka and maintained by the
  Tatoeba Project. Its readings were extracted and filtered.
- **Tatoeba transcriptions.** https://tatoeba.org/downloads — by the contributors of the Tatoeba Project. Only the
  transcriptions reviewed by a person are used; their readings were extracted and filtered.
- **Aozora Bunko furigana corpus.** https://github.com/ndl-lab/huriganacorpus-aozora — by NDL Lab, National Diet Library,
  Japan. Credited as a courtesy.
- **ITA corpus.** https://github.com/mmorise/ita-corpus — credited as a courtesy.
- **ROHAN.** https://github.com/mmorise/rohan4600 — credited as a courtesy.
- **KWDLC** (https://github.com/ku-nlp/KWDLC) and the **Wikipedia annotated corpus**
  (https://github.com/ku-nlp/WikipediaAnnotatedCorpus) are used only to measure the model. They are not used to train it.

An AI model, Mistral Large 3 (`mistral-large-2512`), helped to discard doubtful examples. It did not write any of them.

## 5. Model weights

`src/furiganar/model_readings.json` contains the weights of the reading model and is distributed as part of the
Furiganar application, under the licence of the project (see [LICENSE](LICENSE)).

- The code that trains it is in [ml/](ml/README.md). The corpora are not distributed: each one is downloaded from its source.
- The file's own `nota` field records the training data and the values it was trained with.

## 6. Translation model

The application includes one translation model. It is a **modified version of an OPUS-MT model** by the Language
Technology Research Group at the University of Helsinki (Helsinki-NLP), under the **Apache License 2.0** that its
model card states.

| Direction | Original model | Revision | Changes made for Furiganar |
|---|---|---|---|
| Japanese to English | https://huggingface.co/Helsinki-NLP/opus-mt-ja-en | `0770961a39ba6bd66305b149c3f4110bcafca2e6` | Fine-tuned, averaged with the original weights and converted to CTranslate2 with int8 weights |

- The modified model keeps the Apache License 2.0. Its text, the notice of changes and a copy of the model card are in
  `src/furiganar/translation_models/`, and the installer puts them next to the model.
- The weights are distributed inside the application and, with the same licence and notices, in the release
  [`translation-model-1`](https://github.com/RafaSP1993/Furiganar/releases/tag/translation-model-1).
  They are not in the git repository.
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
project repository. Licence texts for the standard licences mentioned here:

- MIT: https://opensource.org/license/mit
- BSD-2-Clause: https://opensource.org/license/bsd-2-clause
- BSD-3-Clause: https://opensource.org/license/bsd-3-clause
- Apache-2.0: https://www.apache.org/licenses/LICENSE-2.0 (full text in
  [src/furiganar/translation_models/LICENSE](src/furiganar/translation_models/LICENSE))
- LGPL-3.0: https://www.gnu.org/licenses/lgpl-3.0.html
- CC BY 2.0 FR: https://creativecommons.org/licenses/by/2.0/fr/
- CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
- CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/
