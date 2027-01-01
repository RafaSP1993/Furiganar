# Reading model

This folder has the code that trains and measures `src/furiganar/model_readings.json`, the model that corrects some of
MeCab's readings. The corpora are not in the repository: each one is downloaded from its own source into `ml/datos/`.

## What the model does

MeCab always gives the first reading. For a word with several readings in the lexicon, a linear SVM scores each
candidate with the surrounding characters and the MeCab type of the word and of its neighbours (noun, proper noun, place,
adverb...). It changes MeCab's reading only when the probability of another candidate reaches the threshold.

Two rules go before the model (`keeps_mecab` in `src/furiganar/model.py`). MeCab's reading stays when the word is a place name
(大分に is おおいた), and when 米 is the country before a noun (米政府 is べい).

## Training data

Only corpora whose licence allows publishing the weights are used.

| Corpus | File in `ml/datos/` | Licence | SHA-256 |
|---|---|---|---|
| [Tanaka Corpus](https://www.edrdg.org/wiki/Tanaka_Corpus.html) | `examples.utf.gz` | CC BY 2.0 FR | `309821b4e49a473fe3e667f3885302765d12a0de85391b8e301de8cddde790f3` |
| [Tatoeba transcriptions](https://tatoeba.org/downloads) | `tatoeba/jpn_transcriptions.tsv.bz2` | CC BY 2.0 FR | `f43a098abf357328d2b7ea7264be1672935e65c14052bba8d9986b04ff1f13f8` |
| [ITA corpus](https://github.com/mmorise/ita-corpus), emotion | `ita/emotion_transcript_ruby_utf8.txt` | Public domain | `8df6127ebde55e7c96d0540c51d1ce83cfb13b9c85138fe64f3508a46e30a5d2` |
| ITA corpus, recitation | `ita/recitation_transcript_ruby_utf8.txt` | Public domain | `87d63cc57e071c5a438378f59109a75b13466298d9fd504650e89ea6145d553c` |
| [ROHAN](https://github.com/mmorise/rohan4600) | `rohan/Rohan4600_transcript_utf8.txt` | CC0 1.0 | `5fec8036f05532f87a599e9f247885307f9501c7963c3be9091d0ab6ce5ffc50` |
| [Aozora Bunko furigana corpus](https://github.com/ndl-lab/huriganacorpus-aozora), NDL Lab | `aozora_dataset.zip` | No known copyright | `8df5aa0722686cf6c9a2a87f4786ceb5453be8c7a7fe1259c457b1f261215500` |

These were also measured and left out, because the model was not clearly better with them:

- the [bibliographic furigana corpus](https://github.com/ndl-lab/huriganacorpus-ndlbib) of NDL Lab (CC BY 4.0);
- [Wikinews in Japanese](https://ja.wikinews.org) (CC BY 2.5), with readings chosen by an AI model;
- the 2008 edition of the Tanaka Corpus (public domain, SHA-256
  `b98033e3d740dae6a2c572795e6c0c768502ab0c2b0a268020e34ebdbb2b05e2`), as a variant without required attribution.

**KWDLC and the Wikipedia annotated corpus (ku-nlp, Kyoto University) are only used to measure.** Nothing in the model
comes from them.

## Cleaning

Every corpus goes through the same rules (`clean.py`, `clean_dataset.py`):

1. Text in NFC, numbers in kanji and readings in hiragana.
2. ぢ/じ and づ/ず follow the usual spelling of the word in Tanaka and Tatoeba.
3. Words are cut like the app cuts them. A longer one is split only if its readings fit.
4. A reading with under 0.5 % of the examples of its word is dropped, unless another corpus has it.
5. Old Japanese, readings that are not hiragana and sentences with unread kanji are dropped.
6. A repeated sentence counts once.
7. No training sentence is equal or almost equal to one that measures the model.

From Tatoeba, only the transcriptions reviewed by a person are used. Tanaka's counters after a number are dropped, because it
gives them without the sound change.

An AI model, Mistral Large 3 (`mistral-large-2512`), read the examples that do not agree with MeCab, without knowing the
reading of the corpus. Those that it read in another way, or doubted about, were dropped. It never changed a label, and no
sentence of the model was written by it. It had to pass an exam first (97.8 % of 400 known readings and all of the 100 wrong ones).

## Words written by an AI model

The corpora have few modern words (児相, 物価高). `written_words.tsv` adds some to the words that MeCab splits:

- Claude (Anthropic) wrote about 7,200 words with their readings, without a dictionary. Only those that the app read wrong were kept.
- Mistral Large 3 read them without knowing that reading. A word was dropped when it gave another one, or when it also accepted
  the one that the app already gave, except a few daily words with a clear usual reading (鶏肉, 昼飯).
- Words that broke more readings than they fixed in KWDLC and Wikipedia were dropped, and also those that the model did not join.

Each line has a word without kana and its only reading in hiragana, and a test checks it. Unlike in the corpora, ー stays (拉麺 is
らーめん). Words with two readings do not go here: they need sentences.

The app also uses the list (`lecturas` in the JSON) for the words that MeCab reads whole but wrong (鶏肉), or cannot read (妊活).

They are only data: the weights do not change, and the model still decides whether to join each word.

## Limits and partition

- Aozora: the first 50 examples of each reading, in an order fixed by the seed (0), with less weight than the others. A reading
  that is only in Aozora needs 1,000 examples.
- `particion_limpia.tsv.gz` has the part (`train`, `dev`, `test`) of each sentence of Tanaka and Tatoeba. Copies and
  almost equal sentences are always in the same part. `fugas_limpio.tsv` lists the ones left out by rule 7.
- `particion.tsv.gz` and `fugas.tsv` are the older partition, which gives the parts of Aozora, KWDLC and Wikipedia.
- The variant, the weight of Aozora, C and the threshold were chosen on the `dev` part of KWDLC, Wikipedia and Tatoeba.
  The final model is trained with `train` and `dev`. Its `nota` field has the values.

## How to train it

```
pip install -e ".[dev,ml]"
```

From the root folder, with `src` in `PYTHONPATH`:

```
python -m ml.clean_dataset              # partition and examples (about an hour with the NDL corpus)
python -m ml.review exam                # optional: needs MISTRAL_API_KEY and stops at 10 dollars
python -m ml.review doubts
python -m ml.review wikinews
python -m ml.choose_variant variants    # trains and measures each variant
python -m ml.choose_variant wikinews
python -m ml.choose_variant tune
python -m ml.choose_variant export      # writes src/furiganar/model_readings.json
python -m ml.joined_words measure       # words that MeCab splits: trains on train, measures on dev
python -m ml.joined_words export        # adds them to model_readings.json (about 3 minutes)
python -m ml.joined_words add           # adds only the words of written_words.tsv, without training
```

`choose_variant export` writes the JSON again without the joined words, so run `joined_words export` after it.

Each step reads what the one before wrote in `ml/datos/`. Some of the texts that rule 7 protects have third-party rights and
are not published, so a model trained without them can differ slightly.

## Tests

```
pytest ml/tests -m "not slow"
```

The tests that need the corpora are skipped when they are missing.
