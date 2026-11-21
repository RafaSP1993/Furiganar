# Fase 6h en la app (2026-11-20 21:09)

- Qt 6.12.0, PySide6 6.12.0, Chromium 140.0.7339.225


## Diagnóstico

- devicePixelRatio 1, zoom de Qt 1.0, ventana 1100 px, letra 20px / 46px, fuente "BIZ UDMincho Medium", "BIZ UDMincho", "Yu Mincho", "Noto Serif JP", "Noto Serif CJK JP", "Hiragino Mincho ProN", serif
- PDF: hoja 594.96 × 840.96 pt; primera letra en x = 43.00 pt; última de la primera línea (26 letras) acaba en x = 550.00 pt; ancho de una letra 14.000 pt; paso medio 19.840 pt (20 px = 15 pt; 180 mm = 510,24 pt)
- Pantalla: ancho de una letra 20.000 px, paso medio 20.000 px, editor 912.000 px
- Método del estudio en esta vista: 7 / 7 páginas, desvío 0; ancho del editor 680.312 px
- Modo página: 7 / 7 páginas, desvío 0; ancho del editor 680.312 px

| # | Pantalla (modo página) | Estudio | PDF |
|---|---|---|---|
| 1 | 34: 昼過ぎに短い…自転車に | 34: 昼過ぎに短い…自転車に | 34: 昼過ぎに短い…自転車に |
| 2 | 19: 乗って、隣の…もりだ。 | 19: 乗って、隣の…もりだ。 | 19: 乗って、隣の…もりだ。 |
| 3 | 34: 夕食のあと、…年同じ時 | 34: 夕食のあと、…年同じ時 | 34: 夕食のあと、…年同じ時 |
| 4 | 34: 期に白い花が…る。週末 | 34: 期に白い花が…る。週末 | 34: 期に白い花が…る。週末 |
| 5 | 34: は自転車に乗…料理をし | 34: は自転車に乗…料理をし | 34: は自転車に乗…料理をし |
| 6 | 19: て、新聞をゆ…ている。 | 19: て、新聞をゆ…ている。 | 19: て、新聞をゆ…ている。 |
| 7 | 33: 長い坂道を上…た手紙に | 33: 長い坂道を上…た手紙に | 33: 長い坂道を上…た手紙に |
| 8 | 15: は、春の桜の…あった。 | 15: は、春の桜の…あった。 | 15: は、春の桜の…あった。 |
| 9 | 34: 久しぶりに会…ら見える | 34: 久しぶりに会…ら見える | 34: 久しぶりに会…ら見える |
| 10 | 24: 山と川の景色…ていく。 | 24: 山と川の景色…ていく。 | 24: 山と川の景色…ていく。 |
| 11 | 34: 電車の窓から…いく。机 | 34: 電車の窓から…いく。机 | 34: 電車の窓から…いく。机 |
| 12 | 34: の上には、読…会議があ | 34: の上には、読…会議があ | 34: の上には、読…会議があ |

- OK: Ver → Modo página, marcable, con Ctrl+Alt+P — Ctrl+Alt+P
- OK: botón de la barra de estado: «Continuo» — Continuo
- OK: pulsar el botón pone el modo página: «Página», hojas en el editor — {'activo': True, 'paginas': 8, 'ms': 19.899999998509884}
- OK: se recuerda en QSettings (vista/pagina)
- OK: cambiar de modo no marca el documento como cambiado
- OK: volver a continuo: el documento es el mismo, sin hojas ni reglas
- OK: en vertical: menú y botón desactivados, el editor se ve continuo — {'activo': False, 'paginas': 0, 'ms': 0}
- OK: en vertical, la pista del botón lo explica — El modo página solo está en horizontal
- OK: al volver a horizontal: activados y otra vez en modo página — {'activo': True, 'paginas': 8, 'ms': 19}

## Pantalla frente al PDF (printToPdf, A4, 15 mm)

| Texto | Hojas en pantalla | Páginas del PDF | Desvío máximo | Coincide | Cálculo |
|---|---|---|---|---|---|
| largo (informativo) | 44 | 44 | 0 | sí | 160 ms |
- OK: largo (informativo): cada línea en la caja de su hoja — 44 hojas, 0 fuera
| con furigana | 8 | 8 | 0 | sí | 45 ms |
- OK: con furigana: cada línea en la caja de su hoja — 8 hojas, 0 fuera
| con salto manual | 11 | 11 | 0 | sí | 24 ms |
- OK: con salto manual: cada línea en la caja de su hoja — 11 hojas, 0 fuera
| con títulos | 8 | 8 | 0 | sí | 22 ms |
- OK: con títulos: cada línea en la caja de su hoja — 8 hojas, 0 fuera
| largo con furigana al 60 % | 45 | 45 | 0 | sí | 173 ms |
- OK: largo con furigana al 60 %: cada línea en la caja de su hoja — 45 hojas, 0 fuera

- OK: las hojas de la pantalla son las páginas del PDF en todos los textos (desvío 0)
- OK: el PDF sale igual con el modo página que sin él — 11 y 11 páginas
- (zoom 100 %: letras de las primeras líneas [3, 34, 18, 34, 34, 34])
- (zoom 90 %: letras de las primeras líneas [3, 34, 18, 34, 34, 34])
- FALLO: zoom 90 % (90 %): las mismas hojas que al 100 % — 44 y 44 hojas, 0 líneas fuera
- (zoom 130 %: letras de las primeras líneas [3, 34, 18, 34, 34, 34])
- FALLO: zoom 125 % (130 %): las mismas hojas que al 100 % — 44 y 44 hojas, 0 líneas fuera
- OK: una letra al principio de la hoja 5: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: una línea más en la hoja 3: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: Intro en la hoja 2: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: deshacer: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: escribir sí marca el documento como cambiado (como siempre)
- (una letra en la hoja 51: 1 párrafos medidos, 0 veces se olvidó todo; por partes: ancla 0 ms, calcular 10 ms, dibujar 1 ms, vista 5 ms, quitar 0 ms, cursor 0 ms, reglas 0 ms, hojas 0 ms)
- (una línea más en la hoja 50: 1 párrafos medidos, 0 veces se olvidó todo; por partes: ancla 0 ms, calcular 10 ms, dibujar 4 ms, vista 162 ms, quitar 1 ms, cursor 0 ms, reglas 3 ms, hojas 0 ms)

## Tiempos con 133 hojas

- entrar en modo página: 879 ms
- recalcular tras una letra en la hoja 51: 16 ms
- recalcular tras una línea más en la hoja 50: 176 ms
- OK: más de 100 hojas — 133
- OK: recalcular tras una letra: menos de 30 ms
- OK: recalcular cuando se mueven todas las hojas de detrás: menos de 200 ms
