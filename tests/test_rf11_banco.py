"""Banco de pruebas de cinco capas, parte 1: lector de KNP, corpus nuevos y fugas (RF-11; 6i, tarea 6; ADR-15).

No necesita MeCab. Las pruebas pequeñas usan textos en formato KNP escritos aquí y zips hechos en el
momento. Las que leen los corpus reales se saltan si faltan (ml/datos/ no se versiona):

    ml/datos/kwdlc.zip, ml/datos/wikipedia.zip      (id/, knp/ y org/ de cada corpus, ADR-15)
    ml/datos/candidatas_lexico.json.gz              (python ml/candidatas.py, tarea 12)
    ml/datos/examples.utf.gz, aozora_dataset.zip     (para buscar fugas también en Tanaka y Aozora)

`test_rf11_banco_informe_corpus` escribe dos informes en tests/datos/banco/ (no se versionan: llevan
frases de los corpus):

    informe_corpus.md          recuentos por corpus y parte, puntos de decisión, lecturas no vistas en el
                               léxico, fugas y entradas de Wikipedia de las páginas pegadas
    informe_corpus_muestra.md  300 trozos al azar de cada corpus, para revisar las lecturas

Uso:  pytest tests/test_rf11_banco.py -v      (el informe tarda unos minutos: recorre Aozora entero)
"""
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.append(str(RAIZ / "ml"))
import banco  # noqa: E402
import candidatas as cand  # noqa: E402
import knp  # noqa: E402

KNP_EJEMPLO = """# S-ID:doc1-1 JUMAN:6.1 KNP:3.1 MOD:2023/05/21
* 2D
+ 1D
日本 にっぽん/にほん 日本 名詞 6 地名 4 * 0 * 0 NIL
は は は 助詞 9 副助詞 2 * 0 * 0 NIL
* -1D
+ -1D
３ さん ３ 名詞 6 数詞 7 * 0 * 0 NIL
回 かい 回 接尾辞 14 名詞性名詞助数辞 3 * 0 * 0 NIL
一 ひと 一 名詞 6 数詞 7 * 0 * 0 NIL
人 り 人 接尾辞 14 名詞性名詞助数辞 3 * 0 * 0 NIL
\\  \\  \\  特殊 1 空白 6 * 0 * 0 NIL
何 なに 何 名詞 6 数詞 7 * 0 * 0 NIL
を を を 助詞 9 格助詞 1 * 0 * 0 NIL
取り扱った とりあつかった 取り扱う 動詞 2 * 0 子音動詞ワ行 12 タ形 10 NIL
。 。 。 特殊 1 句点 1 * 0 * 0 NIL
EOS
# S-ID:doc1-2 JUMAN:6.1 KNP:3.1
* -1D
+ -1D
表 おもて 表 名詞 6 普通名詞 1 * 0 * 0 NIL
が が が 助詞 9 格助詞 1 * 0 * 0 NIL
出た でた 出る 動詞 2 * 0 母音動詞 1 タ形 10 NIL
EOS
"""


def _zip_corpus(ruta: Path, corpus: str, docs: dict[str, tuple[str, str, str]]) -> Path:
    """Zip como los del usuario (Compress-Archive: nombres con «\\»). docs: {doc: (parte, knp, org)}."""
    with zipfile.ZipFile(ruta, "w") as z:
        for parte, archivo in knp.PARTES[corpus].items():
            ids = "\n".join(d for d, (p, _, _) in docs.items() if p == parte)
            z.writestr(archivo.replace("/", "\\"), ids + "\n")
        for doc, (_, texto, org) in docs.items():
            z.writestr(f"knp\\x\\{doc}.knp", texto)
            z.writestr(f"org\\x\\{doc}.org", org)
    return ruta


# ---------------------------------------------------------------- lector de KNP


def test_rf11_knp_frases_y_morfemas():
    frases = list(knp.frases(KNP_EJEMPLO))
    assert [sid for sid, _ in frases] == ["doc1-1", "doc1-2"]
    ms = frases[0][1]
    assert ms[0] == ("日本", "にっぽん/にほん", "名詞", "地名")
    assert ms[6] == (" ", " ", "特殊", "空白")  # el espacio de medio ancho («\\ »)
    frase, _, _ = knp.trozos(ms)
    assert frase == "日本は３回一人 何を取り扱った。"


