"""El esquema en Chrome (6i.4, T3): el HTML de hoy entra y sale igual, y cada palabra con furigana se ve con su <rt>.

Uso:  python tests/chrome/prueba_esquema.py [ruta/editor_nuevo.html]
"""
import sys

from comun import Resultados, abrir_chrome, html, preparar, visible

CASOS = [
    "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>",
    "<div>一</div><div><br></div><div>三</div>",
    '<div class="e-titulo1">見出し</div><div class="salto"></div><div>本文</div>',
    "<div><b><ruby>今日<rt>きょう</rt></ruby>は</b>晴れ</div>",
    '<div><mark data-r="r1">赤い</mark>と<span class="tcy">12</span>日</div>',
    "<div><ruby>組<rt>く</rt></ruby><ruby>合<rt>あ</rt></ruby>わせ</div>",
]


def main() -> int:
    res = Resultados()
    with abrir_chrome() as page:
        print("== El HTML de hoy sale igual ==")
        for caso in CASOS:
            preparar(page, caso)
            res.anota(caso[:50], html(page) == caso, html(page))

        print("\n== El <rt> en pantalla ==")
        preparar(page, CASOS[5])
        rts = page.evaluate(
            "() => [...document.querySelectorAll('#editor ruby')].map((r) => r.querySelector('rt')?.textContent)"
        )
        res.anota("cada <ruby> de la pantalla tiene su <rt> dentro", rts == ["く", "あ"], rts)
        editable = page.evaluate("() => document.querySelector('#editor rt').isContentEditable")
        res.anota("el <rt> no es editable", editable is False)
        res.anota("el texto visible no lleva las lecturas", visible(page) == "組合わせ", visible(page))
        alto = page.evaluate(
            "() => { const r = document.querySelector('#editor ruby'), b = r.getBoundingClientRect(),"
            " t = r.querySelector('rt').getBoundingClientRect(); return t.bottom <= b.top + b.height / 2; }"
        )
        res.anota("la lectura va encima de la palabra", alto)
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
