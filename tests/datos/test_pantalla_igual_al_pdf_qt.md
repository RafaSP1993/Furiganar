# Modo página con el Chromium de PySide6 (test_pantalla_igual_al_pdf_qt.py)

- Fecha: 2026-11-30 13:43
- Qt 6.12.0, PySide6 6.12.0, Chromium 140.0.7339.225
- devicePixelRatio de la pantalla: 1.0
- Fuente del editor: "BIZ UDMincho Medium", "BIZ UDMincho", "Yu Mincho", "Noto Serif JP", "Noto Serif CJK JP", "Hiragino Mincho ProN", serif

**Alto del modo página: el nominal, 1009.13 px** (A4 vertical, 15 mm; enfoque B con este alto: todas las páginas iguales)

Ventana de altos con las mismas páginas en los seis textos: de -0.50 a +2.75 px sobre el nominal (probado de −4 a +4 en pasos de 0.25).

### A4 (210 × 297 mm, márgenes de 15 mm): alto útil nominal 1009.13 px, sonda 1007.01 px

| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide | B con el alto real | Plan de reserva |
|---|---|---|---|---|---|---|
| solo párrafos | 7 | 7 | 0 | sí | 7/7 págs., desvío 0 | 7/7 págs., desvío 2 |
| con títulos | 8 | 8 | 0 | sí | 8/8 págs., desvío 4 | 8/8 págs., desvío 1 |
| con furigana | 8 | 8 | 0 | sí | 8/8 págs., desvío 0 | 8/7 págs., desvío 2 |
| párrafos muy largos | 6 | 6 | 0 | sí | 6/6 págs., desvío 0 | 6/6 págs., desvío 1 |
| con salto manual | 11 | 11 | 0 | sí | 11/11 págs., desvío 0 | 11/11 págs., desvío 1 |
| largo (informativo) | 44 | 44 | 0 | sí | 44/44 págs., desvío 0 | 44/44 págs., desvío 11 |

Criterio del enfoque B: CUMPLE. Plan de reserva: HAY DIFERENCIAS. Cálculo del texto largo (44 págs.): 146 ms.

  - solo párrafos (reserva): p3 calc «えた。電車の窓から見える山と川の» pdf «く。今日は朝から天気がよく、公園» (1); p4 calc «海の近くの町に住んでいたころ、毎» pdf «広げて、まだ行ったことのない場所» (1); p5 calc «夕食のあと、家族で小さな音楽会を» pdf «色は、季節ごとに少しずつ変わって» (1)
  - con títulos (reserva): p4 calc «のない場所を探してみた。久しぶり» pdf «かった。今日は朝から天気がよく、» (1); p5 calc «祖母の家の庭には、毎年同じ時期に» pdf «も静かな声で客に話しかける。机の» (1); p6 calc «小さな店の主人は、いつも静かな声» pdf «けの本と冷めたお茶が置いてある。» (1)
  - con títulos (B con el alto de la sonda): p2 calc «ながら手帳に予定を書き込んだ。新» pdf «も読むのがいちばんだ。昼過ぎに短» (1); p3 calc «週末は自転車に乗って、隣の町の市» pdf «を追いかけていた。祖母の家の庭に» (2); p4 calc «海の近くの町に住んでいたころ、毎» pdf «のない場所を探してみた。久しぶり» (2)
  - con furigana (reserva): p5 calc «机の上には、読みかけの本と冷めた» pdf «があり、来月の予定について話し合» (1); p6 calc «は、季節ごとに少しずつ変わってい» pdf «ら手帳に予定を書き込んだ。昼過ぎ» (1); p7 calc «て、隣の町の市場まで行くつもりだ» pdf «散歩に出かけた。駅のホームで、次» (1)
  - párrafos muy largos (reserva): p4 calc «先生から届いた手紙には、春の桜の» pdf «小さな音楽会を開いた。雨の日は家» (1); p5 calc «一つずつともり始める。小さな店の» pdf «る。駅前の図書館で、友達と一緒に» (1); p6 calc «日は家で料理をして、新聞をゆっく» pdf «は、山の木々が赤や黄色に色づく。» (1)
  - con salto manual (reserva): p5 calc «今日は朝から天気がよく、公園まで» pdf «つも静かな声で客に話しかける。夕» (1); p6 calc «客に話しかける。» pdf «祖母の家の庭には、毎年同じ時期に» (1); p11 calc «かける。週末は自転車に乗って、隣» pdf «に会った友達は、少しも変わってい» (1)
  - largo (informativo) (reserva): p2 calc «昼過ぎに短い会議があり、来月の予» pdf «た友達は、少しも変わっていなかっ» (1); p3 calc «祖母の家の庭には、毎年同じ時期に» pdf «とに少しずつ変わっていく。海の近» (2); p4 calc «だ。久しぶりに会った友達は、少し» pdf «変わっていなかった。電車の窓から» (2)