def test_rf11_knp_trozos_y_convenciones():
    frase, trozos, mal = knp.trozos(list(knp.frases(KNP_EJEMPLO))[0][1])
    assert mal == 0
    vistos = [(frase[i:j], t, r, num) for i, j, t, r, num in trozos]
    assert vistos == [
        ("日本", "日本", "にっぽん/にほん", ""),  # dos lecturas válidas
        ("回", "回", "かい", "三"),  # el número (３) no es un trozo: va delante del contador, en kanji
        ("人", "人", "り", "一"),  # 一 + 人 = ひと + り: candidatas.construir los une (ADR-14)
        ("何", "何", "なに", ""),  # 何 no es un número aunque JUMAN lo marque como 数詞
        ("取", "取", "と", ""),  # okurigana y kana en medio, como en Tanaka
        ("扱", "扱", "あつか", ""),
    ]
    frase, trozos, _ = knp.trozos(list(knp.frases(KNP_EJEMPLO))[1][1])
    assert [(t, r) for _, _, t, r, _ in trozos] == [("表", "おもて"), ("出", "で")]


def test_rf11_knp_numero_y_contador_se_unen_como_en_aozora():
    # Con los datos de la tarea 12 (一人 = ひとり), 一 + 人 (ひと + り) se une en 一人/ひとり.
    _, trozos, _ = knp.trozos(list(knp.frases(KNP_EJEMPLO))[0][1])
    crudas = {"tanaka": cand.Counter({("一人", "ひとり", ""): 5}), "aozora": cand.Counter()}
    crudas["aozora"].update((t, r, num) for _, _, t, r, num in trozos if "/" not in r)
    lexico, mapa = cand.construir(crudas)
    assert mapa[("人", "り", "一")] == ("一人", "ひとり", 1)
    assert lexico["一人"]["ひとり"] == [5, 1]


def test_rf11_knp_particion_y_zip(tmp_path):
    org = "# S-ID:doc1-1\n日本は３回一人 何を取り扱った。\n# S-ID:doc1-2\n表が出た\n"
    ruta = _zip_corpus(tmp_path / "k.zip", "kwdlc", {"doc1": ("test", KNP_EJEMPLO, org),
                                                    "doc2": ("train", KNP_EJEMPLO.replace("doc1", "doc2"), org)})
    assert knp.particion("kwdlc", ruta) == {"doc1": "test", "doc2": "train"}
    filas = list(knp.leer("kwdlc", ruta))
    assert [(p, d, s) for p, d, s, *_ in filas] == [("test", "doc1", "doc1-1"), ("test", "doc1", "doc1-2"),
                                                     ("train", "doc2", "doc2-1"), ("train", "doc2", "doc2-2")]
    assert [x[0] for x in knp.leer("kwdlc", ruta, partes=("train",))] == ["train", "train"]
    assert list(knp.leer_org("kwdlc", ruta))[1] == ("test", "doc1", "表が出た")


# ---------------------------------------------------------------- textos vigilados y fugas


def test_rf11_banco_parrafos_de_furiedit(tmp_path):
    html = ('<html><head><script id="furiedit-datos">{"a": "<div>no</div>"}</script></head><body>'
            '<div id="editor"><div>天気は<ruby>晴<rt>は</rt></ruby>れ。明日も</div><div><b>雨</b>です</div>'
            '<div><br></div></div><div>fuera</div></body></html>')
    ruta = tmp_path / "pegado_web_9.html"
    ruta.write_text(html, encoding="utf-8")
    assert banco.parrafos_html(ruta) == ["天気は晴れ。明日も", "雨です"]
    assert banco.partir_frases("天気は晴れ。明日も") == ["天気は晴れ。", "明日も"]


def test_rf11_banco_textos_vigilados():
    vigilados = banco.textos_vigilados()
    assert "textos_control_propios.md" in vigilados and "lecturas_contexto.tsv" in vigilados
    assert len(vigilados["lecturas_contexto.tsv"]) == 28
    assert all("《" not in f for fs in vigilados.values() for f in fs)  # sin la notación del furigana


