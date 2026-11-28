"""Lo que comparten los tests del banco y del conjunto de control (6i.2, T7; H-15).

No es un test: lo importan `test_conjunto_de_control`, `test_banco_prueba_externa` y
`test_comparacion_mecab_y_modelo`, y `ml/candidatas.leer_textos` lo carga por su ruta (los textos de control tienen
que poder leerse fuera de pytest). Solo importa la biblioteca estándar al cargarse: `furiedit` se importa dentro de
las funciones, así que no necesita MeCab ni Qt para cargarse.

- Textos de control (`tests/datos/textos_control_*.md`): su notación, `leer_parrafo`, `textos`, `defectos`, y cómo se
  compara una lectura con la de la app (`segmentos_app`, `comparar`, `lectura_en`, `furigana_alrededor`).
- `tests/datos/banco/externo.tsv`: su formato y `leer_externo`.
"""
import re
from dataclasses import dataclass
from html import escape, unescape
from pathlib import Path

DATOS = Path(__file__).parent / "datos"
DEFECTOS = DATOS / "textos_control_defectos.tsv"
PRENSA = DATOS / "textos_control_prensa.md"  # no se versiona (derechos de autor)
TEXTOS_PRENSA = {"shuri", "itami", "kataller", "imizu", "takamachi"}  # sus claves: pueden faltar
EXTERNO = DATOS / "banco" / "externo.tsv"

KANJI = "㐀-䶿一-鿿々〆ヶ"
ANOTACION = re.compile(rf"｜([^｜《》]+)《([^《》]*)》|([{KANJI}]+)《([^《》]*)》")
ES_KANJI = re.compile(rf"[{KANJI}]")
LECTURA = re.compile(r"[ぁ-ゖー]+")
SEGMENTO = re.compile(r"<ruby>(.*?)<rt>(.*?)</rt></ruby>|<[^>]*>|[^<]+", re.S)
COLUMNAS = ("id", "palabra", "inicio", "fin", "lecturas", "frase", "registro", "dificil", "confianza", "nota")


@dataclass
class Palabra:
    ini: int
    fin: int
    lecturas: list[str]  # [] = no se evalúa (《?》)


@dataclass
class Parrafo:
    texto: str
    palabras: list[Palabra]


def leer_parrafo(linea: str) -> Parrafo:
    """Separa el texto y sus anotaciones."""
    texto, palabras, pos = "", [], 0
    for m in ANOTACION.finditer(linea):
        base, lectura = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        texto += linea[pos:m.start()]
        lecturas = [] if lectura == "?" else lectura.split("|")
        palabras.append(Palabra(len(texto), len(texto) + len(base), lecturas))
        texto += base
        pos = m.end()
    return Parrafo(texto + linea[pos:], palabras)


def textos() -> dict[str, list[Parrafo]]:
    """Todos los textos de control: {clave: párrafos}."""
    out: dict[str, list[Parrafo]] = {}
    for archivo in sorted(DATOS.glob("textos_control_*.md")):
        clave = None
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            if linea.startswith("## "):
                clave = linea[3:].split(" · ")[0].strip()
                assert clave not in out, f"clave repetida: {clave}"
                out[clave] = []
            elif clave and linea.strip():
                out[clave].append(leer_parrafo(linea))
    return out


def defectos() -> dict[tuple[str, str, int], str]:
    """Fallos conocidos: {(texto, palabra, aparición): nota}."""
    out = {}
    if DEFECTOS.exists():
        for linea in DEFECTOS.read_text(encoding="utf-8").splitlines():
            if linea.strip() and not linea.startswith("#") and not linea.startswith("texto\t"):
                texto, palabra, aparicion, *nota = linea.split("\t")
                out[(texto, palabra, int(aparicion))] = nota[0] if nota else ""
    return out


def segmentos_de_html(html: str):
    """Segmentos (texto, lectura) del HTML que devuelve furiganize_html."""
    from furiedit.readings import Segment

    out = []
    for m in SEGMENTO.finditer(html):
        if m.group(1) is not None:
            out.append(Segment(unescape(m.group(1)), unescape(m.group(2))))
        elif not m.group(0).startswith("<"):
            out.append(Segment(unescape(m.group(0))))
    return out


def segmentos_app(texto: str, usar_modelo: bool = True):
    """Segmentos de un párrafo por el camino de Añadir furigana (como un <div> del documento)."""
    from furiedit.readings import add_furigana
    from furiedit.render import furiganize_html

    analizar = add_furigana if usar_modelo else (lambda t: add_furigana(t, usar_modelo=False))
    segs = segmentos_de_html(furiganize_html(f"<div>{escape(texto, quote=False)}</div>", analizar))
    assert "".join(s.text for s in segs) == texto, "Añadir furigana ha cambiado el texto"
    return segs


def lectura_en(frase: str, ini: int, fin: int, analizar) -> str:
    """Lectura que da el analizador (texto -> segmentos) a frase[ini:fin] ('?' si no se puede aislar).

    (Antes en tests/informe_lecturas.py, quitado en la 6i.1.)"""
    from furiedit.readings import kata_to_hira

    pos, partes = 0, []
    for seg in analizar(frase):
        a, b = pos, pos + len(seg.text)
        pos = b
        if b <= ini or a >= fin:
            continue
        if a < ini or b > fin:  # el segmento sobresale de la palabra
            if seg.ruby is None:  # texto sin lectura: se toma la parte que cae dentro
                partes.append(kata_to_hira(seg.text[max(ini, a) - a: min(fin, b) - a]))
                continue
            return "?(" + seg.text + "=" + seg.ruby + ")"
        partes.append(seg.ruby if seg.ruby else kata_to_hira(seg.text))
    return "".join(partes)


def comparar(texto, palabras, segs):
    """[(ini, fin, esperadas, obtenida)] por palabra; si la app corta distinto, por grupo de palabras seguidas."""
    out, k = [], 0
    while k < len(palabras):
        j = k  # grupo de palabras anotadas sin nada entre ellas
        while j + 1 < len(palabras) and palabras[j + 1].ini == palabras[j].fin:
            j += 1
        grupo = palabras[k:j + 1]
        sueltas = [(w, lectura_en(texto, w.ini, w.fin, lambda _: segs)) for w in grupo]
        if any(o.startswith("?") for _, o in sueltas) and all(w.lecturas for w in grupo):
            # La app pone una lectura sobre varias palabras de la referencia: se compara el grupo entero.
            esperadas = [""]
            for w in grupo:
                esperadas = [a + b for a in esperadas for b in w.lecturas]
            ini, fin = grupo[0].ini, grupo[-1].fin
            out.append((ini, fin, esperadas, lectura_en(texto, ini, fin, lambda _: segs)))
        else:
            # Con un nombre sin referencia (《?》) en el grupo, lo que la app corta distinto no se puede evaluar.
            out += [(w.ini, w.fin, w.lecturas, o) for w, o in sueltas if w.lecturas and not o.startswith("?")]
        k = j + 1
    return out


def furigana_alrededor(segs, ini, fin, margen=6):
    """El furigana de la app alrededor de una palabra: 日本(にほん) 人(にん)."""
    out, pos = [], 0
    for s in segs:
        a, b = pos, pos + len(s.text)
        pos = b
        if b > ini - margen and a < fin + margen:
            out.append(f"{s.text}({s.ruby})" if s.ruby else s.text)
    return " ".join(out)


def leer_externo(ruta: Path = EXTERNO) -> tuple[list[dict], list[str]]:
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
