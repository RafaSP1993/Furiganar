"""Control set for the readings: full texts with their furigana."""
import re
from collections import Counter

import pytest
from benchmark_common import (
    DATA,
    ES_KANJI,
    PRENSA,
    READING,
    TEXTS_PRENSA,
    Word,
    app_segments,
    compare,
    defects,
    furigana_around,
    texts,
)

REPORT_PATH = DATA / "control_informe.md"


def test_control_texts_well_annotated():
    """Check that the control texts are well annotated (does not need MeCab)."""
    all_texts = texts()
    assert len(all_texts) >= (14 if PRENSA.exists() else 9)
    for key, paragraphs in all_texts.items():
        for paragraph in paragraphs:
            assert not re.search("[｜《》]", paragraph.text), f"{key}: anotación mal cerrada en «{paragraph.text[:40]}…»"
            covered = set()
            for word in paragraph.words:
                assert word.end > word.start and ES_KANJI.search(paragraph.text[word.start:word.end]), (key, paragraph.text[word.start:word.end])
                assert all(READING.fullmatch(x) for x in word.readings), (key, paragraph.text[word.start:word.end], word.readings)
                covered.update(range(word.start, word.end))
            missing = [c for i, c in enumerate(paragraph.text) if ES_KANJI.match(c) and i not in covered]
            assert not missing, f"{key}: kanji sin lectura de referencia {missing} en «{paragraph.text[:40]}…»"
    for text_name, word, occurrence in defects():
        assert text_name in all_texts or (text_name in TEXTS_PRENSA and not PRENSA.exists()), (
            f"defecto de un texto que no existe: {text_name}")


@pytest.mark.mecab
@pytest.mark.slow
def test_no_reading_fails_except_known_defects(monkeypatch):
    """Check that no reading fails except the known defects."""
    pytest.importorskip("fugashi")
    from furiedit import readings

    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings.PersonalDictionaryService())
    known = defects()
    seen: set = set()
    summary, new_failures, fixed, model, spaces, detail = [], [], [], [], [], []
    totals = Counter()
    all_texts = texts()
    for key, paragraphs in all_texts.items():
        counts = Counter()
        occurrences: Counter = Counter()
        for paragraph in paragraphs:
            segments = app_segments(paragraph.text)
            without_model = {(i, f): o for i, f, _, o in compare(paragraph.text, paragraph.words, app_segments(paragraph.text, False))}
            mapping = [i for i, c in enumerate(paragraph.text) if not c.isspace()]
            reindex = {v: k for k, v in enumerate(mapping)}
            compact = "".join(paragraph.text[i] for i in mapping)
            compact_words = [Word(reindex[word.start], reindex[word.end - 1] + 1, word.readings) for word in paragraph.words]
            compact_segments = app_segments(compact)
            without_spaces = {
                (mapping[i], mapping[f - 1] + 1): o for i, f, _, o in compare(compact, compact_words, compact_segments)
            }
            for start, end, expected, current in compare(paragraph.text, paragraph.words, segments):
                word = paragraph.text[start:end]
                occurrences[word] += 1
                defect_key = (key, word, occurrences[word])
                ok = current in expected
                counts["bien" if ok else "mal"] += 1
                context = f"{paragraph.text[max(0, start - 10):start]}【{word}】{paragraph.text[end:end + 10]}".strip("　 ")
                if not ok:
                    line = (f"{key}\t{word}\t{occurrences[word]}\t{'|'.join(expected)}\tsale {current}"
                            f"\t{context}  =>  {furigana_around(segments, start, end)}")
                    if defect_key in known:
                        seen.add(defect_key)
                        detail.append("  [conocido] " + line)
                    else:
                        new_failures.append(line)
                elif defect_key in known:
                    seen.add(defect_key)
                    fixed.append(f"{key}\t{word}\t{occurrences[word]}\t{context}")
                mecab = without_model.get((start, end))
                if mecab is not None and mecab != current:
                    effect = "gana" if ok else ("pierde" if mecab in expected else "cambia (las dos mal)")
                    model.append(f"{effect}: {word} {mecab} -> {current} (esperada {'|'.join(expected)}) | {context}")
                other = without_spaces.get((start, end))
                if other is not None and other != current:
                    spaces.append(f"{word}: tal cual {current}, sin espacios {other} "
                                  f"(esperada {'|'.join(expected)}) | {context}")
        totals += counts
        evaluated = counts["bien"] + counts["mal"]
        summary.append(f"  {key:<12} {counts['bien']:>4} / {evaluated:<4} ({counts['bien'] / evaluated:.1%})")
    unseen = sorted(k for k in set(known) - seen if k[0] in all_texts)
    evaluated = totals["bien"] + totals["mal"]
    effect_counts = Counter(x.split(":")[0] for x in model)
    report = [
        f"Conjunto de control (textos): {evaluated} palabras evaluadas, {totals['bien']} bien ({totals['bien'] / evaluated:.1%}), "
        f"{totals['mal']} mal. Fallos nuevos (no están en textos_control_defectos.tsv): {len(new_failures)}.",
        *([] if PRENSA.exists() else ["Sin textos_control_prensa.md (no se versiona): solo los textos propios."]),
        "",
        "Por texto (bien / evaluadas):",
        *summary,
        "",
        f"Fallos nuevos ({len(new_failures)}). Para cada uno: ¿referencia mal escrita o defecto de la app? Los defectos se",
        "copian a textos_control_defectos.tsv (columnas: texto, palabra, aparición, esperada, nota).",
        *(f"  {x}" for x in new_failures),
        "",
        f"Defectos conocidos que ya salen bien ({len(fixed)}): quitarlos de la lista.",
        *(f"  {x}" for x in fixed),
        *([f"Defectos de la lista que ya no aparecen (texto cambiado): {unseen}"] if unseen else []),
        "",
        f"Modelo de lecturas: cambia {len(model)} lecturas de MeCab ({effect_counts['gana']} gana, {effect_counts['pierde']} "
        f"pierde, {effect_counts['cambia (las dos mal)']} cambia una lectura mala por otra).",
        *(f"  {x}" for x in model),
        "",
        f"Espacios: palabras cuya lectura cambia al quitar los espacios del párrafo ({len(spaces)}).",
        *(f"  {x}" for x in spaces),
        "",
        f"Defectos conocidos que siguen fallando ({len(detail)}):",
        *detail,
    ]
    REPORT_PATH.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(report[0])
    assert not new_failures, f"{len(new_failures)} fallos nuevos; detalle en {REPORT_PATH}"
