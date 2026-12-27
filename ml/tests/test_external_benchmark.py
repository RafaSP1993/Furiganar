"""Layer 3 external benchmark: web-style text."""
from collections import Counter, defaultdict
from pathlib import Path

from benchmark_common import COLUMNAS, read_external

from ml import benchmark, knp
from ml import candidates as cand

ROOT = Path(__file__).resolve().parents[2]

REPORT_PATH = benchmark.BANCO / "informe_externo.md"
MINIMUM = 15
REGISTROS = ("noticia", "blog", "foro", "manual", "diálogo", "aviso", "correo", "enciclopedia", "receta")
CONFIANZAS = ("alta", "media", "baja")
WORDS = {
    "方": ("ほう", "かた"),
    "何": ("なに", "なん"),
    "今日": ("きょう", "こんにち"),
    "一日": ("いちにち", "ついたち"),
    "分": ("ぶん", "ふん", "ぷん"),
    "十分": ("じゅうぶん", "じゅっぷん|じっぷん"),
    "人気": ("にんき", "ひとけ"),
    "生物": ("せいぶつ", "なまもの"),
    "側": ("がわ", "そば"),
    "市場": ("しじょう", "いちば"),
    "後": ("あと", "ご", "のち"),
    "間": ("あいだ", "ま", "かん"),
    "中": ("なか", "ちゅう", "じゅう"),
    "下": ("した", "もと"),
    "開": ("あ", "ひら"),
    "行": ("い", "おこな"),
    "風": ("かぜ", "ふう"),
    "年": ("とし", "ねん"),
    "日": ("ひ", "にち"),
    "生": ("なま", "せい"),
}
OTRAS = {"生物": ("いきもの",)}


def _is_hiragana(s: str) -> bool:
    return bool(s) and all("ぁ" <= c <= "ゖ" or c == "ー" for c in s)


def readings_of(word: str) -> set[str]:
    return {x for cls in WORDS.get(word, ()) for x in cls.split("|")} | set(OTRAS.get(word, ()))


def clase(row: dict) -> str:
    """Reading class of the row, or "doble: a|b" when several readings are valid."""
    reading = row["lecturas"]
    return reading if reading in WORDS.get(row["palabra"], ()) else f"doble: {reading}"


def check(rows: list[dict]) -> list[str]:
    """Format and content errors."""
    errors, ids, normalized = [], Counter(row["id"] for row in rows), {}
    for row in rows:
        row_id = row["id"]
        if ids[row_id] > 1:
            errors.append(f"{row_id}: id repetido")
        if row["palabra"] not in WORDS:
            errors.append(f"{row_id}: palabra «{row['palabra']}» fuera de la lista")
            continue
        start, end, sentence = row["inicio"], row["fin"], row["frase"]
        if not (0 <= start < end <= len(sentence)) or cand.canonico(sentence[start:end]) != row["palabra"]:
            errors.append(f"{row_id}: frase[{start}:{end}] = "
                          f"«{sentence[start:end] if 0 <= start < end <= len(sentence) else ''}» no es "
                          f"«{row['palabra']}» en «{sentence}»")
        readings = row["lecturas"].split("|")
        if not all(_is_hiragana(reading) for reading in readings):
            errors.append(f"{row_id}: lecturas «{row['lecturas']}» no son hiragana")
        elif not set(readings) <= readings_of(row["palabra"]):
            errors.append(f"{row_id}: lecturas «{row['lecturas']}» no son de «{row['palabra']}» "
                          f"{WORDS[row['palabra']]}")
        if row["registro"] not in REGISTROS:
            errors.append(f"{row_id}: registro «{row['registro']}» no está en {REGISTROS}")
        if row["dificil"] not in ("sí", "no"):
            errors.append(f"{row_id}: dificil «{row['dificil']}» no es sí/no")
        if row["confianza"] not in CONFIANZAS:
            errors.append(f"{row_id}: confianza «{row['confianza']}» no está en {CONFIANZAS}")
        norm = benchmark.normal(sentence)
        if norm in normalized:
            errors.append(f"{row_id}: frase repetida (igual que {normalized[norm]})")
        normalized.setdefault(norm, row_id)
    return errors


