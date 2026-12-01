"""Lo que comparten las pruebas de Chrome del editor nuevo (6i.4, H-16): no es un test.

Las pruebas viejas (`tests/prueba_*.py`) copiaban `anota`, `preparar`, `html`, `elegir`… en cada archivo. Aquí
están una vez, contra el editor nuevo (`src/furiedit/ui/editor.html`, el build de `frontend/` desde la 6i.4 T11), que expone sus ayudas en
`window.pruebas` con las mismas coordenadas por «letras» (el texto sin las lecturas). Lo del modo página
(textos, medidas y comparación con el PDF) sigue en `tests/paginas_comun.py`: no se duplica.

Uso en una prueba:

    from comun import Resultados, abrir_chrome, preparar, html
    res = Resultados()
    with abrir_chrome() as page:
        preparar(page, "<div>今日</div>")
        res.anota("...", html(page) == "...")
    sys.exit(res.salida())
"""
import contextlib
import pathlib
import sys
from collections.abc import Iterator
from typing import Any

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tests"))

EDITOR = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado
VENTANA: Any = {"width": 1100, "height": 760}


class Resultados:
    """Las comprobaciones de una prueba: `anota` las apunta y `salida` da el código de salida."""

    def __init__(self) -> None:
        self.lista: list[tuple[str, bool]] = []

    def anota(self, nombre: str, ok: bool, detalle: object = "") -> bool:
        self.lista.append((nombre, bool(ok)))
        print(("  OK    " if ok else "  FALLO ") + nombre + (f" — {detalle}" if detalle != "" and not ok else ""))
        return bool(ok)

    def salida(self) -> int:
        fallos = [n for n, ok in self.lista if not ok]
        print(f"\n{len(self.lista) - len(fallos)} de {len(self.lista)} comprobaciones bien.")
        for n in fallos:
            print("  FALLO " + n)
        return 1 if fallos else 0


def url_editor(argv: list[str] | None = None) -> str:
    """El editor que se prueba: el primer argumento, si lo hay, o el editor nuevo."""
    args = sys.argv[1:] if argv is None else argv
    return pathlib.Path(args[0] if args else EDITOR).resolve().as_uri()


@contextlib.contextmanager
def abrir_chrome(url: str | None = None, ventana: Any = None) -> Iterator[Any]:
    """Chrome (Playwright) con el editor cargado; da la página."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        if pathlib.Path(CHROME).exists():
            nav = p.chromium.launch(executable_path=CHROME)
        else:
            nav = p.chromium.launch(channel="chrome")
        try:
            page = nav.new_page(viewport=ventana or VENTANA)

            def consola(m) -> None:
                if m.type == "error":
                    print("  [consola] " + m.text)

            page.on("console", consola)
            page.goto(url or url_editor())
            yield page
        finally:
            nav.close()


def preparar(page, contenido: str, css: str | None = None, tema: str = "claro") -> None:
    """Un documento nuevo, como lo abre Python: contenido, CSS de los datos y tema."""
    if css is None:
        from furiedit.document import DATOS_POR_DEFECTO, css_de_datos

        css = css_de_datos(DATOS_POR_DEFECTO)
    page.evaluate(
        """([html, css, tema]) => {
            ponerContenido(html);
            aplicarCSSDatos(css);
            aplicarTema(tema);
            document.title = "FuriEdit";
            avisosPuente.length = 0;
        }""",
        [contenido, css, tema],
    )
    page.wait_for_timeout(50)


def html(page) -> str:
    """El HTML del documento, como lo guarda Python."""
    return page.evaluate("() => htmlDocumento()")


def visible(page) -> str:
    """El texto que se lee, sin las lecturas."""
    return page.evaluate("() => pruebas.visible()")


def texto(page) -> str:
    """El texto plano que se copia (sin lecturas, con saltos de línea entre párrafos)."""
    return page.evaluate("() => pruebas.textoPlano()")


def elegir(page, ini: int, fin: int) -> None:
    """Selecciona las letras visibles [ini, fin)."""
    page.evaluate("([a, b]) => pruebas.elegir(a, b)", [ini, fin])


def cursor(page, letra: int | None = None):
    """Con `letra`, pone el cursor en esa letra; sin ella, dice en qué letra está (null si hay selección)."""
    if letra is None:
        return page.evaluate("() => pruebas.cursor()")
    page.evaluate("(n) => pruebas.ponerCursor(n)", letra)
    return letra


def deshacer(page, veces: int = 1) -> None:
    for _ in range(veces):
        page.keyboard.press("Control+z")
    page.wait_for_timeout(30)


def estado(page) -> dict:
    """El estado de los botones de formato (formatoSeleccion)."""
    return page.evaluate("() => formatoSeleccion()")


def avisos(page) -> list[str]:
    """Los avisos que habrían ido a Python («mod:1», «furi:2»…)."""
    return page.evaluate("() => [...avisosPuente]")


def caja(page, selector: str, n: int = 0) -> dict:
    """El rectángulo del n-ésimo elemento que cumple el selector, con su centro."""
    return page.evaluate(
        """([sel, n]) => {
            const r = document.querySelectorAll(sel)[n].getBoundingClientRect();
            return {x: r.x + r.width / 2, y: r.y + r.height / 2,
                    top: r.top, bottom: r.bottom, left: r.left, right: r.right};
        }""",
        [selector, n],
    )