def test_rf11_banco_fugas_iguales_y_casi_iguales():
    vigilados = {"control": ["今日は天気がとてもいいので、公園まで散歩に行きました。", "短い。"]}
    corpus = [("aozora", "", "a/b", "今日は天気がとてもいいので公園まで散歩に行きました"),  # sin signos: igual
              ("tanaka", "", "tanaka:1", "今日は天気がとてもいいので、公園まで散歩に行った。"),  # casi igual
              ("kwdlc", "train", "w1", "明日は雨が降るので、家で本を読みます。")]  # nada
    halladas = banco.fugas(vigilados, corpus)
    assert [(h[2], h[6]) for h in halladas] == [("aozora", "igual"), ("tanaka", "casi igual")]
    assert halladas[1][7] >= banco.PARECIDO


# ---------------------------------------------------------------- corpus reales: informe de la parte 1

_FALTA = [r for r in (*knp.ZIPS.values(), cand.LEXICO) if not r.exists()]


@pytest.mark.datos
@pytest.mark.skipif(bool(_FALTA), reason=f"faltan {', '.join(r.name for r in _FALTA)} en ml/datos/")
def test_rf11_banco_informe_corpus():
    lexico = cand.cargar_lexico(cand.LEXICO)
    resultados = {c: banco.recuentos(c, lexico) for c in knp.ZIPS}
    for corpus, (por_parte, _) in resultados.items():
        assert set(por_parte) == {"train", "dev", "test"}, corpus
        for parte, c in por_parte.items():
            assert c["trozos de kanji"] > 0
            # Casi todos los morfemas con kanji se alinean con su lectura.
            assert c["morfemas con kanji sin alinear"] < 0.01 * c["trozos de kanji"], (corpus, parte)
    # Las dos particiones oficiales no se solapan.
    assert sum(len(set(knp.particion(c))) for c in knp.ZIPS) == sum(
        len(knp.particion(c)) for c in knp.ZIPS)

    vigilados = banco.textos_vigilados()
    halladas = banco.fugas(vigilados, banco.frases_corpus())
    entradas = banco.entradas_wikipedia()
    muestras = {c: banco.muestra(c) for c in knp.ZIPS}
    assert all(len(m) == banco.POR_CORPUS for m in muestras.values())

    banco.BANCO.mkdir(parents=True, exist_ok=True)
    (banco.BANCO / "informe_corpus.md").write_text(
        banco.informe_corpus(lexico, resultados, halladas, entradas, vigilados), encoding="utf-8")
    (banco.BANCO / "informe_corpus_muestra.md").write_text(banco.muestra_md(muestras), encoding="utf-8")


# ---------------------------------------------------------------- parte 2: partición congelada


def test_rf11_banco_grupos_casi_iguales():
    frases = {"t:1": "今日は雨が降るでしょう。", "t:2": "今日は雨が降るでしょうか。", "t:3": "明日は晴れるでしょう。",
              "t:4": "私は3時に来ました。", "t:5": "私は5時に来ました。", "t:6": "彼は本を読んでいる。"}
    g = banco.grupos_casi_iguales(frases)
    assert g["t:1"] == g["t:2"] == "t:1"  # casi iguales
    assert g["t:4"] == g["t:5"] == "t:4"  # iguales con las cifras cambiadas por #
    assert len({g["t:1"], g["t:3"], g["t:4"], g["t:6"]}) == 4


def test_rf11_banco_repartir():
    tamanos = {f"g{k}": 1 + k % 3 for k in range(1000)}
    r = banco.repartir(tamanos)
    assert r == banco.repartir(dict(reversed(list(tamanos.items()))))  # no depende del orden de entrada
    frases = {p: sum(tamanos[g] for g, (q, _) in r.items() if q == p) for p in ("train", "dev", "test")}
    total = sum(tamanos.values())
    assert abs(frases["train"] / total - 0.6) < 0.01 and abs(frases["test"] / total - 0.2) < 0.01
    assert {pl for p, pl in r.values() if p == "test"} == {""}
    assert {pl for p, pl in r.values() if p != "test"} == {"0", "1", "2", "3", "4"}