def recuento(rows: list[dict]) -> dict[str, Counter]:
    """Count rows per word and reading class."""
    counts = defaultdict(Counter)
    for row in rows:
        counts[row["palabra"]][clase(row)] += 1
    return counts


def faltan(rows: list[dict]) -> list[str]:
    """Classes (and words) below the minimum."""
    counts = recuento(rows)
    missing = []
    for word, classes in WORDS.items():
        for cls in classes:
            if counts[word][cls] < MINIMUM:
                missing.append(f"{word} {cls}: {counts[word][cls]} de {MINIMUM}")
    return missing


def leaks(rows: list[dict], corpus_sentences, watched: dict[str, list[str]]):
    """Find corpus or watched-text sentences equal or near-equal to an externo sentence."""
    watch = benchmark.Watch({"externo": [row["frase"] for row in rows]})
    by_sentence = {row["frase"]: row["id"] for row in rows}
    found, read_counts = [], Counter()
    for corpus, part, origin, sentence in corpus_sentences:
        read_counts[corpus] += 1
        for k, kind, similarity in watch.search(sentence):
            external = watch.sentences[k][1]
            found.append((by_sentence[external], external, corpus, part, origin, sentence, kind, similarity))
    for source, sentences in watched.items():
        read_counts[source] += len(sentences)
        for sentence in sentences:
            for k, kind, similarity in watch.search(sentence):
                external = watch.sentences[k][1]
                found.append((by_sentence[external], external, source, "", "", sentence, kind, similarity))
    return found, read_counts


def en_test(zips=None) -> dict[str, dict[str, Counter]]:
    """Count word readings in the test part of KWDLC and Wikipedia."""
    zips = zips if zips is not None else knp.ZIPS
    result = {}
    for corpus, path in zips.items():
        if not Path(path).exists():
            continue
        counts = defaultdict(Counter)
        for _, _, _, _, ts, _ in knp.read(corpus, path, splits=("test",)):
            for _, _, t, reading, num in ts:
                key = num + t if num and num + t in WORDS else t
                if key in WORDS:
                    counts[key][reading] += 1
        result[corpus] = counts
    return result


def marcar(row: dict) -> str:
    start, end, sentence = row["inicio"], row["fin"], row["frase"]
    return f"{sentence[:start]}【{sentence[start:end]}】{sentence[end:]}"


def _doubt_order(row: dict) -> tuple:
    return ({"baja": 0, "media": 1, "alta": 2}.get(row["confianza"], 3), row["dificil"] != "sí", row["id"])