Ventana de altos con las mismas páginas en los seis textos: de -0.25 a +4.00 px sobre el nominal (probado de −4 a +4 en pasos de 0.25).

### A5 (148 × 210 mm, márgenes de 15 mm): alto útil nominal 680.31 px, sonda 679.01 px

| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide | B con el alto real | Plan de reserva |
|---|---|---|---|---|---|---|
| solo párrafos | 15 | 15 | 0 | sí | 15/15 págs., desvío 0 | 15/15 págs., desvío 7 |
| con títulos | 16 | 16 | 0 | sí | 17/16 págs., desvío 3 | 16/16 págs., desvío 6 |
| con furigana | 16 | 16 | 0 | sí | 16/16 págs., desvío 0 | 16/15 págs., desvío 5 |
| párrafos muy largos | 14 | 14 | 0 | sí | 14/14 págs., desvío 0 | 14/14 págs., desvío 0 |
| con salto manual | 22 | 22 | 0 | sí | 22/22 págs., desvío 0 | 22/21 págs., desvío 16 |
| largo (informativo) | 96 | 96 | 0 | sí | 96/96 págs., desvío 0 | 96/95 págs., desvío 20 |

Criterio del enfoque B: CUMPLE. Plan de reserva: HAY DIFERENCIAS. Cálculo del texto largo (96 págs.): 141 ms.

  - solo párrafos (reserva): p4 calc «朝早く起きて浜辺を歩いた。机の上» pdf «けの本と冷めたお茶が置いてある。» (1); p5 calc «さな店の主人は、いつも静かな声で» pdf «る。祖母の家の庭には、毎年同じ時» (1); p6 calc «ら手帳に予定を書き込んだ。駅のホ» pdf «電車を待ちながら手帳に予定を書き» (1)
  - con títulos (reserva): p2 calc «けの本と冷めたお茶が置いてある。» pdf «会った友達は、少しも変わっていな» (1); p3 calc «待ちながら手帳に予定を書き込んだ» pdf «を覚えるには、声に出して何度も読» (1); p4 calc «くつもりだ。» pdf «祖母の家の庭には、毎年同じ時期に» (1)
  - con títulos (B con el alto de la sonda): p4 calc «夜になると、通りの灯りが一つずつ» pdf «くつもりだ。祖母の家の庭には、毎» (2); p5 calc «みた。雨の日は家で料理をして、新» pdf «週末は自転車に乗って、隣の町の市» (2); p6 calc «が光って見えた。週末は自転車に乗» pdf «雨の日は家で料理をして、新聞をゆ» (2)
  - con furigana (reserva): p3 calc «起きて浜辺を歩いた。昼過ぎに短い» pdf «来月の予定について話し合った。今» (1); p4 calc «い花が咲く。電車の窓から見える山» pdf «雨の日は家で料理をして、新聞をゆ» (2); p5 calc «で客に話しかける。先生から届いた» pdf «と川の景色は、季節ごとに少しずつ» (2)
  - con salto manual (reserva): p3 calc «て見えた。小さな店の主人は、いつ» pdf «客に話しかける。長い坂道を上りき» (1); p4 calc «電車の窓から見える山と川の景色は» pdf «一緒に漢字の勉強をした。昼過ぎに» (2); p5 calc «新しい言葉を覚えるには、声に出し» pdf «は、少しも変わっていなかった。新» (3)
  - largo (informativo) (reserva): p3 calc «昼過ぎに短い会議があり、来月の予» pdf «し合った。久しぶりに会った友達は» (1); p4 calc «電車の窓から見える山と川の景色は» pdf «少しずつ変わっていく。夕食のあと» (1); p5 calc «祖母の家の庭には、毎年同じ時期に» pdf «く。小さな店の主人は、いつも静か» (1)
