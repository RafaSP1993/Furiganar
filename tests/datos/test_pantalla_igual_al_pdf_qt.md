# Modo página con el Chromium de PySide6 (test_pantalla_igual_al_pdf_qt.py)

- Fecha: 2026-11-28 18:19
- Qt 6.12.0, PySide6 6.12.0, Chromium 140.0.7339.225
- devicePixelRatio de la pantalla: 1.0
- Fuente del editor: "BIZ UDMincho Medium", "BIZ UDMincho", "Yu Mincho", "Noto Serif JP", "Noto Serif CJK JP", "Hiragino Mincho ProN", serif

**Alto del modo página: el nominal, 1009.13 px** (A4 vertical, 15 mm; enfoque B con este alto: todas las páginas iguales)

Ventana de altos con las mismas páginas en los seis textos: de -0.50 a +2.75 px sobre el nominal (probado de −4 a +4 en pasos de 0.25).

### A4 (210 × 297 mm, márgenes de 15 mm): alto útil nominal 1009.13 px, sonda 1007.01 px

| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide | B con el alto real | Plan de reserva |
|---|---|---|---|---|---|---|
| solo párrafos | 7 | 7 | 0 | sí | 7/7 págs., desvío 0 | 7/7 págs., desvío 0 |
| con títulos | 8 | 8 | 0 | sí | 8/8 págs., desvío 4 | 8/8 págs., desvío 0 |
| con furigana | 8 | 8 | 0 | sí | 8/8 págs., desvío 0 | 8/8 págs., desvío 0 |
| párrafos muy largos | 6 | 6 | 0 | sí | 6/6 págs., desvío 0 | 6/6 págs., desvío 0 |
| con salto manual | 11 | 11 | 0 | sí | 11/11 págs., desvío 0 | 11/11 págs., desvío 0 |
| largo (informativo) | 44 | 44 | 0 | sí | 44/44 págs., desvío 0 | 44/44 págs., desvío 0 |

Criterio del enfoque B: CUMPLE. Plan de reserva: todas iguales. Cálculo del texto largo (44 págs.): 122 ms.

  - con títulos (B con el alto de la sonda): p2 calc «ながら手帳に予定を書き込んだ。新» pdf «も読むのがいちばんだ。昼過ぎに短» (1); p3 calc «週末は自転車に乗って、隣の町の市» pdf «を追いかけていた。祖母の家の庭に» (2); p4 calc «海の近くの町に住んでいたころ、毎» pdf «のない場所を探してみた。久しぶり» (2)
Ventana de altos con las mismas páginas en los seis textos: de -0.25 a +4.00 px sobre el nominal (probado de −4 a +4 en pasos de 0.25).

### A5 (148 × 210 mm, márgenes de 15 mm): alto útil nominal 680.31 px, sonda 679.01 px

| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide | B con el alto real | Plan de reserva |
|---|---|---|---|---|---|---|
| solo párrafos | 15 | 15 | 0 | sí | 15/15 págs., desvío 0 | 15/15 págs., desvío 0 |
| con títulos | 16 | 16 | 0 | sí | 17/16 págs., desvío 3 | 16/16 págs., desvío 0 |
| con furigana | 16 | 16 | 0 | sí | 16/16 págs., desvío 0 | 16/16 págs., desvío 0 |
| párrafos muy largos | 14 | 14 | 0 | sí | 14/14 págs., desvío 0 | 14/14 págs., desvío 0 |
| con salto manual | 22 | 22 | 0 | sí | 22/22 págs., desvío 0 | 22/22 págs., desvío 0 |
| largo (informativo) | 96 | 96 | 0 | sí | 96/96 págs., desvío 0 | 96/96 págs., desvío 0 |

Criterio del enfoque B: CUMPLE. Plan de reserva: todas iguales. Cálculo del texto largo (96 págs.): 143 ms.

  - con títulos (B con el alto de la sonda): p4 calc «夜になると、通りの灯りが一つずつ» pdf «くつもりだ。祖母の家の庭には、毎» (2); p5 calc «みた。雨の日は家で料理をして、新» pdf «週末は自転車に乗って、隣の町の市» (2); p6 calc «が光って見えた。週末は自転車に乗» pdf «雨の日は家で料理をして、新聞をゆ» (2)
Ventana de altos con las mismas páginas en los seis textos: de -4.00 a +0.75 px sobre el nominal (probado de −4 a +4 en pasos de 0.25).

### B6 JIS (128 × 182 mm, márgenes de 12 mm): alto útil nominal 597.17 px, sonda 597.01 px

| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide | B con el alto real | Plan de reserva |
|---|---|---|---|---|---|---|
| solo párrafos | 19 | 19 | 0 | sí | 19/19 págs., desvío 0 | 19/19 págs., desvío 0 |
| con títulos | 21 | 21 | 0 | sí | 21/21 págs., desvío 0 | 21/21 págs., desvío 0 |
| con furigana | 21 | 21 | 0 | sí | 21/21 págs., desvío 0 | 21/21 págs., desvío 0 |
| párrafos muy largos | 19 | 19 | 0 | sí | 19/19 págs., desvío 0 | 19/19 págs., desvío 0 |
| con salto manual | 27 | 27 | 0 | sí | 27/27 págs., desvío 0 | 27/27 págs., desvío 0 |
| largo (informativo) | 129 | 129 | 0 | sí | 129/129 págs., desvío 0 | 129/129 págs., desvío 0 |

Criterio del enfoque B: CUMPLE. Plan de reserva: todas iguales. Cálculo del texto largo (129 págs.): 149 ms.


## @page y cajas de margen (printToPdf con QPageLayout A4, 15 mm)

- OK: @bottom-center con counter(page) — 1 · 2 · 3 (20 págs.)
- OK: counter(page, cjk-decimal): 一 二 … 一〇 — 一 · 二 · 三 (20 págs.)
- OK: counter(page, japanese-informal): 一 二 … 十 十一 — 一 · 二 · 三 (20 págs.)
- OK: @counter-style de ancho completo: １ ２ ３ — １ · ２ · ３ (20 págs.)
- OK: empezar en N: @page :first { counter-set: page 5 } — 5 · 6 · 7 (20 págs.)
- OK: sin número en la portada: @page :first { … content: none } — ∅ · 2 · 3 (20 págs.)
- OK: prefijo y sufijo: «- 1 -» — -1- · -2- · -3- (20 págs.)
- OK: «1 / N» con counter(pages) — 1/20 · 2/20 · 3/20 (20 págs.)
- OK: arriba al centro (@top-center) — 1 · 2 · 3 (20 págs.)
- OK: abajo a la izquierda (@bottom-left) — 1 · 2 · 3 (20 págs.)
- Márgenes: con QPageLayout de 15 mm salen 20 págs.; añadiendo `@page { margin: 30mm }`, 20 → mandan los de QPageLayout
- `@page { size: 148mm 210mm }` con QPageLayout A4: la página sale de 420 × 595 pt (A4 = 595 × 842, A5 = 420 × 595)
