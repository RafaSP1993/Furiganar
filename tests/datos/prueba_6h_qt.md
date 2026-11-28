# Fase 6h en la app (2026-11-28 03:33)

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
- OK: pulsar el botón pone el modo página: «Página», hojas en el editor — {'activo': True, 'paginas': 8, 'ms': 23.200000047683716, 'actual': 4}
- OK: se recuerda en QSettings (vista/pagina)
- OK: cambiar de modo no marca el documento como cambiado
- OK: volver a continuo: el documento es el mismo, sin hojas ni reglas
- OK: en vertical: menú y botón desactivados, el editor se ve continuo — {'activo': False, 'paginas': 0, 'ms': 0, 'actual': 0}
- OK: en vertical, la pista del botón lo explica — El modo página solo está en horizontal
- OK: al volver a horizontal: activados y otra vez en modo página — {'activo': True, 'paginas': 8, 'ms': 19.800000071525574, 'actual': 4}

## Pantalla frente al PDF (printToPdf, A4, 15 mm)

| Texto | Hojas en pantalla | Páginas del PDF | Desvío máximo | Coincide | Cálculo |
|---|---|---|---|---|---|
| largo (informativo) | 44 | 44 | 0 | sí | 173 ms |
- OK: largo (informativo): cada línea en la caja de su hoja — 44 hojas, 0 fuera
| con furigana | 8 | 8 | 0 | sí | 46 ms |
- OK: con furigana: cada línea en la caja de su hoja — 8 hojas, 0 fuera
| con salto manual | 11 | 11 | 0 | sí | 24 ms |
- OK: con salto manual: cada línea en la caja de su hoja — 11 hojas, 0 fuera
| con títulos | 8 | 8 | 0 | sí | 23 ms |
- OK: con títulos: cada línea en la caja de su hoja — 8 hojas, 0 fuera
| largo con furigana al 60 % | 45 | 45 | 0 | sí | 174 ms |
- OK: largo con furigana al 60 %: cada línea en la caja de su hoja — 45 hojas, 0 fuera

- OK: las hojas de la pantalla son las páginas del PDF en todos los textos (desvío 0)
- OK: el PDF sale igual con el modo página que sin él — 11 y 11 páginas
- (zoom 100 %: letras de las primeras líneas [3, 34, 18, 34, 34, 34])
- (zoom 90 %: letras de las primeras líneas [3, 34, 18, 34, 34, 34])
- OK: zoom 90 % (90 %): las mismas hojas que al 100 % — 44 y 44 hojas, 0 líneas fuera
- (zoom 130 %: letras de las primeras líneas [3, 34, 18, 34, 34, 34])
- OK: zoom 125 % (130 %): las mismas hojas que al 100 % — 44 y 44 hojas, 0 líneas fuera
- OK: en modo página Qt se queda al 100 % y el editor amplía la vista — 1.0 / 1.3
- OK: en modo continuo el zoom vuelve a ser el de Qt — 1.3
- OK: una letra al principio de la hoja 5: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: una línea más en la hoja 3: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: Intro en la hoja 2: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: deshacer: el cálculo por partes es igual que uno entero y todo cae en su hoja — 44 hojas, 0 líneas fuera
- OK: escribir sí marca el documento como cambiado (como siempre)
- (una letra en la hoja 51: 1 párrafos medidos, 0 veces se olvidó todo; por partes: ancla 0 ms, calcular 10 ms, dibujar 1 ms, vista 6 ms, quitar 0 ms, cursor 0 ms, reglas 0 ms, hojas 0 ms)
- (una línea más en la hoja 50: 1 párrafos medidos, 0 veces se olvidó todo; por partes: ancla 0 ms, calcular 10 ms, dibujar 4 ms, vista 163 ms, quitar 1 ms, cursor 0 ms, reglas 3 ms, hojas 0 ms)

## Tiempos con 133 hojas

- entrar en modo página: 837 ms
- recalcular tras una letra en la hoja 51: 17 ms
- recalcular tras una línea más en la hoja 50: 178 ms
- OK: más de 100 hojas — 133
- OK: RNF-02: recalcular tras una letra: menos de 300 ms
- OK: RNF-02: recalcular cuando se mueven todas las hojas de detrás: menos de 300 ms
- escribir: 5.7 ms por tecla en modo página y 5.1 ms en continuo
- OK: RNF-02: escribir en modo página: menos de 50 ms por tecla — 5.7 ms
- OK: RNF-02: escribir en modo continuo: menos de 50 ms por tecla — 5.1 ms
- OK: RF-41: Formato → Numeración de páginas…
- OK: RF-41: en un documento sin numeración el diálogo abre con la casilla marcada, abajo al centro, 1 2 3 — {'activa': True, 'previa': '1   ·   2   ·   …', 'posicion': 'abajo-centro', 'formato': 'arabe', 'inicio': 1}
- OK: RF-41: Cancelar no cambia nada
- OK: RF-41: la vista previa del diálogo usa las opciones elegidas — —   ·   - 十 / 十二 -   ·   …
- OK: RF-41: Aceptar pone la numeración en los datos del documento — {'activa': True, 'posicion': 'abajo-derecha', 'formato': 'kanji', 'inicio': 9, 'primera': False, 'prefijo': '- ', 'sufijo': ' -', 'total': True}
- OK: RF-41: cambiar la numeración marca el documento como cambiado
- OK: RF-41: cambiar la numeración no toca el texto
- OK: RF-41: las hojas llevan los números de los datos — ['', '- 十 / 八 -', '- 十一 / 八 -'] …
- OK: RF-41: en la posición elegida — numero abajo derecha
- OK: RF-41: se guarda en el archivo (clave numeracion)
- OK: RF-41: un documento nuevo no tiene numeración
- OK: RF-41: al abrirlo, las hojas vuelven a llevar sus números — ['', '- 十 / 八 -', '- 十一 / 八 -'] …
- OK: RF-41: desmarcar la casilla quita los números (y marca el documento como cambiado)