Ventana de altos con las mismas páginas en los seis textos: de -4.00 a +0.75 px sobre el nominal (probado de −4 a +4 en pasos de 0.25).

### B6 JIS (128 × 182 mm, márgenes de 12 mm): alto útil nominal 597.17 px, sonda 597.01 px

| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide | B con el alto real | Plan de reserva |
|---|---|---|---|---|---|---|
| solo párrafos | 19 | 19 | 0 | sí | 19/19 págs., desvío 0 | 19/19 págs., desvío 4 |
| con títulos | 21 | 21 | 0 | sí | 21/21 págs., desvío 0 | 21/21 págs., desvío 5 |
| con furigana | 21 | 21 | 0 | sí | 21/21 págs., desvío 0 | 21/20 págs., desvío 7 |
| párrafos muy largos | 19 | 19 | 0 | sí | 19/19 págs., desvío 0 | 19/19 págs., desvío 0 |
| con salto manual | 27 | 27 | 0 | sí | 27/27 págs., desvío 0 | 27/27 págs., desvío 6 |
| largo (informativo) | 129 | 129 | 0 | sí | 129/129 págs., desvío 0 | 129/127 págs., desvío 29 |

Criterio del enfoque B: CUMPLE. Plan de reserva: HAY DIFERENCIAS. Cálculo del texto largo (129 págs.): 208 ms.

  - solo párrafos (reserva): p3 calc «どもたちは校庭で、日が暮れるまで» pdf «を追いかけていた。夕食のあと、家» (1); p4 calc «があり、来月の予定について話し合» pdf «夕食のあと、家族で小さな音楽会を» (1); p5 calc «机の上には、読みかけの本と冷めた» pdf «置いてある。小さな店の主人は、い» (1)
  - con títulos (reserva): p4 calc «新しい言葉を覚えるには、声に出し» pdf «も読むのがいちばんだ。昼過ぎに短» (1); p5 calc «祖母の家の庭には、毎年同じ時期に» pdf «変わっていなかった。雨の日は家で» (2); p6 calc «の日は家で料理をして、新聞をゆっ» pdf «週末は自転車に乗って、隣の町の市» (2)
  - con furigana (reserva): p6 calc «古い地図を広げて、まだ行ったこと» pdf «場所を探してみた。小さな店の主人» (1); p7 calc «時期に白い花が咲く。古い地図を広» pdf «雨の日は家で料理をして、新聞をゆ» (2); p8 calc «古い地図を広げて、まだ行ったこと» pdf «つも静かな声で客に話しかける。夜» (2)
  - con salto manual (reserva): p2 calc «週末は自転車に乗って、隣の町の市» pdf «行くつもりだ。今日は朝から天気が» (1); p3 calc «先生から届いた手紙には、春の桜の» pdf «いてあった。秋の終わりには、山の» (1); p4 calc «を広げて、まだ行ったことのない場» pdf «してみた。古い地図を広げて、まだ» (1)
  - largo (informativo) (reserva): p8 calc «主人は、いつも静かな声で客に話し» pdf «る。机の上には、読みかけの本と冷» (1); p9 calc «さな店の主人は、いつも静かな声で» pdf «しかける。祖母の家の庭には、毎年» (1); p10 calc «に漢字の勉強をした。駅前の図書館» pdf «達と一緒に漢字の勉強をした。海の» (1)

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
