# Translation model

The model in `en/` is a modified version of an OPUS-MT model by the Language Technology Research Group at the
University of Helsinki (Helsinki-NLP). It is distributed under the Apache License 2.0; see `LICENSE`.

| Folder | Original model | Revision | Changes |
|---|---|---|---|
| `en/` | https://huggingface.co/Helsinki-NLP/opus-mt-ja-en | `0770961a39ba6bd66305b149c3f4110bcafca2e6` | Converted to CTranslate2 with int8 weights |

`opus-mt-ja-en.md` is the model card of that revision, which states the licence.

The weights are not in the git repository. `packaging/translation_models.json` has the SHA-256 of each file.