## Números de página: pantalla frente al PDF (RF-41)

| Texto | Numeración | Hojas | Páginas | Primeros números del PDF | Desvío en x |
|---|---|---|---|---|---|
| largo (informativo) | {'activa': True, 'formato': 'kanji', 'inicio': 9, 'primera': False, 'prefijo': '- ', 'sufijo': ' -', 'total': True} | 44 | 44 |  · -十/四十四- · -十一/四十四- | -0.09 mm |
- OK: RF-41: largo (informativo): cada página del PDF lleva el número de su hoja — ['', '-十/四十四-', '-十一/四十四-'] / ['', '-十/四十四-', '-十一/四十四-']
- OK: RF-41: largo (informativo): en el mismo sitio que en pantalla (desvío < 1,5 mm) — -0.09 mm
| con títulos | {'activa': True} | 8 | 8 | 1 · 2 · 3 | +0.35 mm |
- OK: RF-41: con títulos: cada página del PDF lleva el número de su hoja — ['1', '2', '3'] / ['1', '2', '3']
- OK: RF-41: con títulos: en el mismo sitio que en pantalla (desvío < 1,5 mm) — +0.35 mm
| con títulos | {'activa': True, 'posicion': 'arriba-derecha', 'formato': 'ancho', 'total': True} | 8 | 8 | １/８ · ２/８ · ３/８ | +1.06 mm |
- OK: RF-41: con títulos: cada página del PDF lleva el número de su hoja — ['１/８', '２/８', '３/８'] / ['１/８', '２/８', '３/８']
- OK: RF-41: con títulos: en el mismo sitio que en pantalla (desvío < 1,5 mm) — +1.06 mm
| con títulos | {'activa': True, 'posicion': 'abajo-izquierda', 'prefijo': 'p. '} | 8 | 8 | p.1 · p.2 · p.3 | +0.17 mm |
- OK: RF-41: con títulos: cada página del PDF lleva el número de su hoja — ['p.1', 'p.2', 'p.3'] / ['p.1', 'p.2', 'p.3']
- OK: RF-41: con títulos: en el mismo sitio que en pantalla (desvío < 1,5 mm) — +0.17 mm
- OK: RF-42: Editar → Ir a página…, con Ctrl+G — Ctrl+G
- OK: RF-42: en modo continuo no se ve «Página X de Y»
- OK: RF-42: Ctrl+G en modo continuo pasa a modo página y pregunta de 1 a Y — [('Página (de 1 a 44):', 22, 1, 44)]
- OK: RF-42: Ir a página lleva el cursor a la hoja pedida y la barra dice «Página 5 de Y» — Página 5 de 44
- OK: RF-42: Ir a página no marca el documento como cambiado
- OK: RF-42: Ctrl+G pulsado en el editor abre Ir a página — 2 veces
- OK: RF-42: «Página X de Y» sigue al cursor — Página 12 de 44
- OK: RF-42: al cambiar el número de hojas, Y se pone al día — Página 13 de 45
- OK: RF-42: Estadísticas da las páginas A4 del modo página — yle='padding:2px 0 2px 18px' align='right'>71 (1.409 líneas)</td></tr><tr><td>Páginas A4 (modo página)</td><td style='padding:2px 0 2px 18px' align='right'>44</td></tr></table><p style='color:gray'>Sin furigana. 400字詰め: 20 × 20 casillas, cada párrafo en una línea nueva y un carácter por casilla.</p>
- OK: RF-42: fuera del modo página, Estadísticas lo dice en vez de dar un número — ng:2px 0 2px 18px' align='right'>— (activa el modo página)</td></tr></table><p style='color:gray'>Sin furigana. 400字詰め: 20 × 20 casillas, cada párrafo en una línea nueva y un carácter por casilla.</p>
- OK: RF-42: en vertical, Ir a página avisa (el modo página es solo horizontal) — El modo página solo está en horizontal: pasa a horizontal (Ctrl+Alt+V) para ir a una página.