def report(rows, errors, found_leaks, read_counts, test_corpus) -> str:
    counts = recuento(rows)
    lines = ["# Banco de pruebas, capa 3: prueba externa", "",
             "Generado por `ml/tests/test_external_benchmark.py` a partir de `ml/tests/datos/banco/externo.tsv` (frases "
             "escritas por Claude, no copiadas; se versiona). No se versiona este informe. Para la revisión del "
             "usuario y el análisis de Claude.", "",
             f"- Frases: **{len(rows)}**; palabras: {len(counts)} de {len(WORDS)}; mínimo por lectura: {MINIMUM}.",
             f"- Difíciles: {sum(row['dificil'] == 'sí' for row in rows)}; confianza media: "
             f"{sum(row['confianza'] == 'media' for row in rows)}; baja: "
             f"{sum(row['confianza'] == 'baja' for row in rows)}.",
             f"- Errores de formato o contenido: **{len(errors)}**; lecturas por debajo del mínimo: "
             f"**{len(faltan(rows))}**; leaks: **{len(found_leaks)}**.", ""]
    if errors:
        lines += ["## Errores", ""] + [f"- {e}" for e in errors] + [""]
    if faltan(rows):
        lines += ["## Por debajo del mínimo", ""] + [f"- {x}" for x in faltan(rows)] + [""]

    lines += ["## Por palabra", "",
              "Columnas de test: cuántas veces sale la palabra, y con qué lectura (JUMAN), en la parte `test` de "
              "KWDLC y Wikipedia (la medida aparte de la capa 3). «—»: el corpus no está.", "",
              "| Palabra | Frases por lectura | Dobles | Difíciles | Media/baja | KWDLC test | Wikipedia test |",
              "|---|---|---|---|---|---|---|"]
    for word, classes in WORDS.items():
        word_rows = [row for row in rows if row["palabra"] == word]
        per_reading = " · ".join(f"{cls} {counts[word][cls]}" for cls in classes)
        doubles = " · ".join(f"{cls[7:]} {n}" for cls, n in counts[word].items() if cls.startswith("doble")) or "0"
        hard = sum(row["dificil"] == "sí" for row in word_rows)
        uncertain = sum(row["confianza"] != "alta" for row in word_rows)
        test_cells = []
        for corpus in ("kwdlc", "wikipedia"):
            if corpus not in test_corpus:
                test_cells.append("—")
            else:
                cell = test_corpus[corpus].get(word, Counter())
                joined = ", ".join(f"{reading} {n}" for reading, n in cell.most_common())
                test_cells.append(f"{sum(cell.values())} ({joined})" if cell else "0")
        lines.append(f"| {word} | {per_reading} | {doubles} | {hard} | {uncertain} | {test_cells[0]} | "
                     f"{test_cells[1]} |")
    lines.append("")

    for title, key, values in (("registro", "registro", REGISTROS), ("dificultad", "dificil", ("sí", "no")),
                               ("confianza", "confianza", CONFIANZAS)):
        distribution = Counter(row[key] for row in rows)
        lines += [f"**Por {title}:** " + " · ".join(f"{value} {distribution[value]}" for value in values
                                                    if distribution[value]), ""]

    lines += ["## Fugas", "",
              "Frases de `externo.tsv` iguales tras normalizar, o casi iguales (≥ "
              f"{int(benchmark.SIMILARITY * 100)} % de trigrams compartidos), a una frase de los corpus o de los "
              "textos de las capas 4 y 5 (`banco.Watch`).", "",
              "**Fuentes leídas (frases):** " + (" · ".join(f"{source} {benchmark._n(count)}"
                                                           for source, count in read_counts.items())
                                                 or "ninguna"), ""]
    missing_corpora = [corpus for corpus in ("tanaka", "aozora", "kwdlc", "wikipedia")
                       if corpus not in read_counts]
    if missing_corpora:
        lines += [f"**Sin comprobar (no están):** {', '.join(missing_corpora)}.", ""]
    if found_leaks:
        lines += ["| id | Frase de externo.tsv | Fuente | Parte | Origen | Frase de la fuente | Tipo |",
                  "|---|---|---|---|---|---|---|"]
        for leak_id, external, corpus, part, origin, sentence, kind, similarity in found_leaks:
            lines.append(f"| {leak_id} | {external} | {corpus} | {part} | {origin} | {sentence} | {kind} "
                         f"({similarity:.2f}) |")
        lines.append("")
    else:
        lines += ["Ninguna.", ""]

    lines += ["## Frases", "",
              "Por palabra y lectura; dentro de cada lectura, primero las de confianza baja y media y después las "
              "difíciles. Formato: `id` (registro · difícil · confianza) frase con la palabra marcada — nota.", ""]
    for word, classes in WORDS.items():
        word_rows = [row for row in rows if row["palabra"] == word]
        if not word_rows:
            continue
        lines += [f"### {word}", ""]
        others = sorted({clase(row) for row in word_rows} - set(classes))
        for cls in list(classes) + others:
            group = sorted((row for row in word_rows if clase(row) == cls), key=_doubt_order)
            if not group:
                continue
            lines += [f"**{cls}** ({len(group)})", ""]
            for row in group:
                labels = [row["registro"]] + (["difícil"] if row["dificil"] == "sí" else []) + [row["confianza"]]
                note = f" — {row['nota']}" if row["nota"] else ""
                lines.append(f"- `{row['id']}` ({' · '.join(labels)}) {marcar(row)}{note}")
            lines.append("")
    return "\n".join(lines)


