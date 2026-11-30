"""El editor nuevo carga y tiene el puente (6i.4, T2): las 58 funciones, el puente falso y el documento.

Uso:  python tests/chrome/prueba_puente.py [ruta/editor_nuevo.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import sys

from comun import Resultados, abrir_chrome, avisos, html, preparar, visible


def main() -> int:
    from furiedit.schemas import COMANDOS_EDITOR  # después de comun, que pone src/ en sys.path

    res = Resultados()
    with abrir_chrome() as page:
        print("== El puente ==")
        faltan = page.evaluate("(n) => n.filter((f) => typeof window[f] !== 'function')", list(COMANDOS_EDITOR))
        res.anota("las 58 funciones de ComandoEditor están en window", not faltan, faltan)
        res.anota("sin Qt, el puente falso", page.evaluate("() => Array.isArray(avisosPuente)"))

        print("\n== El documento ==")
        preparar(page, "<div>私は今日</div><div>元気です。</div>")
        res.anota("ponerContenido y htmlDocumento", html(page) == "<div>私は今日</div><div>元気です。</div>", html(page))
        res.anota("ponerContenido no avisa de un cambio", avisos(page) == [], avisos(page))
        page.keyboard.press("End")
        page.keyboard.type("x")
        res.anota("escribir avisa «mod»", avisos(page)[-1:][0].startswith("mod:") if avisos(page) else False, avisos(page))
        res.anota("y el título lo dice, como antes", page.title().startswith("mod:"), page.title())
        res.anota("el texto visible", visible(page).replace("x", "") == "私は今日元気です。", visible(page))
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
