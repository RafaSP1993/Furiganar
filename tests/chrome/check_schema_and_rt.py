"""Check the editor HTML roundtrip and the <rt> in Chrome."""
import sys

from common import Results, html, open_chrome, prepare, visible

CASOS = [
    "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>",
    "<div>一</div><div><br></div><div>三</div>",
    '<div class="e-titulo1">見出し</div><div class="salto"></div><div>本文</div>',
    "<div><b><ruby>今日<rt>きょう</rt></ruby>は</b>晴れ</div>",
    '<div><mark data-r="r1">赤い</mark>と<span class="tcy">12</span>日</div>',
    "<div><ruby>組<rt>く</rt></ruby><ruby>合<rt>あ</rt></ruby>わせ</div>",
]


def main() -> int:
    res = Results()
    with open_chrome() as page:
        print("== El HTML generado sale igual ==")
        for case in CASOS:
            prepare(page, case)
            res.check(case[:50], html(page) == case, html(page))

        print("\n== El <rt> en pantalla ==")
        prepare(page, CASOS[5])
        rts = page.evaluate(
            "() => [...document.querySelectorAll('#editor ruby')].map((r) => r.querySelector('rt')?.textContent)"
        )
        res.check("cada <ruby> de la pantalla tiene su <rt> dentro", rts == ["く", "あ"], rts)
        editable = page.evaluate("() => document.querySelector('#editor rt').isContentEditable")
        res.check("el <rt> no es editable", editable is False)
        res.check("el texto visible no lleva las lecturas", visible(page) == "組合わせ", visible(page))
        above = page.evaluate(
            "() => { const r = document.querySelector('#editor ruby'), b = r.getBoundingClientRect(),"
            " t = r.querySelector('rt').getBoundingClientRect(); return t.bottom <= b.top + b.height / 2; }"
        )
        res.check("la lectura va encima de la palabra", above)
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
