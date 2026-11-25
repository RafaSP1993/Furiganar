"""Banco de pruebas, capa 3: prueba externa con texto tipo web (RF-11; 6i, tarea 6, parte 3; plan §5.1).

No necesita MeCab. Comprueba `tests/datos/banco/externo.tsv` (frases escritas por Claude, que revisa el usuario;
se versiona) y escribe `tests/datos/banco/informe_externo.md` (no se versiona: si hay fugas, lleva frases de los
corpus). El informe se escribe siempre, antes de las comprobaciones, para que sirva aunque el test falle.

Formato de externo.tsv (UTF-8, tabuladores, una línea de cabecera):

    id  palabra  inicio  fin  lecturas  frase  registro  dificil  confianza  nota

- palabra: la clave del léxico, con el número en kanji (ADR-14); frase[inicio:fin] es la palabra tal como está
  escrita en la frase (puede ser 1日 o 10分).
- lecturas: la lectura del trozo de kanji en hiragana, sin okurigana (行った → おこな); «a|b» si valen las dos.
  Las clases de cada palabra están en PALABRAS; una clase puede ser «じゅっぷん|じっぷん» (variantes de la misma
  lectura). Una fila cuyas lecturas no son una clase pero solo usan lecturas de la palabra es una «doble» (vale
  cualquiera): se cuenta aparte y no entra en el mínimo. OTRAS da lecturas válidas sin clase propia (生物
  いきもの: en casi todos sus contextos vale también せいぶつ, así que solo va en dobles).
- registro: uno de REGISTROS; dificil: sí/no (la lectura minoritaria en un contexto que empuja a la otra);
  confianza: alta/media/baja (de Claude); nota: libre (por qué es difícil o dudosa).

Comprueba: formato, posiciones, lecturas en hiragana y de la palabra, frases repetidas, el mínimo de MINIMO frases
por clase, que estén las 20 palabras, y las fugas: ninguna frase igual o casi igual (banco.Vigilancia, al revés:
aquí las vigiladas son estas frases) en los cuatro corpus ni en los textos de las capas 4 y 5. Los corpus que
falten se saltan y el informe lo dice.

El informe trae los recuentos por palabra, clase, registro, dificultad y confianza; cuántas veces sale cada
palabra, y con qué lectura, en la parte `test` de KWDLC y Wikipedia; las fugas con su frase del corpus; y todas
las frases agrupadas por palabra y lectura, con la palabra marcada y las dudosas primero.

Uso:  pytest tests/test_banco_prueba_externa.py -v     (unos minutos: busca fugas en Aozora entero)
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.append(str(RAIZ / "ml"))
import banco  # noqa: E402
import candidatas as cand  # noqa: E402
import knp  # noqa: E402

EXTERNO = banco.BANCO / "externo.tsv"
INFORME = banco.BANCO / "informe_externo.md"
MINIMO = 15
COLUMNAS = ("id", "palabra", "inicio", "fin", "lecturas", "frase", "registro", "dificil", "confianza", "nota")
REGISTROS = ("noticia", "blog", "foro", "manual", "diálogo", "aviso", "correo", "enciclopedia", "receta")
CONFIANZAS = ("alta", "media", "baja")
# Palabra → clases de lectura (cada clase necesita MINIMO frases). Plan de la parte 3 (ESTADO, 2026-11-22).
PALABRAS = {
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
# Lecturas válidas sin clase propia: solo aparecen en filas «dobles» (no se exige el mínimo).
OTRAS = {"生物": ("いきもの",)}


def _hiragana(s: str) -> bool:
    return bool(s) and all("ぁ" <= c <= "ゖ" or c == "ー" for c in s)


def lecturas_de(palabra: str) -> set[str]:
    return {x for clase in PALABRAS.get(palabra, ()) for x in clase.split("|")} | set(OTRAS.get(palabra, ()))


def leer(ruta: Path = EXTERNO) -> tuple[list[dict], list[str]]:
    """(filas, errores de lectura del archivo). Cada fila es un dict con las COLUMNAS (inicio y fin, enteros)."""
    lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
    errores = []
    if not lineas or tuple(lineas[0].split("\t")) != COLUMNAS:
        return [], [f"cabecera distinta de {COLUMNAS}"]
    filas = []
    for n, ln in enumerate(lineas[1:], 2):
        if not ln.strip():
            continue
        partes = ln.split("\t")
        if len(partes) != len(COLUMNAS):
            errores.append(f"línea {n}: {len(partes)} columnas en vez de {len(COLUMNAS)}")
            continue
        fila = dict(zip(COLUMNAS, partes))
        try:
            fila["inicio"], fila["fin"] = int(fila["inicio"]), int(fila["fin"])
        except ValueError:
            errores.append(f"línea {n} ({fila['id']}): inicio o fin no son números")
            continue
        filas.append(fila)
    return filas, errores


def clase(fila: dict) -> str:
    """La clase de lectura de la fila, o «doble: a|b» si es una fila en la que valen varias lecturas."""
    lec = fila["lecturas"]
    return lec if lec in PALABRAS.get(fila["palabra"], ()) else f"doble: {lec}"


def comprobar(filas: list[dict]) -> list[str]:
    """Errores de formato y de contenido (lista vacía si todo está bien)."""
    errores, ids, normales = [], Counter(f["id"] for f in filas), {}
    for f in filas:
        x = f["id"]
        if ids[x] > 1:
            errores.append(f"{x}: id repetido")
        if f["palabra"] not in PALABRAS:
            errores.append(f"{x}: palabra «{f['palabra']}» fuera de la lista")
            continue
        i, j, frase = f["inicio"], f["fin"], f["frase"]
        if not (0 <= i < j <= len(frase)) or cand.canonico(frase[i:j]) != f["palabra"]:
            errores.append(f"{x}: frase[{i}:{j}] = «{frase[i:j] if 0 <= i < j <= len(frase) else ''}» no es "
                           f"«{f['palabra']}» en «{frase}»")
        lecs = f["lecturas"].split("|")
        if not all(_hiragana(r) for r in lecs):
            errores.append(f"{x}: lecturas «{f['lecturas']}» no son hiragana")
        elif not set(lecs) <= lecturas_de(f["palabra"]):
            errores.append(f"{x}: lecturas «{f['lecturas']}» no son de «{f['palabra']}» {PALABRAS[f['palabra']]}")
        if f["registro"] not in REGISTROS:
            errores.append(f"{x}: registro «{f['registro']}» no está en {REGISTROS}")
        if f["dificil"] not in ("sí", "no"):
            errores.append(f"{x}: dificil «{f['dificil']}» no es sí/no")
        if f["confianza"] not in CONFIANZAS:
            errores.append(f"{x}: confianza «{f['confianza']}» no está en {CONFIANZAS}")
        n = banco.normal(frase)
        if n in normales:
            errores.append(f"{x}: frase repetida (igual que {normales[n]})")
        normales.setdefault(n, x)
    return errores


def recuento(filas: list[dict]) -> dict[str, Counter]:
    """{palabra: Counter(clase)}."""
    out = defaultdict(Counter)
    for f in filas:
        out[f["palabra"]][clase(f)] += 1
    return out


def faltan(filas: list[dict]) -> list[str]:
    """Clases (y palabras) por debajo del mínimo: «方 ほう: 12 de 15»."""
    r = recuento(filas)
    out = []
    for p, clases in PALABRAS.items():
        for c in clases:
            if r[p][c] < MINIMO:
                out.append(f"{p} {c}: {r[p][c]} de {MINIMO}")
    return out


def fugas(filas: list[dict], frases_corpus, vigilados: dict[str, list[str]]):
    """[(id, frase, fuente, parte, origen, frase de la fuente, tipo, parecido)] y Counter de frases leídas por fuente."""
    v = banco.Vigilancia({"externo": [f["frase"] for f in filas]})
    por_frase = {f["frase"]: f["id"] for f in filas}
    out, leidas = [], Counter()
    for corpus, parte, origen, frase in frases_corpus:
        leidas[corpus] += 1
        for k, tipo, parecido in v.buscar(frase):
            ext = v.frases[k][1]
            out.append((por_frase[ext], ext, corpus, parte, origen, frase, tipo, parecido))
    for fuente, frases in vigilados.items():
        leidas[fuente] += len(frases)
        for frase in frases:
            for k, tipo, parecido in v.buscar(frase):
                ext = v.frases[k][1]
                out.append((por_frase[ext], ext, fuente, "", "", frase, tipo, parecido))
    return out, leidas


def en_test(zips=None) -> dict[str, dict[str, Counter]]:
    """{corpus: {palabra: Counter(lectura)}} en la parte test de KWDLC y Wikipedia (se salta el que falta)."""
    zips = zips if zips is not None else knp.ZIPS
    out = {}
    for corpus, ruta in zips.items():
        if not Path(ruta).exists():
            continue
        c = defaultdict(Counter)
        for _, _, _, _, ts, _ in knp.leer(corpus, ruta, partes=("test",)):
            for _, _, t, r, num in ts:
                clave = num + t if num and num + t in PALABRAS else t
                if clave in PALABRAS:
                    c[clave][r] += 1
        out[corpus] = c
    return out


def marcar(f: dict) -> str:
    i, j, s = f["inicio"], f["fin"], f["frase"]
    return f"{s[:i]}【{s[i:j]}】{s[j:]}"


def _orden_duda(f: dict) -> tuple:
    return ({"baja": 0, "media": 1, "alta": 2}.get(f["confianza"], 3), f["dificil"] != "sí", f["id"])


def informe(filas, errores, fugas_halladas, leidas, test_corpus) -> str:
    r = recuento(filas)
    out = ["# Banco de pruebas, capa 3: prueba externa (6i, tarea 6, parte 3)", "",
           "Generado por `tests/test_banco_prueba_externa.py` a partir de `tests/datos/banco/externo.tsv` (frases "
           "escritas por Claude, no copiadas; se versiona). No se versiona este informe. Para la revisión del "
           "usuario y el análisis de Claude.", "",
           f"- Frases: **{len(filas)}**; palabras: {len(r)} de {len(PALABRAS)}; mínimo por lectura: {MINIMO}.",
           f"- Difíciles: {sum(f['dificil'] == 'sí' for f in filas)}; confianza media: "
           f"{sum(f['confianza'] == 'media' for f in filas)}; baja: {sum(f['confianza'] == 'baja' for f in filas)}.",
           f"- Errores de formato o contenido: **{len(errores)}**; lecturas por debajo del mínimo: "
           f"**{len(faltan(filas))}**; fugas: **{len(fugas_halladas)}**.", ""]
    if errores:
        out += ["## Errores", ""] + [f"- {e}" for e in errores] + [""]
    if faltan(filas):
        out += ["## Por debajo del mínimo", ""] + [f"- {x}" for x in faltan(filas)] + [""]

    out += ["## Por palabra", "",
            "Columnas de test: cuántas veces sale la palabra, y con qué lectura (JUMAN), en la parte `test` de "
            "KWDLC y Wikipedia (la medida aparte de la capa 3). «—»: el corpus no está.", "",
            "| Palabra | Frases por lectura | Dobles | Difíciles | Media/baja | KWDLC test | Wikipedia test |",
            "|---|---|---|---|---|---|---|"]
    for p, clases in PALABRAS.items():
        fs = [f for f in filas if f["palabra"] == p]
        por = " · ".join(f"{c} {r[p][c]}" for c in clases)
        dobles = " · ".join(f"{c[7:]} {n}" for c, n in r[p].items() if c.startswith("doble")) or "0"
        dif = sum(f["dificil"] == "sí" for f in fs)
        dud = sum(f["confianza"] != "alta" for f in fs)
        tc = []
        for corpus in ("kwdlc", "wikipedia"):
            if corpus not in test_corpus:
                tc.append("—")
            else:
                c = test_corpus[corpus].get(p, Counter())
                tc.append(f"{sum(c.values())} ({', '.join(f'{x} {n}' for x, n in c.most_common())})" if c else "0")
        out.append(f"| {p} | {por} | {dobles} | {dif} | {dud} | {tc[0]} | {tc[1]} |")
    out.append("")

    for titulo, clave, valores in (("registro", "registro", REGISTROS), ("dificultad", "dificil", ("sí", "no")),
                                   ("confianza", "confianza", CONFIANZAS)):
        c = Counter(f[clave] for f in filas)
        out += [f"**Por {titulo}:** " + " · ".join(f"{v} {c[v]}" for v in valores if c[v]), ""]

    out += ["## Fugas", "",
            "Frases de `externo.tsv` iguales tras normalizar, o casi iguales (≥ "
            f"{int(banco.PARECIDO * 100)} % de trigramas compartidos), a una frase de los corpus o de los textos de las "
            "capas 4 y 5 (`banco.Vigilancia`).", "",
            "**Fuentes leídas (frases):** " + (" · ".join(f"{k} {banco._n(v)}" for k, v in leidas.items())
                                               or "ninguna"), ""]
    faltan_corpus = [c for c in ("tanaka", "aozora", "kwdlc", "wikipedia") if c not in leidas]
    if faltan_corpus:
        out += [f"**Sin comprobar (no están):** {', '.join(faltan_corpus)}.", ""]
    if fugas_halladas:
        out += ["| id | Frase de externo.tsv | Fuente | Parte | Origen | Frase de la fuente | Tipo |",
                "|---|---|---|---|---|---|---|"]
        for x, ext, corpus, parte, origen, frase, tipo, parecido in fugas_halladas:
            out.append(f"| {x} | {ext} | {corpus} | {parte} | {origen} | {frase} | {tipo} ({parecido:.2f}) |")
        out.append("")
    else:
        out += ["Ninguna.", ""]

    out += ["## Frases", "",
            "Por palabra y lectura; dentro de cada lectura, primero las de confianza baja y media y después las "
            "difíciles. Formato: `id` (registro · difícil · confianza) frase con la palabra marcada — nota.", ""]
    for p, clases in PALABRAS.items():
        fs = [f for f in filas if f["palabra"] == p]
        if not fs:
            continue
        out += [f"### {p}", ""]
        otras = sorted({clase(f) for f in fs} - set(clases))
        for c in list(clases) + otras:
            grupo = sorted((f for f in fs if clase(f) == c), key=_orden_duda)
            if not grupo:
                continue
            out += [f"**{c}** ({len(grupo)})", ""]
            for f in grupo:
                marcas = [f["registro"]] + (["difícil"] if f["dificil"] == "sí" else []) + [f["confianza"]]
                nota = f" — {f['nota']}" if f["nota"] else ""
                out.append(f"- `{f['id']}` ({' · '.join(marcas)}) {marcar(f)}{nota}")
            out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- tests


def test_las_comprobaciones_encuentran_los_errores_tipicos(tmp_path):
    """Las comprobaciones encuentran los errores típicos (datos pequeños escritos aquí)."""
    cab = "\t".join(COLUMNAS)
    buenas = ["e1\t方\t2\t3\tほう\t私の方から電話します。\tdiálogo\tno\talta\t",
              "e2\t一日\t2\t4\tついたち\t4月1日に始まる。\tnoticia\tno\talta\t",
              "e3\t十分\t0\t3\tじゅっぷん|じっぷん\t10分後に出る。\taviso\tsí\tmedia\tcifras",
              "e4\t後\t2\t3\tご|あと\tその後、帰った。\tblog\tsí\tmedia\tdoble"]
    ruta = tmp_path / "externo.tsv"
    ruta.write_text("\n".join([cab] + buenas) + "\n", encoding="utf-8")
    filas, errores = leer(ruta)
    assert errores == [] and comprobar(filas) == []
    assert [clase(f) for f in filas] == ["ほう", "ついたち", "じゅっぷん|じっぷん", "doble: ご|あと"]
    assert recuento(filas)["方"]["ほう"] == 1 and "方 かた: 0 de 15" in faltan(filas)

    malas = ["e5\t方\t0\t1\tほう\t私の方から電話します。\tdiálogo\tno\talta\t",      # posición
             "e6\t方\t2\t3\tホウ\t私の方からまた電話します。\tdiálogo\tno\talta\t",     # katakana
             "e7\t方\t2\t3\tかたち\t私の方から明日電話します。\tdiálogo\tno\talta\t",   # lectura ajena
             "e8\t方\t2\t3\tほう\t私の方から、電話します！\tdiálogo\tno\talta\t",       # repetida
             "e9\t来\t0\t1\tき\t来た。\tblog\tno\talta\t",                              # palabra fuera
             "e1\t方\t2\t3\tほう\t私の方は元気です。\tradio\tquizá\tmucha\t"]           # id, registro…
    ruta.write_text("\n".join([cab] + buenas + malas) + "\n", encoding="utf-8")
    filas, _ = leer(ruta)
    texto = "\n".join(comprobar(filas))
    for esperado in ("e5: frase[0:1]", "e6: lecturas «ホウ» no son hiragana", "e7: lecturas «かたち» no son de",
                     "e8: frase repetida", "e9: palabra «来»", "e1: id repetido", "registro «radio»",
                     "dificil «quizá»", "confianza «mucha»"):
        assert esperado in texto, esperado

    # Fugas: igual tras normalizar y casi igual, en un «corpus» y en los textos vigilados.
    filas, _ = leer(tmp_path / "externo.tsv")
    corpus = [("tanaka", "", "tanaka:1", "私の方から電話します"),
              ("kwdlc", "train", "w1", "まったく関係のない文です。")]
    halladas, leidas = fugas(filas[:1], corpus, {"textos_control_propios.md": ["私の方から電話しますね。"]})
    assert {(h[0], h[2], h[6]) for h in halladas} == {("e1", "tanaka", "igual"),
                                                       ("e1", "textos_control_propios.md", "casi igual")}
    assert leidas["tanaka"] == 1 and leidas["kwdlc"] == 1
    md = informe(filas[:4], [], halladas, leidas, {})
    assert "【方】" in md and "Sin comprobar (no están):** aozora, wikipedia" in md


def test_externo_tsv_formato_minimos_y_fugas():
    """externo.tsv: formato, mínimo de MINIMO por lectura en las 20 palabras y ninguna fuga. Escribe el informe."""
    filas, errores = leer()
    errores += comprobar(filas)
    halladas, leidas = fugas(filas, banco.frases_corpus(), banco.textos_vigilados())
    INFORME.write_text(informe(filas, errores, halladas, leidas, en_test()), encoding="utf-8")
    assert errores == [], f"{len(errores)} errores (ver {INFORME.name}): {errores[:5]}"
    assert not faltan(filas), f"por debajo del mínimo: {faltan(filas)}"
    assert not halladas, f"{len(halladas)} fugas (ver {INFORME.name})"