def test_rf11_banco_particion_pequena(tmp_path):
    import gzip as _gzip
    tanaka = tmp_path / "examples.utf.gz"
    lineas = []
    for k, (frase, b) in enumerate([("彼は字が下手だ。", "彼(かれ) は 字(じ) が 下手(へた) だ"),
                                     ("方の人が来た。", "方(かた) の 人(ひと) が 来る(くる){来た}"),
                                     ("方の人が来た！", "方(かた) の 人(ひと) が 来る(くる){来た}")]):
        lineas += [f"A: {frase}\tx#ID={k}", f"B: {b}"]
    with _gzip.open(tanaka, "wt", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    org_fuga = "# S-ID:d2-1\n電車は空いていた。\n"
    org = "# S-ID:d1-1\n日本は３回一人 何を取り扱った。\n"
    zips = {"kwdlc": _zip_corpus(tmp_path / "k.zip", "kwdlc", {
        "d1": ("train", KNP_EJEMPLO, org), "d2": ("dev", KNP_EJEMPLO.replace("doc1", "d2"), org_fuga),
        "d3": ("test", KNP_EJEMPLO.replace("doc1", "d3"), org_fuga)})}
    vigilados = {"control": ["彼は字が下手だ。", "電車は空いていた。"]}
    filas, fugas_, resumen = banco.construir_particion(vigilados, {}, tanaka=tanaka, aozora=None, zips=zips)
    por_unidad = {(c, u): (g, p, pl) for c, u, g, p, pl in filas}
    assert por_unidad[("tanaka", "tanaka:1")][1] == "excluido"  # fuga
    assert por_unidad[("tanaka", "tanaka:2")][0] == por_unidad[("tanaka", "tanaka:3")][0]  # casi iguales, juntas
    assert por_unidad[("tanaka", "tanaka:2")][1] == por_unidad[("tanaka", "tanaka:3")][1]
    assert por_unidad[("kwdlc", "d1")][1] == "train"
    assert por_unidad[("kwdlc", "d2")][1] == "excluido"  # fuga en dev: fuera
    assert por_unidad[("kwdlc", "d3")] == ("d3", "test", "")  # fuga en test: se queda
    assert fugas_ == [("tanaka", "tanaka:1", "彼は字が下手だ。")]
    banco.guardar_particion(filas, fugas_, tmp_path / "p.tsv.gz", tmp_path / "f.tsv")
    assert banco.cargar_particion(tmp_path / "p.tsv.gz") == filas
    assert banco.cargar_fugas(tmp_path / "f.tsv") == fugas_


_FALTA_PARTICION = _FALTA + [r for r in (cand.TANAKA, cand.AOZORA, banco.PARTICION, banco.FUGAS) if not r.exists()]


@pytest.mark.datos
@pytest.mark.skipif(bool(_FALTA_PARTICION),
                    reason=f"faltan {', '.join(r.name for r in _FALTA_PARTICION)}")
def test_rf11_banco_particion_congelada():
    """La partición congelada sale igual con los mismos datos, y cumple sus reglas. Escribe informe_particion.md."""
    filas, fugas_, resumen = banco.construir_particion(banco.textos_vigilados(), cand.cargar_lexico(cand.LEXICO))
    congelada, fugas_congeladas = banco.cargar_particion(), banco.cargar_fugas()
    iguales = filas == congelada and fugas_ == fugas_congeladas
    # Reglas: un grupo nunca está en dos partes; la partición oficial se respeta; pliegues solo en train y dev.
    partes_grupo = {}
    for corpus, u, g, parte, pliegue in congelada:
        assert partes_grupo.setdefault((corpus, g), parte) == parte, (corpus, g)
        assert (pliegue == "") == (parte in ("test", "excluido")), (corpus, u)
    for corpus in knp.ZIPS:
        oficial = knp.particion(corpus)
        for c, u, _, parte, _ in congelada:
            if c == corpus:
                assert parte in (oficial[u], "excluido")
                assert not (parte == "excluido" and oficial[u] == "test")
    (banco.BANCO / "informe_particion.md").write_text(
        "# Banco de pruebas, parte 2: comprobación de la partición congelada\n\n"
        f"- Rehecha con los datos de este equipo: **{'idéntica' if iguales else 'DISTINTA'}** a la congelada "
        f"({len(filas)} unidades, {len(fugas_)} fugas).\n"
        "- Reglas: un grupo en una sola parte, partición oficial de KWDLC y Wikipedia respetada, pliegues solo en "
        "train y dev: **bien**.\n\n" + banco.leeme(resumen, fugas_, {}, {}).split("## Recuentos", 1)[1].join(
            ["## Recuentos (rehechos)", ""]), encoding="utf-8")
    assert iguales, "la partición rehecha no es la congelada: ¿han cambiado los datos? (sha256 en LEEME.md)"
