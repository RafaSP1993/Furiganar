"""Shared by the editor's Chrome tests: this is not a test."""
import contextlib
import pathlib
import sys
from collections.abc import Iterator
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

EDITOR = ROOT / "src/furiganar/ui/editor.html"
CHROME = "/usr/bin/google-chrome"
WINDOW: Any = {"width": 1100, "height": 760}


class Results:
    """Checks of one test: `check` records them and `output` returns the exit code."""

    def __init__(self) -> None:
        self.checks: list[tuple[str, bool]] = []
        self.omitted: list[str] = []

    def check(self, name: str, ok: bool, detalle: object = "") -> bool:
        self.checks.append((name, bool(ok)))
        print(("  OK    " if ok else "  FALLO ") + name + (f" — {detalle}" if detalle != "" and not ok else ""))
        return bool(ok)

    def omit(self, name: str) -> None:
        """A check that cannot run here (a missing optional tool is not an OK)."""
        self.omitted.append(name)
        print("  OMITIDO " + name)

    def output(self) -> int:
        failures = [n for n, ok in self.checks if not ok]
        print(f"\n{len(self.checks) - len(failures)} de {len(self.checks)} comprobaciones bien; "
              f"{len(self.omitted)} omitidas.")
        for n in failures:
            print("  FALLO " + n)
        for n in self.omitted:
            print("  OMITIDO " + n)
        return 1 if failures else 0


def has_pypdf() -> bool:
    """Whether the optional PDF checks can run: pypdf is not a declared dependency (A-05)."""
    try:
        import pypdf  # noqa: F401
    except ImportError:
        return False
    return True


def url_editor(argv: list[str] | None = None) -> str:
    """Return the editor under test: the first argument if given, else the editor."""
    args = sys.argv[1:] if argv is None else argv
    return pathlib.Path(args[0] if args else EDITOR).resolve().as_uri()


@contextlib.contextmanager
def open_chrome(url: str | None = None, viewport: Any = None) -> Iterator[Any]:
    """Open Chrome (Playwright) with the editor loaded and yield its page."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        if pathlib.Path(CHROME).exists():
            browser = p.chromium.launch(executable_path=CHROME)
        else:
            browser = p.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(viewport=viewport or WINDOW)

            def on_console(m) -> None:
                if m.type == "error":
                    print("  [consola] " + m.text)

            page.on("console", on_console)
            page.goto(url or url_editor())
            yield page
        finally:
            browser.close()


def prepare(page, contenido: str, css: str | None = None, tema: str = "claro") -> None:
    """Load a fresh document the way Python opens it: content, data CSS and theme."""
    if css is None:
        from furiganar.document import DEFAULT_DATA, data_css

        css = data_css(DEFAULT_DATA)
    page.evaluate(
        """([html, css, tema]) => {
            ponerContenido(html);
            aplicarCSSDatos(css);
            aplicarTema(tema);
            document.title = "Furiganar";
            avisosPuente.length = 0;
        }""",
        [contenido, css, tema],
    )
    page.wait_for_timeout(50)


def html(page) -> str:
    """Return the document HTML as Python saves it."""
    return page.evaluate("() => htmlDocumento()")


def visible(page) -> str:
    """Return the readable text, without the readings."""
    return page.evaluate("() => pruebas.visible()")


def text(page) -> str:
    """Return the plain text that gets copied (no readings, line breaks between paragraphs)."""
    return page.evaluate("() => pruebas.textoPlano()")


def choose(page, ini: int, fin: int) -> None:
    """Select the visible letters ``[ini, fin)``."""
    page.evaluate("([a, b]) => pruebas.elegir(a, b)", [ini, fin])


def cursor(page, letra: int | None = None):
    """With `letra`, put the cursor on that letter; without it, report the current letter (null if there is a selection)."""
    if letra is None:
        return page.evaluate("() => pruebas.cursor()")
    page.evaluate("(n) => pruebas.ponerCursor(n)", letra)
    return letra


def undo(page, veces: int = 1) -> None:
    """Press Ctrl+Z `veces` times."""
    for _ in range(veces):
        page.keyboard.press("Control+z")
    page.wait_for_timeout(30)


def state(page) -> dict:
    """Return the state of the format buttons (formatoSeleccion)."""
    return page.evaluate("() => formatoSeleccion()")


def notices(page) -> list[str]:
    """Return the notices that would have gone to Python ("mod:1", "furi:2"…)."""
    return page.evaluate("() => [...avisosPuente]")


def box(page, selector: str, n: int = 0) -> dict:
    """Return the rectangle of the n-th element matching the selector, with its centre."""
    return page.evaluate(
        """([sel, n]) => {
            const r = document.querySelectorAll(sel)[n].getBoundingClientRect();
            return {x: r.x + r.width / 2, y: r.y + r.height / 2,
                    top: r.top, bottom: r.bottom, left: r.left, right: r.right};
        }""",
        [selector, n],
    )
