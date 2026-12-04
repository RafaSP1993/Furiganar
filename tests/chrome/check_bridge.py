"""Check that the editor loads and exposes its bridge: the 61 commands, the fake bridge and the document."""
import sys

from common import Results, html, notices, open_chrome, prepare, visible


def main() -> int:
    from furiganar.schemas import EDITOR_COMMANDS

    res = Results()
    with open_chrome() as page:
        print("== El puente ==")
        missing = page.evaluate("(n) => n.filter((f) => typeof window[f] !== 'function')", list(EDITOR_COMMANDS))
        res.check("las 61 funciones de EditorCommand están en window", not missing, missing)
        res.check("sin Qt, el puente falso", page.evaluate("() => Array.isArray(avisosPuente)"))

        print("\n== El documento ==")
        prepare(page, "<div>私は今日</div><div>元気です。</div>")
        res.check("ponerContenido y htmlDocumento", html(page) == "<div>私は今日</div><div>元気です。</div>", html(page))
        res.check("ponerContenido no avisa de un cambio", notices(page) == [], notices(page))
        page.keyboard.press("End")
        page.keyboard.type("x")
        res.check("write avisa «mod»", notices(page)[-1:][0].startswith("mod:") if notices(page) else False, notices(page))
        res.check("y el título lo dice", page.title().startswith("mod:"), page.title())
        res.check("el texto visible", visible(page).replace("x", "") == "私は今日元気です。", visible(page))
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