def test_checks_find_typical_errors(tmp_path):
    """Checks catch the typical errors (small data written here)."""
    header = "\t".join(COLUMNAS)
    good = ["e1\t方\t2\t3\tほう\t私の方から電話します。\tdiálogo\tno\talta\t",
            "e2\t一日\t2\t4\tついたち\t4月1日に始まる。\tnoticia\tno\talta\t",
            "e3\t十分\t0\t3\tじゅっぷん|じっぷん\t10分後に出る。\taviso\tsí\tmedia\tcifras",
            "e4\t後\t2\t3\tご|あと\tその後、帰った。\tblog\tsí\tmedia\tdoble"]
    path = tmp_path / "externo.tsv"
    path.write_text("\n".join([header] + good) + "\n", encoding="utf-8")
    rows, errors = read_external(path)
    assert errors == [] and check(rows) == []
    assert [clase(row) for row in rows] == ["ほう", "ついたち", "じゅっぷん|じっぷん", "doble: ご|あと"]
    assert recuento(rows)["方"]["ほう"] == 1 and "方 かた: 0 de 15" in faltan(rows)

    bad = ["e5\t方\t0\t1\tほう\t私の方から電話します。\tdiálogo\tno\talta\t",
           "e6\t方\t2\t3\tホウ\t私の方からまた電話します。\tdiálogo\tno\talta\t",
           "e7\t方\t2\t3\tかたち\t私の方から明日電話します。\tdiálogo\tno\talta\t",
           "e8\t方\t2\t3\tほう\t私の方から、電話します！\tdiálogo\tno\talta\t",
           "e9\t来\t0\t1\tき\t来た。\tblog\tno\talta\t",
           "e1\t方\t2\t3\tほう\t私の方は元気です。\tradio\tquizá\tmucha\t"]
    path.write_text("\n".join([header] + good + bad) + "\n", encoding="utf-8")
    rows, _ = read_external(path)
    text = "\n".join(check(rows))
    for expected in ("e5: frase[0:1]", "e6: lecturas «ホウ» no son hiragana", "e7: lecturas «かたち» no son de",
                     "e8: frase repetida", "e9: palabra «来»", "e1: id repetido", "registro «radio»",
                     "dificil «quizá»", "confianza «mucha»"):
        assert expected in text, expected

    rows, _ = read_external(tmp_path / "externo.tsv")
    corpus = [("tanaka", "", "tanaka:1", "私の方から電話します"),
              ("kwdlc", "train", "w1", "まったく関係のない文です。")]
    found, read_counts = leaks(rows[:1], corpus, {"textos_control_propios.md": ["私の方から電話しますね。"]})
    assert {(leak[0], leak[2], leak[6]) for leak in found} == {("e1", "tanaka", "igual"),
                                                               ("e1", "textos_control_propios.md", "casi igual")}
    assert read_counts["tanaka"] == 1 and read_counts["kwdlc"] == 1
    md = report(rows[:4], [], found, read_counts, {})
    assert "【方】" in md and "Sin comprobar (no están):** aozora, wikipedia" in md


def test_externo_tsv_format_minimums_and_leaks():
    """externo.tsv: format, MINIMUM per reading across the 20 words, and no leaks. Writes the report."""
    rows, errors = read_external()
    errors += check(rows)
    found, read_counts = leaks(rows, benchmark.corpus_sentences(), benchmark.watched_texts())
    REPORT_PATH.write_text(report(rows, errors, found, read_counts, en_test()), encoding="utf-8")
    assert errors == [], f"{len(errors)} errores (ver {REPORT_PATH.name}): {errors[:5]}"
    assert not faltan(rows), f"por debajo del mínimo: {faltan(rows)}"
    assert not found, f"{len(found)} leaks (ver {REPORT_PATH.name})"
