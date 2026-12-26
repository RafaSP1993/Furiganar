"""UI texts in Spanish, English, and Japanese."""

from typing import Final

from furiganar.log import get_logger

log = get_logger(__name__)

LANGUAGES: Final[tuple[str, ...]] = ("es", "en", "ja")
DEFAULT_LANGUAGE: Final[str] = "es"

_TABLE: Final[dict[str, tuple[str, str, str]]] = {
    "menu.ver.idioma": ("Idioma", "Language", "言語"),
    "idioma.es": ("Español", "Español", "Español"),
    "idioma.en": ("English", "English", "English"),
    "idioma.ja": ("日本語", "日本語", "日本語"),
    "recuento.caracter": ("{n} carácter", "{n} character", "{n}文字"),
    "recuento.caracteres": ("{n} caracteres", "{n} characters", "{n}文字"),
    "recuento.seleccion": ("{sel} de {total} caracteres", "{sel} of {total} characters", "{total}文字中{sel}文字"),
    "recuento.seleccion_uno": ("{sel} de {total} carácter", "{sel} of {total} character", "{total}文字中{sel}文字"),
    "estado.sin_guardar": ("Sin guardar", "Not saved", "未保存"),
    "estado.guardado": ("Guardado", "Saved", "保存済み"),
    "estado.pagina_x_de_y": ("Página {x} de {y}", "Page {x} of {y}", "{x} / {y} ページ"),
    "titulo.sin_titulo": ("Sin título", "Untitled", "無題"),
    "interruptor.auto_si": ("Furigana auto ✓", "Auto furigana ✓", "自動ふりがな ✓"),
    "interruptor.auto_no": ("Furigana auto ✗", "Auto furigana ✗", "自動ふりがな ✗"),
    "interruptor.mostrar_si": ("Mostrar furigana ✓", "Show furigana ✓", "ふりがな表示 ✓"),
    "interruptor.mostrar_no": ("Mostrar furigana ✗", "Show furigana ✗", "ふりがな表示 ✗"),
    "interruptor.vertical": ("Vertical", "Vertical", "縦書き"),
    "interruptor.horizontal": ("Horizontal", "Horizontal", "横書き"),
    "interruptor.pagina": ("Página", "Page", "ページ"),
    "interruptor.continuo": ("Continuo", "Continuous", "連続"),
    "pista.recuento": (
        "Caracteres del texto, sin furigana, espacios ni saltos de línea (con selección: los de la selección y los "
        "del documento). Pulsa para ver las estadísticas.",
        "Characters in the text, without furigana, spaces or line breaks (with a selection: those of the selection "
        "and of the document). Click to see the statistics.",
        "本文の文字数（ふりがな・空白・改行を除く。選択中は選択範囲と文書全体）。クリックで文字カウントを表示します。",
    ),
    "pista.pagina": (
        "Hoja del cursor y número de hojas. Pulsa para ir a otra página (Ctrl+G).",
        "Page of the cursor and number of pages. Click to go to another page (Ctrl+G).",
        "カーソルのあるページと総ページ数。クリックで別のページへ移動します（Ctrl+G）。",
    ),
    "pista.interruptor_auto": (
        "Poner furigana al confirmar con el IME (menú Furigana)",
        "Add furigana when confirming with the IME (Furigana menu)",
        "IMEで確定したときにふりがなを付けます（ふりがなメニュー）",
    ),
    "pista.interruptor_mostrar": (
        "Mostrar u ocultar las lecturas (Ctrl+Mayús+H)",
        "Show or hide the readings (Ctrl+Shift+H)",
        "読みの表示・非表示（Ctrl+Shift+H）",
    ),
    "pista.interruptor_vertical": (
        "Cambiar entre texto horizontal y vertical (Ctrl+Alt+V)",
        "Switch between horizontal and vertical text (Ctrl+Alt+V)",
        "横書きと縦書きを切り替えます（Ctrl+Alt+V）",
    ),
    "pista.interruptor_pagina": (
        "Cambiar entre modo página (hojas A4 con su número) y continuo (Ctrl+Alt+P)",
        "Switch between page mode (numbered A4 sheets) and continuous (Ctrl+Alt+P)",
        "ページモード（番号付きのA4用紙）と連続表示を切り替えます（Ctrl+Alt+P）",
    ),
    "pista.pagina_solo_horizontal": (
        "El modo página solo está en horizontal",
        "Page mode is only available for horizontal text",
        "ページモードは横書きでのみ使えます",
    ),
    "menu.archivo": ("&Archivo", "&File", "ファイル(&F)"),
    "menu.editar": ("&Editar", "&Edit", "編集(&E)"),
    "menu.furigana": ("&Furigana", "F&urigana", "ふりがな(&U)"),
    "menu.insertar": ("&Insertar", "&Insert", "挿入(&I)"),
    "menu.formato": ("F&ormato", "F&ormat", "書式(&O)"),
    "menu.traducir": ("&Traducir", "&Translate", "翻訳(&T)"),
    "menu.ver": ("&Ver", "&View", "表示(&V)"),
    "menu.ayuda": ("A&yuda", "&Help", "ヘルプ(&H)"),
    "menu.abrir_reciente": ("Abrir &reciente", "Open &Recent", "最近使ったファイル(&R)"),
    "menu.exportar": ("&Exportar", "&Export", "エクスポート(&E)"),
    "menu.numeros_en_circulo": ("&Números en círculo", "&Circled Numbers", "丸数字(&N)"),
    "menu.flechas_y_figuras": ("&Flechas y figuras", "&Arrows and Shapes", "矢印と図形(&F)"),
    "menu.espaciado": ("Espaciado entre &caracteres", "&Character Spacing", "文字間隔(&C)"),
    "menu.tipo_de_caracter": ("Tipo &de carácter", "Character &Type", "文字種変換(&D)"),
    "menu.tamano_furigana": ("Tamaño del &furigana", "&Furigana Size", "ふりがなのサイズ(&F)"),
    "menu.tema": ("&Tema", "&Theme", "テーマ(&T)"),
    "accion.nuevo": ("&Nuevo", "&New", "新規作成(&N)"),
    "accion.abrir": ("&Abrir…", "&Open…", "開く(&O)…"),
    "accion.guardar": ("&Guardar", "&Save", "上書き保存(&S)"),
    "accion.guardar_como": ("Guardar &como…", "Save &As…", "名前を付けて保存(&A)…"),
    "accion.import_text": ("&Importar texto…", "&Import Text…", "テキストのインポート(&I)…"),
    "pista.import_text": (
        "Abre un .txt (UTF-8 o Shift-JIS) como documento nuevo, sin furigana",
        "Opens a .txt file (UTF-8 or Shift-JIS) as a new document, without furigana",
        ".txt（UTF-8またはShift-JIS）をふりがななしの新しい文書として開きます",
    ),
    "accion.exportar_html": ("&HTML…", "&HTML…", "&HTML…"),
    "accion.exportar_pdf": ("&PDF…", "&PDF…", "&PDF…"),
    "accion.exportar_texto": (
        "&Texto plano (sin furigana)…",
        "Plain &Text (without furigana)…",
        "テキスト（ふりがななし）(&T)…",
    ),
    "accion.deshacer": ("&Deshacer", "&Undo", "元に戻す(&U)"),
    "accion.rehacer": ("&Rehacer", "&Redo", "やり直し(&R)"),
    "accion.cortar": ("Cor&tar", "Cu&t", "切り取り(&T)"),
    "accion.copiar": ("&Copiar", "&Copy", "コピー(&C)"),
    "accion.pegar": ("&Pegar", "&Paste", "貼り付け(&P)"),
    "accion.seleccionar_todo": ("Seleccionar &todo", "Select &All", "すべて選択(&A)"),
    "accion.buscar": ("&Buscar…", "&Find…", "検索(&F)…"),
    "accion.reemplazar": ("R&eemplazar…", "R&eplace…", "置換(&E)…"),
    "accion.go_to_page": ("&Ir a página…", "&Go to Page…", "ページへ移動(&G)…"),
    "accion.anadir_furigana": ("&Añadir furigana", "&Add Furigana", "ふりがなを付ける(&A)"),
    "accion.editar_lectura": ("&Editar lectura…", "&Edit Reading…", "読みの編集(&E)…"),
    "accion.furigana_manual": ("Furigana &manual…", "&Manual Furigana…", "手動でふりがなを付ける(&M)…"),
    "accion.remove_furigana": ("&Quitar furigana", "&Remove Furigana", "ふりがなを外す(&Q)"),
    "accion.mostrar_furigana": ("Mostrar &furigana", "Show &Furigana", "ふりがなを表示(&F)"),
    "accion.furigana_auto": (
        "Furigana auto&mático al escribir",
        "Auto&matic Furigana While Typing",
        "入力時に自動でふりがな(&M)",
    ),
    "accion.enlace": ("&Enlace…\tCtrl+K", "&Link…\tCtrl+K", "リンク(&L)…\tCtrl+K"),
    "pista.enlace": (
        "Insertar o editar un enlace (Ctrl+K); Ctrl+clic sobre él lo abre en el navegador",
        "Insert or edit a link (Ctrl+K); Ctrl+click on it opens it in the browser",
        "リンクの挿入・編集（Ctrl+K）。リンクを Ctrl+クリックするとブラウザーで開きます",
    ),
    "accion.quitar_enlace": ("&Quitar enlace", "&Remove Link", "リンクの削除(&R)"),
    "pista.quitar_enlace": (
        "Quita el enlace de la selección o el del cursor; el texto se queda",
        "Removes the link from the selection or the one at the cursor; the text stays",
        "選択範囲またはカーソル位置のリンクを削除します（文字は残ります）",
    ),
    "dialogo.enlace.titulo": ("Insertar enlace", "Insert Link", "リンクの挿入"),
    "dialogo.enlace.titulo_editar": ("Editar enlace", "Edit Link", "リンクの編集"),
    "dialogo.enlace.texto": ("Texto:", "Text:", "表示する文字列:"),
    "dialogo.enlace.direccion": ("Dirección:", "Address:", "アドレス:"),
    "dialogo.enlace.pista": (
        "Una página web (https://…) o un correo (mailto:…). Ctrl+clic sobre el enlace lo abre.",
        "A web page (https://…) or an email address (mailto:…). Ctrl+click on the link opens it.",
        "Webページ（https://…）またはメール（mailto:…）。リンクを Ctrl+クリックすると開きます。",
    ),
    "dialogo.enlace.no_valida": (
        "Dirección no válida: solo http://, https:// o mailto:, sin espacios.",
        "Invalid address: only http://, https:// or mailto:, with no spaces.",
        "無効なアドレスです。http://、https://、mailto: のみ使えます（空白なし）。",
    ),
    "aviso.sin_enlace": (
        "No hay ningún enlace en la selección ni junto al cursor.",
        "There is no link in the selection or next to the cursor.",
        "選択範囲にもカーソル位置にもリンクがありません。",
    ),
    "aviso.enlace_no_valido": (
        "Esa dirección no es válida: solo se usan enlaces http, https y mailto.",
        "That address is not valid: only http, https and mailto links are used.",
        "そのアドレスは無効です。http、https、mailto のリンクのみ使えます。",
    ),
    "atajos.ctrl_k": ("Ctrl+K", "Ctrl+K", "Ctrl+K"),
    "atajos.enlace": ("Insertar → Enlace", "Insert → Link", "挿入 → リンク"),
    "atajos.ctrl_clic": ("Ctrl+clic", "Ctrl+click", "Ctrl+クリック"),
    "atajos.abrir_enlace": (
        "Abrir el enlace en el navegador", "Open the link in the browser", "リンクをブラウザーで開く"
    ),
    "accion.imagen": ("&Imagen…", "&Image…", "画像(&I)…"),
    "pista.imagen": (
        "Insertar una imagen desde un archivo (PNG, JPEG, GIF o WebP); también se puede pegar",
        "Insert an image from a file (PNG, JPEG, GIF or WebP); you can also paste one",
        "ファイルから画像を挿入します（PNG、JPEG、GIF、WebP）。貼り付けもできます",
    ),
    "accion.propiedades_imagen": ("&Propiedades de la imagen…", "Image &Properties…", "画像のプロパティ(&P)…"),
    "pista.propiedades_imagen": (
        "Ancho, alineación y texto alternativo de la imagen seleccionada (también con doble clic en ella)",
        "Width, alignment and alternative text of the selected image (also with a double click on it)",
        "選択した画像の幅・配置・代替テキスト（画像をダブルクリックしても開きます）",
    ),
    "dialogo.imagen.abrir": ("Insertar imagen", "Insert Image", "画像の挿入"),
    "archivo.filtro_imagenes": (
        "Imágenes (*.png *.jpg *.jpeg *.gif *.webp)",
        "Images (*.png *.jpg *.jpeg *.gif *.webp)",
        "画像 (*.png *.jpg *.jpeg *.gif *.webp)",
    ),
    "dialogo.imagen.titulo": ("Propiedades de la imagen", "Image Properties", "画像のプロパティ"),
    "dialogo.imagen.ancho": ("Ancho:", "Width:", "幅:"),
    "dialogo.imagen.alineacion": ("Alineación:", "Alignment:", "配置:"),
    "dialogo.imagen.alt": ("Texto alternativo:", "Alternative text:", "代替テキスト:"),
    "dialogo.imagen.pista": (
        "El ancho es el % de la línea. El texto alternativo es lo que lee un lector de pantalla si la imagen no se ve.",
        "The width is the % of the line. The alternative text is what a screen reader reads if the image is not seen.",
        "幅は行に対する割合です。代替テキストは、画像が見えないときにスクリーンリーダーが読み上げる文字列です。",
    ),
    "dialogo.imagen.izquierda": ("Izquierda", "Left", "左"),
    "dialogo.imagen.centro": ("Centro", "Center", "中央"),
    "dialogo.imagen.derecha": ("Derecha", "Right", "右"),
    "dialogo.imagen.izquierda.vertical": ("Arriba", "Top", "上"),
    "dialogo.imagen.derecha.vertical": ("Abajo", "Bottom", "下"),
    "aviso.sin_imagen": (
        "Selecciona una imagen (un clic sobre ella).",
        "Select an image (click on it).",
        "画像を選択してください（画像をクリック）。",
    ),
    "aviso.sin_imagen_portapapeles": (
        "No hay ninguna imagen en el portapapeles.",
        "There is no image on the clipboard.",
        "クリップボードに画像がありません。",
    ),
    "aviso.imagen_pesada": (
        "La imagen ocupa {mb} MB: el documento pesará más.",
        "The image takes {mb} MB: the document will be larger.",
        "画像のサイズは {mb} MB です。文書が大きくなります。",
    ),
    "atajos.propiedades_imagen": (
        "Propiedades de la imagen (sobre una imagen)",
        "Image properties (on an image)",
        "画像のプロパティ（画像の上で）",
    ),
    "aviso.imagen_en_tabla": (
        "No se puede poner una imagen dentro de una tabla.",
        "An image cannot go inside a table.",
        "表の中には画像を挿入できません。",
    ),
    "accion.tabla": ("&Tabla…", "&Table…", "表(&T)…"),
    "pista.tabla": (
        "Insertar una tabla de filas y columnas (Tab pasa a la celda siguiente)",
        "Insert a table of rows and columns (Tab moves to the next cell)",
        "行と列の表を挿入します（Tab で次のセルへ移動）",
    ),
    "menu.editar_tabla": ("&Editar tabla", "&Edit Table", "表の編集(&E)"),
    "pista.editar_tabla": (
        "Insertar o borrar filas y columnas de la tabla del cursor, o borrar la tabla",
        "Insert or delete rows and columns of the table at the cursor, or delete the table",
        "カーソルのある表の行・列を挿入・削除するか、表を削除します",
    ),
    "accion.tabla.fila-antes": ("Insertar fila &antes", "Insert Row &Before", "前に行を挿入(&B)"),
    "accion.tabla.fila-despues": ("Insertar fila &después", "Insert Row &After", "後に行を挿入(&A)"),
    "accion.tabla.columna-antes": ("Insertar &columna antes", "Insert &Column Before", "前に列を挿入(&C)"),
    "accion.tabla.columna-despues": ("Insertar c&olumna después", "Insert C&olumn After", "後に列を挿入(&O)"),
    "accion.tabla.borrar-fila": ("Borrar &fila", "Delete &Row", "行を削除(&R)"),
    "accion.tabla.borrar-columna": ("Borrar co&lumna", "Delete Co&lumn", "列を削除(&L)"),
    "accion.tabla.borrar-tabla": ("Borrar &tabla", "Delete &Table", "表を削除(&T)"),
    "dialogo.tabla.titulo": ("Insertar tabla", "Insert Table", "表の挿入"),
    "dialogo.tabla.filas": ("Filas:", "Rows:", "行数:"),
    "dialogo.tabla.columnas": ("Columnas:", "Columns:", "列数:"),
    "aviso.tabla_en_tabla": (
        "No se puede poner una tabla dentro de otra tabla.",
        "A table cannot go inside another table.",
        "表の中には表を挿入できません。",
    ),
    "aviso.sin_tabla": (
        "Pon el cursor en una tabla.",
        "Put the cursor in a table.",
        "表の中にカーソルを置いてください。",
    ),
    "aviso.tabla_no_valida": (
        "Una tabla tiene de 1 a {filas} filas y de 1 a {columnas} columnas.",
        "A table has 1 to {filas} rows and 1 to {columnas} columns.",
        "表の行数は1〜{filas}、列数は1〜{columnas}です。",
    ),
    "aviso.tabla_columnas_max": (
        "Una tabla tiene como mucho {columnas} columnas.",
        "A table has at most {columnas} columns.",
        "表の列数は{columnas}までです。",
    ),
    "atajos.tab": ("Tab", "Tab", "Tab"),
    "atajos.celda_siguiente": (
        "Celda siguiente en una tabla (en la última, añade una fila)",
        "Next cell in a table (in the last one, adds a row)",
        "表の次のセル（最後のセルでは行を追加）",
    ),
    "atajos.mayus_tab": ("Mayús+Tab", "Shift+Tab", "Shift+Tab"),
    "atajos.celda_anterior": ("Celda anterior en una tabla", "Previous cell in a table", "表の前のセル"),
    "accion.salto_de_pagina": ("Salto de &página\tCtrl+Intro", "Page &Break\tCtrl+Enter", "改ページ(&P)\tCtrl+Enter"),
    "pista.salto_de_pagina": (
        "La hoja acaba aquí en el PDF (y en el modo página)",
        "The page ends here in the PDF (and in page mode)",
        "PDF（とページモード）でここでページが終わります",
    ),
    "simbolo.comillas": ("Comillas (かぎかっこ)", "Quotation marks (かぎかっこ)", "かぎかっこ"),
    "simbolo.comillas_dobles": (
        "Comillas dobles (二重かぎかっこ)",
        "Double quotation marks (二重かぎかっこ)",
        "二重かぎかっこ",
    ),
    "simbolo.parentesis": ("Paréntesis (丸かっこ)", "Parentheses (丸かっこ)", "丸かっこ"),
    "simbolo.corchetes": ("Corchetes (隅付きかっこ)", "Lenticular brackets (隅付きかっこ)", "隅付きかっこ"),
    "simbolo.corchetes_concha": (
        "Corchetes de concha (亀甲かっこ)",
        "Tortoise shell brackets (亀甲かっこ)",
        "亀甲かっこ",
    ),
    "simbolo.raya_ondulada": ("Raya ondulada (波ダッシュ)", "Wave dash (波ダッシュ)", "波ダッシュ"),
    "simbolo.puntos": ("Puntos suspensivos (三点リーダー)", "Ellipsis (三点リーダー)", "三点リーダー"),
    "simbolo.puntos_dobles": ("Puntos suspensivos dobles (……)", "Double ellipsis (……)", "二倍三点リーダー（……）"),
    "simbolo.punto_medio": ("Punto medio (中黒)", "Middle dot (中黒)", "中黒"),
    "simbolo.nota": ("Nota (米印)", "Reference mark (米印)", "米印"),
    "simbolo.cero": ("Cero (漢数字のゼロ)", "Zero (漢数字のゼロ)", "漢数字のゼロ"),
    "simbolo.repeticion": ("Repetición de kanji (踊り字)", "Kanji repetition mark (踊り字)", "踊り字"),
    "simbolo.idem": ("Ídem (同じく記号)", "Ditto mark (同じく記号)", "同じく記号"),
    "simbolo.codigo_postal": ("Código postal (郵便記号)", "Postal mark (郵便記号)", "郵便記号"),
    "formato.negrita": ("&Negrita", "&Bold", "太字(&B)"),
    "formato.subrayado": ("&Subrayado", "&Underline", "下線(&U)"),
    "formato.bouten": ("&Puntos de énfasis (傍点)", "&Emphasis Dots (傍点)", "傍点(&P)"),
    "formato.tachado": ("&Tachado", "S&trikethrough", "取り消し線(&T)"),
    "formato.negrita.letra": ("N", "B", "太"),
    "formato.subrayado.letra": ("S", "U", "下"),
    "formato.bouten.letra": ("P", "E", "傍"),
    "formato.tachado.letra": ("T", "S", "消"),
    "formato.negrita.teclas": ("Ctrl+B", "Ctrl+B", "Ctrl+B"),
    "formato.subrayado.teclas": ("Ctrl+U", "Ctrl+U", "Ctrl+U"),
    "formato.bouten.teclas": ("Ctrl+Mayús+P", "Ctrl+Shift+P", "Ctrl+Shift+P"),
    "formato.tachado.teclas": ("Ctrl+Mayús+X", "Ctrl+Shift+X", "Ctrl+Shift+X"),
    "pista.formato": ("{nombre} ({teclas})", "{nombre} ({teclas})", "{nombre}（{teclas}）"),
    "espaciado.estrecho": ("&Estrecho (−0,05 em)", "&Narrow (−0.05 em)", "狭い（−0.05 em）(&N)"),
    "espaciado.normal": ("&Normal", "N&ormal", "標準(&O)"),
    "espaciado.ancho": ("&Ancho (+0,1 em)", "&Wide (+0.1 em)", "広い（+0.1 em）(&W)"),
    "espaciado.mas_ancho": ("&Más ancho (+0,25 em)", "W&ider (+0.25 em)", "より広い（+0.25 em）(&I)"),
    "espaciado.muy_ancho": ("Muy anc&ho (+0,5 em)", "&Very Wide (+0.5 em)", "とても広い（+0.5 em）(&V)"),
    "tipo.hiragana": ("&Hiragana (ひらがな)", "&Hiragana (ひらがな)", "ひらがな(&H)"),
    "tipo.katakana": ("&Katakana (カタカナ)", "&Katakana (カタカナ)", "カタカナ(&K)"),
    "tipo.completo": ("Ancho &completo (全角)", "&Full Width (全角)", "全角(&F)"),
    "tipo.medio": ("&Medio ancho (半角)", "H&alf Width (半角)", "半角(&A)"),
    "pista.tipo_de_caracter": (
        "Convierte la selección; las palabras con furigana no se tocan",
        "Converts the selection; words with furigana are left as they are",
        "選択範囲を変換します。ふりがなの付いた語は変換しません",
    ),
    "menu.alineacion": ("&Alineación", "&Alignment", "配置(&A)"),
    "accion.alinear.izquierda": ("&Izquierda\tCtrl+L", "Align &Left\tCtrl+L", "左揃え(&L)\tCtrl+L"),
    "accion.alinear.centro": ("&Centro\tCtrl+E", "&Center\tCtrl+E", "中央揃え(&E)\tCtrl+E"),
    "accion.alinear.derecha": ("&Derecha\tCtrl+R", "Align &Right\tCtrl+R", "右揃え(&R)\tCtrl+R"),
    "accion.alinear.justificado": ("&Justificado\tCtrl+J", "&Justify\tCtrl+J", "両端揃え(&J)\tCtrl+J"),
    "accion.alinear.izquierda.vertical": ("&Arriba\tCtrl+L", "Align &Top\tCtrl+L", "上揃え(&L)\tCtrl+L"),
    "accion.alinear.derecha.vertical": ("A&bajo\tCtrl+R", "Align &Bottom\tCtrl+R", "下揃え(&R)\tCtrl+R"),
    "menu.sangria": ("&Sangría", "&Indentation", "インデント(&I)"),
    "accion.aumentar_sangria": ("&Aumentar sangría", "&Increase Indent", "インデントを増やす(&I)"),
    "accion.reducir_sangria": ("&Reducir sangría", "&Decrease Indent", "インデントを減らす(&D)"),
    "accion.primera_linea": (
        "Sangría de &primera línea (字下げ)", "&First-Line Indent (字下げ)", "字下げ(&F)",
    ),
    "pista.aumentar_sangria": (
        "Aumentar sangría (1 em más, hasta 10)",
        "Increase indent (1 em more, up to 10)",
        "インデントを増やす（1字ずつ、最大10字）",
    ),
    "pista.reducir_sangria": (
        "Reducir sangría (1 em menos)", "Decrease indent (1 em less)", "インデントを減らす（1字ずつ）",
    ),
    "pista.primera_linea": (
        "Sangría de primera línea (字下げ) de 1 em", "First-line indent (字下げ) of 1 em", "段落の1行目を1字下げる",
    ),
    "menu.interlineado": ("&Interlineado", "&Line Spacing", "行間(&L)"),
    "accion.interlineado_estilo": ("&El del estilo", "&From the Style", "スタイルの行間(&S)"),
    "pista.interlineado": (
        "Interlineado (nunca menos del que necesita el furigana)",
        "Line spacing (never less than furigana needs)",
        "行間（ふりがなに必要な間隔より狭くはなりません）",
    ),
    "menu.vinetas": ("&Viñetas", "&Bullets", "箇条書き(&B)"),
    "menu.lista_numerada": ("Nu&meración", "&Numbering", "段落番号(&N)"),
    "accion.lista.disco": ("&Punto •", "&Bullet •", "黒丸 •(&B)"),
    "accion.lista.punto": ("Punto &medio ・", "&Middle Dot ・", "中黒 ・(&M)"),
    "accion.lista.cifras": ("1. 2. 3. (&1)", "1. 2. 3. (&1)", "1. 2. 3. (&1)"),
    "accion.lista.circulo": ("① ② ③ (&2)", "① ② ③ (&2)", "① ② ③ (&2)"),
    "accion.lista.kanji": ("一、二、三、 (&3)", "一、二、三、 (&3)", "一、二、三、 (&3)"),
    "accion.lista.ninguna": ("&Ninguna", "&None", "なし(&N)"),
    "pista.vinetas": (
        "Viñetas (pulsa otra vez para quitarlas; Intro en un elemento vacío sale de la lista)",
        "Bullets (click again to remove them; Enter on an empty item leaves the list)",
        "箇条書き（もう一度押すと解除。空の項目で Enter を押すと箇条書きを終了）",
    ),
    "pista.lista_numerada": (
        "Numeración (pulsa otra vez para quitarla; un párrafo sin numerar la reinicia)",
        "Numbering (click again to remove it; a paragraph without a number restarts it)",
        "段落番号（もう一度押すと解除。番号のない段落で振り直し）",
    ),
    "menu.borde": ("&Borde", "Bo&rder", "罫線(&R)"),
    "accion.borde.caja": ("&Recuadro", "&Box", "囲み罫線(&B)"),
    "accion.borde.abajo": ("Línea &inferior", "Bottom &Line", "下罫線(&L)"),
    "accion.borde.ninguno": ("&Sin borde", "&No Border", "罫線なし(&N)"),
    "pista.borde": (
        "Borde del párrafo (los párrafos seguidos con el mismo borde comparten el recuadro)",
        "Paragraph border (paragraphs in a row with the same border share one box)",
        "段落の罫線（同じ罫線の段落が続くと一つの囲みになります）",
    ),
    "menu.sombreado": ("S&ombreado", "S&hading", "網かけ(&H)"),
    "accion.sombreado.ninguno": ("&Sin sombreado", "&No Shading", "網かけなし(&N)"),
    "pista.sombreado": (
        "Sombreado del párrafo, con un color de los resaltados",
        "Paragraph shading, with one of the highlight colors",
        "段落の網かけ（蛍光ペンの色を使います）",
    ),
    "accion.horizontal_digits": ("Cifras en &horizontal (縦中横)", "&Horizontal Digits (縦中横)", "縦中横(&H)"),
    "pista.horizontal_digits": (
        "De 2 a 4 cifras en una sola casilla del texto vertical",
        "2 to 4 digits in a single cell of vertical text",
        "縦書きで2〜4桁の数字を1文字分に収めます",
    ),
    "accion.tamano_furigana": ("{pct} %", "{pct}%", "{pct}%"),
    "accion.tamano_furigana_normal": ("{pct} % (normal)", "{pct}% (normal)", "{pct}%（標準）"),
    "accion.numeracion": ("&Numeración de páginas…", "Page &Numbers…", "ページ番号(&N)…"),
    "pista.numeracion": (
        "Número de página en cada hoja del modo página y del PDF",
        "Page number on each sheet in page mode and in the PDF",
        "ページモードとPDFの各ページにページ番号を付けます",
    ),
    "accion.remove_highlight": ("Quitar &resaltado", "Remove &Highlight", "蛍光ペンを解除(&R)"),
    "accion.editar_resaltados": ("&Editar resaltados…", "&Edit Highlights…", "蛍光ペンの編集(&E)…"),
    "accion.remove_color": ("Quitar co&lor del texto", "Remove Text Co&lor", "文字色を解除(&L)"),
    "accion.editar_colores": ("Editar c&olores del texto…", "Edit Text C&olors…", "文字色の編集(&O)…"),
    "accion.estilos": ("&Estilos…", "&Styles…", "スタイル(&S)…"),
    "accion.actualizar_estilo": (
        "&Actualizar estilo según la selección",
        "&Update Style to Match Selection",
        "選択範囲に合わせてスタイルを更新(&A)",
    ),
    "accion.remove_format": (
        "&Quitar formato\tCtrl+Espacio",
        "Clear &Formatting\tCtrl+Space",
        "書式のクリア(&Q)\tCtrl+Space",
    ),
    "tema.sistema": ("Según el &sistema", "&System Default", "システムの設定(&S)"),
    "tema.claro": ("&Claro", "&Light", "ライト(&L)"),
    "tema.sepia": ("S&epia", "S&epia", "セピア(&E)"),
    "tema.oscuro": ("&Oscuro", "&Dark", "ダーク(&D)"),
    "accion.acercar": ("&Acercar", "Zoom &In", "拡大(&I)"),
    "accion.alejar": ("A&lejar", "Zoom &Out", "縮小(&O)"),
    "accion.zoom_normal": ("&Zoom normal", "&Reset Zoom", "100%に戻す(&Z)"),
    "accion.texto_vertical": ("Texto &vertical", "&Vertical Text", "縦書き(&V)"),
    "accion.modo_pagina": ("Modo &página", "&Page Mode", "ページモード(&P)"),
    "accion.modo_concentracion": ("Modo &concentración", "&Focus Mode", "集中モード(&C)"),
    "accion.marcas": (
        "Mostrar &marcas de formato\tCtrl+Mayús+8",
        "Show Formatting &Marks\tCtrl+Shift+8",
        "編集記号の表示(&M)\tCtrl+Shift+8",
    ),
    "accion.statistics": ("E&stadísticas…", "&Statistics…", "文字カウント(&S)…"),
    "accion.analisis": ("Análisis &gramatical", "&Grammar Analysis", "品詞の色分け(&G)"),
    "pista.analisis": (
        "Colorear las palabras por categoría (Ctrl+Mayús+G)",
        "Color the words by part of speech (Ctrl+Shift+G)",
        "単語を品詞ごとに色分けします（Ctrl+Shift+G）",
    ),
    "accion.navegacion": ("Panel de &navegación", "&Navigation Pane", "ナビゲーション ウィンドウ(&N)"),
    "pista.navegacion": (
        "Los títulos del documento (Título 1 y Título 2): pulsa uno para ir a él",
        "The headings of the document (Heading 1 and Heading 2): click one to go to it",
        "文書の見出し（見出し1と見出し2）。クリックするとその位置へ移動します",
    ),
    "accion.traducir.es": ("Traducir al &español", "Translate to &Spanish", "スペイン語に翻訳(&S)"),
    "accion.traducir.en": ("Traducir al &inglés", "Translate to &English", "英語に翻訳(&E)"),
    "pista.traducir": (
        "Traducir los párrafos seleccionados o, sin selección, todo el documento. Sin conexión",
        "Translate the selected paragraphs or, without a selection, the whole document. Offline",
        "選択した段落（選択がなければ文書全体）を翻訳します。オフラインで動作します",
    ),
    "accion.panel_traduccion": ("&Panel de traducción", "Translation &Pane", "翻訳ウィンドウ(&P)"),
    "pista.panel_traduccion": (
        "Mostrar u ocultar la última traducción",
        "Show or hide the last translation",
        "直前の翻訳を表示または非表示にします",
    ),
    "accion.atajos": ("&Atajos de teclado", "&Keyboard Shortcuts", "キーボード ショートカット(&K)"),
    "accion.acerca_de": ("A&cerca de Furiganar", "&About Furiganar", "Furiganarについて(&A)"),
    "barra.formato": ("Formato", "Format", "書式"),
    "barra.parrafo": ("Párrafo", "Paragraph", "段落"),
    "barra.buscar": ("Buscar y reemplazar", "Find and replace", "検索と置換"),
    "pista.style_combo": (
        "Estilo del párrafo (Formato → Estilos… para cambiarlos)",
        "Paragraph style (Format → Styles… to change them)",
        "段落のスタイル（変更は 書式 → スタイル…）",
    ),
    "pista.combo_fuente": ("Fuente del texto seleccionado", "Font of the selected text", "選択した文字のフォント"),
    "pista.combo_tamano": (
        "Tamaño en puntos del texto seleccionado",
        "Size in points of the selected text",
        "選択した文字のサイズ（ポイント）",
    ),
    "lista.remove_highlight": ("Quitar resaltado", "Remove highlight", "蛍光ペンを解除"),
    "lista.editar_resaltados": ("Editar resaltados…", "Edit highlights…", "蛍光ペンの編集…"),
    "lista.color_automatico": ("Color automático (quitar)", "Automatic color (remove)", "自動（文字色を解除）"),
    "lista.editar_colores": ("Editar colores…", "Edit colors…", "文字色の編集…"),
    "lista.sin_recientes": (
        "(No hay documentos recientes)",
        "(No recent documents)",
        "（最近使ったファイルはありません）",
    ),
    "lista.otra_lectura": ("Escribir otra lectura…", "Type another reading…", "別の読みを入力…"),
    "lista.vaciar_recientes": ("&Vaciar la lista", "&Clear the List", "一覧を消去(&C)"),
    "pista.resaltar": ("Resaltar: {nombre}", "Highlight: {nombre}", "蛍光ペン: {nombre}"),
    "pista.color_del_texto": ("Color del texto: {nombre}", "Text color: {nombre}", "文字色: {nombre}"),
    "contextual.editar_lectura": ("Editar lectura…", "Edit reading…", "読みの編集…"),
    "contextual.remove_furigana": ("Quitar furigana", "Remove furigana", "ふりがなを外す"),
    "contextual.furigana_manual": ("Furigana manual…", "Manual furigana…", "手動でふりがなを付ける…"),
    "contextual.anadir_furigana": ("Añadir furigana", "Add furigana", "ふりがなを付ける"),
    "contextual.cortar": ("Cortar", "Cut", "切り取り"),
    "contextual.copiar": ("Copiar", "Copy", "コピー"),
    "contextual.pegar": ("Pegar", "Paste", "貼り付け"),
    "buscar.buscar": ("Buscar", "Find", "検索"),
    "buscar.reemplazar_por": ("Reemplazar por", "Replace with", "置換後の文字列"),
    "buscar.reemplazar": ("Reemplazar", "Replace", "置換"),
    "buscar.reemplazar_todo": ("Reemplazar todo", "Replace all", "すべて置換"),
    "buscar.ignorar_ancho": ("Ignorar 全角/半角", "Ignore 全角/半角", "全角/半角を区別しない"),
    "buscar.ignorar_kana": ("Ignorar ひらがな/カタカナ", "Ignore ひらがな/カタカナ", "ひらがな/カタカナを区別しない"),
    "pista.ignorar_ancho": (
        "Ignorar ancho completo/medio: Ａ = A, １ = 1, ｶﾞ = ガ",
        "Ignore full/half width: Ａ = A, １ = 1, ｶﾞ = ガ",
        "全角と半角を同じ文字とみなします: Ａ = A、１ = 1、ｶﾞ = ガ",
    ),
    "pista.ignorar_kana": (
        "Ignorar hiragana/katakana: か = カ",
        "Ignore hiragana/katakana: か = カ",
        "ひらがなとカタカナを同じ文字とみなします: か = カ",
    ),
    "pista.cerrar_busqueda": ("Cerrar (Esc)", "Close (Esc)", "閉じる（Esc）"),
    "buscar.sin_resultados": ("Sin resultados", "No results", "見つかりません"),
    "buscar.x_de_y": ("{x} de {y}", "{x} of {y}", "{x} / {y}"),
    "buscar.reemplazos": ("{n} reemplazos", "{n} replacements", "{n}件置換しました"),
    "panel.analisis": ("Análisis gramatical", "Grammar analysis", "品詞の色分け"),
    "panel.navegacion": ("Navegación", "Navigation", "ナビゲーション"),
    "panel.traduccion": ("Traducción", "Translation", "翻訳"),
    "traduccion.vacia": (
        "No hay ninguna traducción. Usa el menú Traducir.",
        "There is no translation. Use the Translate menu.",
        "翻訳はありません。［翻訳］メニューを使ってください。",
    ),
    "traduccion.progreso.es": (
        "Al español: {n} de {total} párrafos",
        "To Spanish: {n} of {total} paragraphs",
        "スペイン語: {total}段落中{n}段落",
    ),
    "traduccion.progreso.en": (
        "Al inglés: {n} de {total} párrafos",
        "To English: {n} of {total} paragraphs",
        "英語: {total}段落中{n}段落",
    ),
    "traduccion.desactualizada": (
        "El documento ha cambiado: la traducción puede no coincidir.",
        "The document has changed: the translation may not match.",
        "文書が変更されました。翻訳が一致しない場合があります。",
    ),
    "traduccion.cancelar": ("Cancelar", "Cancel", "キャンセル"),
    "traduccion.copiar": ("Copiar", "Copy", "コピー"),
    "pista.copiar_traduccion": (
        "Copiar toda la traducción como texto",
        "Copy the whole translation as text",
        "翻訳全体をテキストとしてコピーします",
    ),
    "traduccion.nota": (
        "Traducción automática: puede tener errores. No se guarda ni sale en el PDF.",
        "Automatic translation: it may have mistakes. It is not saved and does not appear in the PDF.",
        "自動翻訳のため、誤りを含むことがあります。保存されず、PDFにも出力されません。",
    ),
    "aviso.nada_que_traducir": (
        "No hay texto que traducir.",
        "There is no text to translate.",
        "翻訳する本文がありません。",
    ),
    "aviso.traduccion_copiada": ("Traducción copiada", "Translation copied", "翻訳をコピーしました"),
    "analisis.analizar": ("Analizar", "Analyze", "解析"),
    "pista.analizar": (
        "Colorear cada palabra según su categoría",
        "Color each word by its part of speech",
        "単語を品詞ごとに色分けします",
    ),
    "analisis.borrar": ("Borrar análisis", "Clear analysis", "色分けを消去"),
    "pista.clear_analysis": (
        "Quitar los colores (el texto no cambia)",
        "Remove the colors (the text does not change)",
        "色分けを消します（本文は変わりません）",
    ),
    "analisis.todas": ("Todas", "All", "すべて"),
    "analisis.ninguna": ("Ninguna", "None", "なし"),
    "analisis.endings": ("Incluir endings", "Include endings", "活用語尾を含める"),
    "pista.endings": (
        "Colorear 食べました o 高かった enteros con su palabra.\nSin marcar, las endings (ます, た…) salen como "
        "auxiliares.",
        "Color 食べました or 高かった as a whole with their word.\nUnchecked, the endings (ます, た…) show as "
        "auxiliaries.",
        "食べました・高かったを語全体で色分けします。\nオフにすると、語尾（ます、た…）は助動詞として表示されます。",
    ),
    "analisis.modo_fondo": ("Fondo de color", "Colored background", "背景色"),
    "analisis.modo_subrayado": ("Subrayado de color", "Colored underline", "色付きの下線"),
    "pista.analysis_mode": (
        "El subrayado no choca con los resaltados manuales.\nEn texto vertical siempre se ve el fondo de color.",
        "The underline does not clash with manual highlights.\nIn vertical text the colored background is always used.",
        "下線は手動の蛍光ペンと重なりません。\n縦書きでは常に背景色で表示します。",
    ),
    "analisis.nota": (
        "Análisis automático (MeCab): puede equivocarse con palabras raras. No se guarda ni sale en el PDF.",
        "Automatic analysis (MeCab): it may be wrong with rare words. It is not saved and does not appear in the PDF.",
        "自動解析（MeCab）のため、珍しい語では誤ることがあります。保存されず、PDFにも出力されません。",
    ),
    "analisis.no_disponible": (
        "Este motor web no admite CSS.highlights: el análisis no está disponible.",
        "This web engine does not support CSS.highlights: the analysis is not available.",
        "このWebエンジンはCSS.highlightsに対応していないため、色分けは使えません。",
    ),
    "categoria.verbo": ("Verbo", "Verb", "動詞"),
    "categoria.adjetivo-i": ("Adjetivo -i", "i-adjective", "形容詞"),
    "categoria.adjetivo-na": ("Adjetivo -na", "na-adjective", "形状詞（な形容詞）"),
    "categoria.adverbio": ("Adverbio", "Adverb", "副詞"),
    "categoria.sustantivo": ("Sustantivo", "Noun", "名詞"),
    "categoria.nombre-propio": ("Nombre propio", "Proper noun", "固有名詞"),
    "categoria.numero": ("Número", "Number", "数詞"),
    "categoria.pronombre": ("Pronombre personal", "Personal pronoun", "人称代名詞"),
    "categoria.demostrativo": ("Demostrativo", "Demonstrative", "指示詞"),
    "categoria.adnominal": ("Adnominal", "Adnominal", "連体詞"),
    "categoria.conjuncion": ("Conjunción", "Conjunction", "接続詞"),
    "categoria.interjeccion": ("Interjección", "Interjection", "感動詞"),
    "categoria.particula": ("Partícula", "Particle", "助詞"),
    "categoria.auxiliar": ("Auxiliar", "Auxiliary", "助動詞"),
    "navegacion.vacio": (
        "No hay títulos. Usa los estilos Título 1 y Título 2 para que salgan aquí.",
        "There are no headings. Use the Heading 1 and Heading 2 styles to see them here.",
        "見出しがありません。スタイル「見出し1」「見出し2」を使うとここに表示されます。",
    ),
    "navegacion.actualizar": ("Actualizar", "Refresh", "更新"),
    "pista.actualizar_navegacion": (
        "Volver a leer los títulos del documento",
        "Read the headings of the document again",
        "文書の見出しを読み直します",
    ),
    "pista.arbol_navegacion": (
        "Pulsa un título para ir a él",
        "Click a heading to go to it",
        "見出しをクリックするとその位置へ移動します",
    ),
    "navegacion.nota": (
        "Se actualiza solo al hacer una pausa al escribir; en los textos muy largos, con el botón Actualizar (como el "
        "análisis gramatical).",
        "It updates by itself when you pause while typing; in very long texts, with the Refresh button (like the "
        "grammar analysis).",
        "入力の合間に自動で更新されます。とても長い文書では［更新］ボタンを使います（品詞の色分けと同じ）。",
    ),
    "aviso.pagina_solo_horizontal": (
        "El modo página solo está en horizontal: en vertical el texto se ve continuo.",
        "Page mode is only available for horizontal text: vertical text is shown continuously.",
        "ページモードは横書きでのみ使えます。縦書きでは連続表示になります。",
    ),
    "aviso.zoom": ("Zoom: {pct} %", "Zoom: {pct}%", "ズーム: {pct}%"),
    "aviso.go_to_page_en_vertical": (
        "El modo página solo está en horizontal: pasa a horizontal (Ctrl+Alt+V) para ir a una página.",
        "Page mode is only available for horizontal text: switch to horizontal (Ctrl+Alt+V) to go to a page.",
        "ページモードは横書きでのみ使えます。ページへ移動するには横書きに切り替えてください（Ctrl+Alt+V）。",
    ),
    "aviso.termina_ime": (
        "Termina primero la palabra que estás escribiendo con el IME.",
        "First finish the word you are typing with the IME.",
        "先にIMEで入力中の語を確定してください。",
    ),
    "espera.furigana": ("Añadiendo furigana…", "Adding furigana…", "ふりがなを付けています…"),
    "aviso.furigana_texto_cambiado": (
        "El texto cambió mientras se añadía el furigana: vuelve a pulsar Añadir furigana.",
        "The text changed while the furigana was being added: click Add Furigana again.",
        "ふりがなを付けている間に本文が変わりました。もう一度［ふりがなを付ける］を選んでください。",
    ),
    "aviso.cursor_junto_a_furigana": (
        "Coloca el cursor junto a una palabra con furigana o haz doble clic sobre ella.",
        "Place the cursor next to a word with furigana or double-click it.",
        "ふりがなの付いた語の横にカーソルを置くか、その語をダブルクリックしてください。",
    ),
    "aviso.selecciona_para_furigana": (
        "Selecciona primero el texto al que quieres poner furigana.",
        "First select the text you want to add furigana to.",
        "先にふりがなを付ける文字を選択してください。",
    ),
    "aviso.una_sola_linea": (
        "Selecciona texto de una sola línea.",
        "Select text on a single line.",
        "1行の中で選択してください。",
    ),
    "aviso.nada_que_quitar": (
        "No hay furigana que quitar aquí.",
        "There is no furigana to remove here.",
        "ここには外せるふりがながありません。",
    ),
    "aviso.selecciona_para_formato": (
        "Selecciona primero el texto al que quieres dar formato.",
        "First select the text you want to format.",
        "先に書式を設定する文字を選択してください。",
    ),
    "aviso.selecciona_para_convertir": (
        "Selecciona primero el texto que quieres convertir.",
        "First select the text you want to convert.",
        "先に変換する文字を選択してください。",
    ),
    "aviso.conversion_texto_cambiado": (
        "El texto ha cambiado mientras se convertía: vuelve a intentarlo.",
        "The text changed while it was being converted: try again.",
        "変換中に本文が変わりました。もう一度やり直してください。",
    ),
    "aviso.nada_que_convertir": (
        "No había nada que convertir.",
        "There was nothing to convert.",
        "変換する文字はありませんでした。",
    ),
    "aviso.saltada_con_furigana": (
        "Se han saltado {n} palabra con furigana (cambia la lectura con F2).",
        "{n} word with furigana was skipped (change its reading with F2).",
        "ふりがなの付いた語{n}個は変換しませんでした（読みはF2で変更できます）。",
    ),
    "aviso.saltadas_con_furigana": (
        "Se han saltado {n} palabras con furigana (cambia la lectura con F2).",
        "{n} words with furigana were skipped (change their reading with F2).",
        "ふりがなの付いた語{n}個は変換しませんでした（読みはF2で変更できます）。",
    ),
    "aviso.tcy_no_cifras": (
        "Selecciona de 2 a 4 cifras (por ejemplo, 12) para ponerlas en horizontal.",
        "Select 2 to 4 digits (for example, 12) to set them horizontally.",
        "縦中横にするには2〜4桁の数字（例: 12）を選択してください。",
    ),
    "aviso.tcy_sin_seleccion": (
        "Selecciona primero las cifras (de 2 a 4) que quieres en horizontal.",
        "First select the digits (2 to 4) you want horizontal.",
        "先に縦中横にする数字（2〜4桁）を選択してください。",
    ),
    "aviso.tcy_hecho": (
        "Hecho: las cifras se verán en horizontal con el texto vertical.",
        "Done: the digits will be shown horizontally in vertical text.",
        "設定しました。縦書きのときに数字が横向きに並びます。",
    ),
    "aviso.salto_sin_cursor": (
        "Coloca el cursor donde quieres que acabe la página.",
        "Place the cursor where you want the page to end.",
        "ページを区切りたい位置にカーソルを置いてください。",
    ),
    "aviso.salto_en_tabla": (
        "No se puede poner un salto de página dentro de una tabla.",
        "A page break cannot go inside a table.",
        "表の中には改ページを挿入できません。",
    ),
    "aviso.estilo_sin_cursor": (
        "Coloca el cursor en el párrafo al que quieres dar estilo.",
        "Place the cursor in the paragraph you want to style.",
        "スタイルを設定する段落にカーソルを置いてください。",
    ),
    "aviso.estilo_sin_seleccion": (
        "Selecciona el texto con el formato que quieres para su estilo.",
        "Select the text with the formatting you want for its style.",
        "スタイルに使いたい書式の文字を選択してください。",
    ),
    "aviso.estilos_distintos": (
        "La selección abarca párrafos con estilos distintos.",
        "The selection spans paragraphs with different styles.",
        "選択範囲に異なるスタイルの段落が含まれています。",
    ),
    "aviso.formato_igual_al_estilo": (
        "Selecciona texto con un formato distinto del de su estilo.",
        "Select text with formatting different from its style.",
        "スタイルと異なる書式の文字を選択してください。",
    ),
    "aviso.estilo_actualizado": (
        "Estilo «{nombre}» actualizado.",
        "Style “{nombre}” updated.",
        "スタイル「{nombre}」を更新しました。",
    ),
    "aviso.tamano_furigana": (
        "Furigana al {pct} % de la letra.",
        "Furigana at {pct}% of the font size.",
        "ふりがなを文字サイズの{pct}%にしました。",
    ),
    "aviso.paginas_sin_numerar": ("Páginas sin numerar.", "Pages without numbers.", "ページ番号を外しました。"),
    "aviso.paginas_numeradas": ("Páginas numeradas.", "Pages numbered.", "ページ番号を付けました。"),
    "aviso.paginas_numeradas_modo": (
        "Páginas numeradas: los números se ven en modo página (Ctrl+Alt+P) y en el PDF.",
        "Pages numbered: the numbers are shown in page mode (Ctrl+Alt+P) and in the PDF.",
        "ページ番号を付けました。番号はページモード（Ctrl+Alt+P）とPDFに表示されます。",
    ),
    "aviso.titulo_no_esta": (
        "Ese título ya no está en el documento.",
        "That heading is no longer in the document.",
        "その見出しはもう文書にありません。",
    ),
    "aviso.salir_concentracion": (
        "F11 o Esc: salir del modo concentración",
        "F11 or Esc: leave focus mode",
        "F11 または Esc: 集中モードを終了",
    ),
    "aviso.importado": (
        "Importado «{nombre}» ({codificacion}). Para ponerle lecturas: Furigana → Añadir furigana.",
        "Imported “{nombre}” ({codificacion}). To add readings: Furigana → Add Furigana.",
        "「{nombre}」（{codificacion}）をインポートしました。読みを付けるには: ふりがな → ふりがなを付ける。",
    ),
    "aviso.exportado": ("Exportado: {ruta}", "Exported: {ruta}", "エクスポートしました: {ruta}"),
    "aviso.generando_pdf": ("Generando PDF…", "Creating PDF…", "PDFを作成しています…"),
    "aviso.recuperado": (
        "Documento recuperado: guárdalo para no perder los cambios.",
        "Document recovered: save it so you do not lose the changes.",
        "文書を回復しました。変更を失わないように保存してください。",
    ),
    "error.anadir_furigana": (
        "No se pudo añadir el furigana",
        "Could not add the furigana",
        "ふりがなを付けられませんでした",
    ),
    "error.abrir": ("No se pudo abrir el archivo", "Could not open the file", "ファイルを開けませんでした"),
    "error.importar": (
        "No se pudo importar el archivo",
        "Could not import the file",
        "ファイルをインポートできませんでした",
    ),
    "error.guardar": ("No se pudo guardar el archivo", "Could not save the file", "ファイルを保存できませんでした"),
    "error.exportar": ("No se pudo exportar", "Could not export", "エクスポートできませんでした"),
    "error.crear": ("No se pudo crear {ruta}", "Could not create {ruta}", "{ruta} を作成できませんでした"),
    "error.recuperar": ("No se pudo recuperar la copia", "Could not recover the copy", "コピーを回復できませんでした"),
    "error.analizar": ("No se pudo analizar el texto", "Could not analyze the text", "本文を解析できませんでした"),
    "error.traducir": ("No se pudo traducir", "Could not translate", "翻訳できませんでした"),
    "error.falta_modelo": (
        "Falta el modelo de traducción o está dañado. Vuelve a instalar Furiganar.",
        "The translation model is missing or damaged. Install Furiganar again.",
        "翻訳モデルが見つからないか、壊れています。Furiganarを再インストールしてください。",
    ),
    "error.traducir_detalle": (
        "La traducción se ha detenido por un error. Los detalles están en el registro.",
        "The translation stopped because of an error. The details are in the log.",
        "エラーのため翻訳を中止しました。詳細はログにあります。",
    ),
    "error.no_documento": (
        "El archivo no es un documento de Furiganar.",
        "The file is not a Furiganar document.",
        "Furiganar の文書ではありません。",
    ),
    "error.imagen": ("No se pudo insertar la imagen", "Could not insert the image", "画像を挿入できませんでした"),
    "error.imagen_leer": (
        "No se pudo leer la imagen.", "Could not read the image.", "画像を読み取れませんでした。"
    ),
    "error.imagen_formato": (
        "Solo se pueden insertar imágenes PNG, JPEG, GIF o WebP.",
        "Only PNG, JPEG, GIF or WebP images can be inserted.",
        "挿入できる画像は PNG、JPEG、GIF、WebP のみです。",
    ),
    "error.leer_html": ("No se pudo leer el HTML.", "Could not read the HTML.", "HTML を読み取れませんでした。"),
    "error.detalle_archivo": (
        "No se pudo completar la operación con el archivo. El detalle está en el registro.",
        "The file operation could not be completed. The detail is in the log.",
        "ファイル操作を完了できませんでした。詳細はログにあります。",
    ),
    "codificacion.utf-8": ("UTF-8", "UTF-8", "UTF-8"),
    "codificacion.utf-8-bom": ("UTF-8 (con BOM)", "UTF-8 (with BOM)", "UTF-8（BOM 付き）"),
    "codificacion.utf-16": ("UTF-16", "UTF-16", "UTF-16"),
    "codificacion.shift-jis": ("Shift-JIS", "Shift-JIS", "Shift-JIS"),
    "codificacion.utf-8-bom-replace": (
        "UTF-8 (con BOM; con caracteres que no se pudieron leer)",
        "UTF-8 (with BOM; some characters could not be read)",
        "UTF-8（BOM 付き、読めない文字あり）",
    ),
    "codificacion.utf-16-replace": (
        "UTF-16 (con caracteres que no se pudieron leer)",
        "UTF-16 (some characters could not be read)",
        "UTF-16（読めない文字あり）",
    ),
    "codificacion.shift-jis-replace": (
        "Shift-JIS (con caracteres que no se pudieron leer)",
        "Shift-JIS (some characters could not be read)",
        "Shift-JIS（読めない文字あり）",
    ),
    "archivo.abrir": ("Abrir", "Open", "開く"),
    "archivo.importar": ("Importar texto", "Import text", "テキストのインポート"),
    "archivo.guardar_como": ("Guardar como", "Save as", "名前を付けて保存"),
    "archivo.exportar_html": ("Exportar a HTML", "Export to HTML", "HTMLにエクスポート"),
    "archivo.exportar_texto": ("Exportar a texto plano", "Export to plain text", "テキストにエクスポート"),
    "archivo.exportar_pdf": ("Exportar a PDF", "Export to PDF", "PDFにエクスポート"),
    "archivo.filtro_documentos": (
        "Documentos Furiganar (*.html *.htm);;Todos los archivos (*)",
        "Furiganar documents (*.html *.htm);;All files (*)",
        "Furiganar 文書 (*.html *.htm);;すべてのファイル (*)",
    ),
    "archivo.filtro_texto": (
        "Texto (*.txt);;Todos los archivos (*)",
        "Text (*.txt);;All files (*)",
        "テキスト (*.txt);;すべてのファイル (*)",
    ),
    "archivo.filtro_html": ("Página web (*.html)", "Web page (*.html)", "Webページ (*.html)"),
    "archivo.filtro_txt": ("Texto (*.txt)", "Text (*.txt)", "テキスト (*.txt)"),
    "archivo.filtro_pdf": ("PDF (*.pdf)", "PDF (*.pdf)", "PDF (*.pdf)"),
    "archivo.nombre_propuesto": ("documento", "document", "文書"),
    "archivo.no_encontrado": ("No se encuentra el archivo", "File not found", "ファイルが見つかりません"),
    "archivo.no_encontrado_texto": (
        "{ruta}\n\nNo existe o se ha movido: se quita de la lista.",
        "{ruta}\n\nIt does not exist or has been moved: it is removed from the list.",
        "{ruta}\n\n存在しないか移動されたため、一覧から削除します。",
    ),
    "formato.fecha_copia": ("%d/%m/%Y a las %H:%M", "%Y-%m-%d at %H:%M", "%Y/%m/%d %H:%M"),
    "cuadro.cambios.titulo": ("Cambios sin guardar", "Unsaved changes", "未保存の変更"),
    "cuadro.cambios.texto": (
        "El documento tiene cambios sin guardar. ¿Quieres guardarlos?",
        "The document has unsaved changes. Do you want to save them?",
        "文書に保存されていない変更があります。保存しますか?",
    ),
    "cuadro.recuperar.titulo": ("Recuperar documento", "Recover document", "文書の回復"),
    "cuadro.recuperar.texto": (
        "Furiganar no se cerró bien la última vez. Hay una copia de «{nombre}» del {fecha} con cambios que no se "
        "llegaron a guardar.",
        "Furiganar did not close properly last time. There is a copy of “{nombre}” from {fecha} with changes that "
        "were not saved.",
        "前回 Furiganar が正常に終了しませんでした。「{nombre}」の {fecha} のコピーに、"
        "保存されていない変更があります。",
    ),
    "cuadro.recuperar.pregunta": ("¿Quieres recuperarla?", "Do you want to recover it?", "回復しますか?"),
    "cuadro.recuperar.si": ("Recuperar", "Recover", "回復"),
    "cuadro.recuperar.descartar": ("Descartar", "Discard", "破棄"),
    "cuadro.recuperar.ahora_no": ("Ahora no", "Not now", "今はしない"),
    "dialogo.statistics.titulo": ("Estadísticas", "Statistics", "文字カウント"),
    "dialogo.go_to_page.titulo": ("Ir a página", "Go to page", "ページへ移動"),
    "dialogo.go_to_page.texto": ("Página (de 1 a {total}):", "Page (1 to {total}):", "ページ（1〜{total}）:"),
    "dialogo.atajos.titulo": ("Atajos de teclado", "Keyboard shortcuts", "キーボード ショートカット"),
    "dialogo.acerca_de.titulo": ("Acerca de Furiganar", "About Furiganar", "Furiganarについて"),
    "dialogo.acerca_de.texto": (
        "<p>Editor de texto japonés con furigana sobre los kanjis.<br>"
        "Lo que ves es lo que se guarda: un archivo HTML estándar.</p>"
        "<p>Hecho con PySide6 (Qt, LGPLv3), fugashi (MeCab) y unidic-lite (UniDic).<br>"
        "El modelo de lecturas se entrenó con el corpus Tanaka (CC BY), KWDLC y el corpus anotado de "
        "Wikipedia (CC BY-SA 4.0) de ku-nlp.</p>",
        "<p>Japanese text editor with furigana above the kanji.<br>"
        "What you see is what is saved: a standard HTML file.</p>"
        "<p>Made with PySide6 (Qt, LGPLv3), fugashi (MeCab) and unidic-lite (UniDic).<br>"
        "The reading model was trained on the Tanaka corpus (CC BY), KWDLC and the annotated "
        "Wikipedia corpus (CC BY-SA 4.0) from ku-nlp.</p>",
        "<p>漢字の上にふりがなを表示する日本語テキストエディターです。<br>"
        "見たままを標準的なHTMLファイルとして保存します。</p>"
        "<p>PySide6（Qt、LGPLv3）、fugashi（MeCab）、unidic-lite（UniDic）を使用しています。<br>"
        "読みのモデルは田中コーパス（CC BY）、KWDLC、ku-nlp の Wikipedia 注釈コーパス（CC BY-SA 4.0）で"
        "学習しました。</p>",
    ),
    "atajos.o": (" o ", " or ", " または "),
    "atajos.ctrl_espacio": ("Ctrl+Espacio", "Ctrl+Space", "Ctrl+Space"),
    "atajos.remove_format": ("Formato → Quitar formato", "Format → Clear Formatting", "書式 → 書式のクリア"),
    "atajos.ctrl_intro": ("Ctrl+Intro", "Ctrl+Enter", "Ctrl+Enter"),
    "atajos.salto_de_pagina": ("Insertar → Salto de página", "Insert → Page Break", "挿入 → 改ページ"),
    "atajos.ctrl_mayus_8": ("Ctrl+Mayús+8", "Ctrl+Shift+8", "Ctrl+Shift+8"),
    "atajos.marcas": ("Ver → Mostrar marcas de formato", "View → Show Formatting Marks", "表示 → 編集記号の表示"),
    "atajos.doble_clic": ("Doble clic", "Double-click", "ダブルクリック"),
    "atajos.editar_lectura": (
        "Furigana → Editar lectura (sobre una palabra con furigana)",
        "Furigana → Edit Reading (on a word with furigana)",
        "ふりがな → 読みの編集（ふりがなの付いた語の上で）",
    ),
    "atajos.esc": (
        "Salir del modo concentración / cerrar la búsqueda",
        "Leave focus mode / close the search",
        "集中モードを終了 / 検索を閉じる",
    ),
    "atajos.alt_mayus": ("Alt+Mayús", "Alt+Shift", "Alt+Shift"),
    "atajos.teclado_japones": (
        "Cambiar al teclado japonés (Windows)",
        "Switch to the Japanese keyboard (Windows)",
        "日本語キーボードに切り替え（Windows）",
    ),
    "dialogo.lectura.titulo_manual": ("Furigana manual", "Manual furigana", "手動でふりがなを付ける"),
    "dialogo.lectura.pista_lista": (
        "Despliega la lista para ver otras lecturas conocidas.",
        "Open the list to see other known readings.",
        "一覧を開くと、ほかの読みの候補が表示されます。",
    ),
    "dialogo.lectura.lectura": ("Lectura:", "Reading:", "読み:"),
    "boton.anadir": ("&Añadir", "&Add", "追加(&A)"),
    "boton.quitar": ("&Quitar", "&Remove", "削除(&R)"),
    "boton.cambiar_color": ("Cambiar &color…", "Change &Color…", "色の変更(&C)…"),
    "dialogo.colores.nombre": ("Nombre", "Name", "名前"),
    "dialogo.colores.nuevo_resaltado": ("Nuevo resaltado", "New highlight", "新しい蛍光ペン"),
    "dialogo.colores.nuevo_color": ("Nuevo color", "New color", "新しい文字色"),
    "dialogo.colores.color_del_resaltado": (
        "Color del resaltado: {columna}",
        "Highlight color: {columna}",
        "蛍光ペンの色: {columna}",
    ),
    "dialogo.colores.color_del_color": ("Color del color: {columna}", "Text color: {columna}", "文字色: {columna}"),
    "dialogo.colores.queda_uno_resaltado": (
        "Tiene que quedar al menos un resaltado.",
        "At least one highlight must remain.",
        "蛍光ペンを少なくとも1つ残してください。",
    ),
    "dialogo.colores.queda_uno_color": (
        "Tiene que quedar al menos un color.",
        "At least one color must remain.",
        "文字色を少なくとも1つ残してください。",
    ),
    "dialogo.colores.quitar_usado": (
        "«{nombre}» está en {sitios} del texto. Si lo quitas, ese texto se queda sin él (se puede deshacer con Ctrl+Z "
        "en el texto). ¿Quitarlo?",
        "“{nombre}” is used in {sitios} in the text. If you remove it, that text loses it (you can undo it with Ctrl+Z "
        "in the text). Remove it?",
        "「{nombre}」は本文の{sitios}で使われています。削除するとその部分から外れます（本文で Ctrl+Z を押すと元に戻せ"
        "ます）。削除しますか?",
    ),
    "plural.sitio": ("1 sitio", "1 place", "1か所"),
    "plural.sitios": ("{n} sitios", "{n} places", "{n}か所"),
    "plural.parrafo": ("1 párrafo", "1 paragraph", "1段落"),
    "plural.parrafos": ("{n} párrafos", "{n} paragraphs", "{n}段落"),
    "dialogo.resaltados.titulo": ("Editar resaltados", "Edit highlights", "蛍光ペンの編集"),
    "dialogo.resaltados.color": ("Color", "Color", "色"),
    "dialogo.resaltados.ayuda": (
        "Ponle a cada color el nombre que te sirva («Verde: vocabulario nuevo»).\n"
        "El texto ya resaltado cambia de color solo. Doble clic en el color para cambiarlo.",
        "Give each color the name that suits you (“Green: new vocabulary”).\n"
        "Text that is already highlighted changes color by itself. Double-click the color to change it.",
        "色ごとに分かりやすい名前を付けてください（「緑: 新しい語彙」など）。\n"
        "すでに塗った部分の色も自動で変わります。色をダブルクリックすると変更できます。",
    ),
    "dialogo.colores_texto.titulo": ("Editar colores del texto", "Edit text colors", "文字色の編集"),
    "dialogo.colores_texto.claro": ("Tema claro", "Light theme", "ライトテーマ"),
    "dialogo.colores_texto.oscuro": ("Tema oscuro", "Dark theme", "ダークテーマ"),
    "dialogo.colores_texto.ayuda": (
        "Cada color tiene dos tonos: uno para el tema claro (y sepia, y el PDF) y otro,\n"
        "más claro, para que se lea sobre el fondo oscuro. Doble clic en un tono para cambiarlo.",
        "Each color has two shades: one for the light theme (and sepia, and the PDF) and another,\n"
        "lighter one, so that it can be read on the dark background. Double-click a shade to change it.",
        "各色には2つの色合いがあります。ライトテーマ（セピアとPDFも）用と、\n"
        "暗い背景でも読める明るめのものです。色合いをダブルクリックすると変更できます。",
    ),
    "alineacion.izquierda": ("Izquierda", "Left", "左揃え"),
    "alineacion.centro": ("Centro", "Center", "中央揃え"),
    "alineacion.derecha": ("Derecha", "Right", "右揃え"),
    "alineacion.justificado": ("Justificado", "Justified", "両端揃え"),
    "dialogo.estilos.titulo": ("Estilos", "Styles", "スタイル"),
    "dialogo.estilos.negrita": ("Negrita", "Bold", "太字"),
    "dialogo.estilos.subrayado": ("Subrayado", "Underline", "下線"),
    "dialogo.estilos.bouten": ("Puntos de énfasis (傍点)", "Emphasis dots (傍点)", "傍点"),
    "dialogo.estilos.remove_color": ("Quitar", "Remove", "解除"),
    "pista.estilos.remove_color": (
        "Usar el color del tema (se lee en claro y en oscuro)",
        "Use the theme color (readable in light and dark)",
        "テーマの色を使います（ライトでもダークでも読めます）",
    ),
    "pista.estilos.primera": (
        "字下げ: cuánto entra la primera línea (1 em = un carácter)",
        "字下げ: how far the first line is indented (1 em = one character)",
        "字下げ: 1行目の下げ幅（1 em = 1文字）",
    ),
    "pista.estilos.interlineado": (
        "Veces el tamaño de la letra; no baja de 1,8 para que quepa el furigana",
        "Times the font size; it does not go below 1.8 so that the furigana fits",
        "文字サイズの倍数。ふりがなが収まるよう1.8より小さくはなりません",
    ),
    "pista.estilos.espaciado": (
        "Espacio entre caracteres (文字間隔); 0 = el de Normal",
        "Space between characters (文字間隔); 0 = that of Normal",
        "文字間隔。0 = 標準と同じ",
    ),
    "dialogo.estilos.nombre": ("&Nombre:", "&Name:", "名前(&N):"),
    "dialogo.estilos.fuente": ("&Fuente:", "&Font:", "フォント(&F):"),
    "dialogo.estilos.tamano": ("&Tamaño:", "&Size:", "サイズ(&T):"),
    "dialogo.estilos.color": ("&Color:", "&Color:", "色(&C):"),
    "dialogo.estilos.alineacion": ("&Alineación:", "&Alignment:", "配置(&A):"),
    "dialogo.estilos.sangria": ("San&gría del párrafo:", "Paragraph &indent:", "段落のインデント(&G):"),
    "dialogo.estilos.primera": ("Primera &línea (字下げ):", "First &line (字下げ):", "字下げ(&L):"),
    "dialogo.estilos.interlineado": ("&Interlineado:", "Line spa&cing:", "行間(&I):"),
    "dialogo.estilos.espaciado": ("Es&paciado entre caracteres:", "Character s&pacing:", "文字間隔(&P):"),
    "dialogo.estilos.antes": ("Espacio a&ntes:", "Space &before:", "段落前の間隔(&N):"),
    "dialogo.estilos.despues": ("Espacio &después:", "Space &after:", "段落後の間隔(&D):"),
    "dialogo.estilos.nuevo": (
        "&Nuevo estilo a partir de la selección",
        "&New Style from Selection",
        "選択範囲から新しいスタイル(&N)",
    ),
    "dialogo.estilos.eliminar": ("&Eliminar estilo", "&Delete Style", "スタイルの削除(&E)"),
    "dialogo.estilos.fuente_editor": ("(la del editor)", "(the editor's)", "（エディターのフォント）"),
    "dialogo.estilos.fuente_normal": ("(la de Normal)", "(Normal's)", "（標準のフォント）"),
    "dialogo.estilos.no_instalada": (
        "{fuente} (no instalada)",
        "{fuente} (not installed)",
        "{fuente}（未インストール）",
    ),
    "dialogo.estilos.el_del_editor": ("(el del editor)", "(the editor's)", "（エディターの設定）"),
    "dialogo.estilos.el_de_normal": ("(el de Normal)", "(Normal's)", "（標準と同じ）"),
    "dialogo.estilos.pista_normal": (
        "Normal es la base: los demás estilos heredan lo que no digan. El espacio y la sangría de Normal los pone el "
        "margen del editor.",
        "Normal is the base: the other styles inherit whatever they do not set. The spacing and indent of Normal come "
        "from the editor's margin.",
        "「標準」は基本のスタイルです。ほかのスタイルは指定のない項目を標準から引き継ぎます。標準の間隔とインデント"
        "はエディターの余白で決まります。",
    ),
    "dialogo.estilos.pista_color": (
        "Un color propio se guarda tal cual: comprueba que se lea también con el tema oscuro.",
        "A custom color is saved as it is: check that it can also be read with the dark theme.",
        "指定した色はそのまま保存されます。ダークテーマでも読めるか確認してください。",
    ),
    "dialogo.estilos.color_del_tema": ("(el del tema)", "(the theme's)", "（テーマの色）"),
    "dialogo.estilos.color_del_texto": ("Color del texto", "Text color", "文字色"),
    "dialogo.estilos.estilo_nuevo": ("Estilo nuevo", "New style", "新しいスタイル"),
    "dialogo.estilos.eliminar_titulo": ("Eliminar estilo", "Delete style", "スタイルの削除"),
    "dialogo.estilos.eliminar_usado": (
        "«{nombre}» lo usan {parrafos}, que volverán a Normal (se puede deshacer con Ctrl+Z en el texto). ¿Eliminarlo?",
        "“{nombre}” is used by {parrafos}, which will go back to Normal (you can undo it with Ctrl+Z in the text). "
        "Delete it?",
        "「{nombre}」は{parrafos}で使われており、それらは標準に戻ります（本文で Ctrl+Z を押すと元に戻せます）。"
        "削除しますか?",
    ),
    "numeracion.abajo_centro": ("Abajo al centro", "Bottom center", "下・中央"),
    "numeracion.abajo_derecha": ("Abajo a la derecha", "Bottom right", "下・右"),
    "numeracion.abajo_izquierda": ("Abajo a la izquierda", "Bottom left", "下・左"),
    "numeracion.arriba_centro": ("Arriba al centro", "Top center", "上・中央"),
    "numeracion.arriba_derecha": ("Arriba a la derecha", "Top right", "上・右"),
    "numeracion.arabe": ("1 2 3", "1 2 3", "1 2 3"),
    "numeracion.ancho": ("１ ２ ３ (ancho completo)", "１ ２ ３ (full width)", "１ ２ ３（全角）"),
    "numeracion.kanji": ("一 二 三 (kanji)", "一 二 三 (kanji)", "一 二 三（漢数字）"),
    "dialogo.numeracion.titulo": ("Numeración de páginas", "Page numbers", "ページ番号"),
    "dialogo.numeracion.activa": ("&Numerar las páginas", "&Number the pages", "ページ番号を付ける(&N)"),
    "dialogo.numeracion.primera": (
        "Número también en la &primera página",
        "Number on the &first page too",
        "最初のページにも番号を付ける(&P)",
    ),
    "pista.numeracion.primera": (
        "Desmárcala si la primera página es una portada",
        "Uncheck it if the first page is a cover",
        "最初のページが表紙ならオフにします",
    ),
    "dialogo.numeracion.nada": ("(nada)", "(nothing)", "（なし）"),
    "pista.numeracion.prefijo": (
        "Texto delante del número; por ejemplo «- » para «- 1 -»",
        "Text before the number; for example “- ” for “- 1 -”",
        "番号の前に付ける文字。例: 「- 1 -」なら「- 」",
    ),
    "pista.numeracion.sufijo": (
        "Texto detrás del número; por ejemplo « -» para «- 1 -»",
        "Text after the number; for example “ -” for “- 1 -”",
        "番号の後に付ける文字。例: 「- 1 -」なら「 -」",
    ),
    "dialogo.numeracion.total": (
        "Mostrar el &total de páginas (1 / 12)",
        "Show the &total number of pages (1 / 12)",
        "総ページ数を表示する（1 / 12）(&T)",
    ),
    "pista.numeracion.total": (
        "Detrás del número, « / » y el número de hojas del documento",
        "After the number, “ / ” and the number of pages of the document",
        "番号の後に「 / 」と文書の総ページ数を付けます",
    ),
    "dialogo.numeracion.posicion": ("&Posición:", "&Position:", "位置(&P):"),
    "dialogo.numeracion.formato": ("&Formato:", "&Format:", "書式(&F):"),
    "dialogo.numeracion.inicio": ("&Empezar en:", "&Start at:", "開始番号(&E):"),
    "dialogo.numeracion.prefijo": ("&Texto delante:", "Text &before:", "前の文字(&T):"),
    "dialogo.numeracion.sufijo": ("Texto &detrás:", "Text &after:", "後の文字(&D):"),
    "dialogo.numeracion.previa": ("Vista previa:", "Preview:", "プレビュー:"),
    "dialogo.numeracion.nota": (
        "Los números se ven en modo página (Ver → Modo página) y salen en el PDF.",
        "The numbers are shown in page mode (View → Page Mode) and appear in the PDF.",
        "番号はページモード（表示 → ページモード）で表示され、PDFにも出力されます。",
    ),
    "dialogo.numeracion.sin_numeros": ("(sin números)", "(no numbers)", "（番号なし）"),
    "statistics.documento": ("Documento", "Document", "文書"),
    "statistics.seleccion": ("Selección", "Selection", "選択範囲"),
    "statistics.caracteres": ("Caracteres (文字数)", "Characters (文字数)", "文字数"),
    "statistics.caracteres_con_espacios": (
        "Caracteres con espacios",
        "Characters with spaces",
        "文字数（スペースを含める）",
    ),
    "statistics.parrafos": ("Párrafos", "Paragraphs", "段落数"),
    "statistics.paginas_400": ("Páginas de 400字詰め", "400字詰め pages", "400字詰め原稿用紙"),
    "statistics.paginas_a4": ("Páginas A4 (modo página)", "A4 pages (page mode)", "A4ページ数（ページモード）"),
    "statistics.paginas_lineas": (
        "{paginas} ({lineas} líneas)",
        "{paginas} ({lineas} lines)",
        "{paginas}枚（{lineas}行）",
    ),
    "statistics.activa_page_mode": (
        "— (activa el modo página)",
        "— (turn on page mode)",
        "—（ページモードをオンに）",
    ),
    "statistics.nota": (
        "Sin furigana. 400字詰め: 20 × 20 casillas, cada párrafo en una línea nueva y un carácter por casilla.",
        "Without furigana. 400字詰め: 20 × 20 squares, each paragraph on a new line and one character per square.",
        "ふりがなを除く。400字詰め: 20×20マス、段落ごとに改行、1マス1文字。",
    ),
    "nombre.estilos.normal": ("Normal", "Normal", "標準"),
    "nombre.estilos.titulo1": ("Título 1", "Heading 1", "見出し1"),
    "nombre.estilos.titulo2": ("Título 2", "Heading 2", "見出し2"),
    "nombre.estilos.jisage": ("Párrafo con 字下げ", "Paragraph with 字下げ", "字下げ段落"),
    "nombre.estilos.centrado": ("Centrado", "Centered", "中央揃え"),
    "nombre.estilos.derecha": ("Derecha", "Right", "右揃え"),
    "nombre.estilos.cita": ("Cita", "Quote", "引用"),
    "nombre.estilos.nota": ("Nota", "Note", "注記"),
    "nombre.resaltados.r1": ("Amarillo", "Yellow", "黄"),
    "nombre.resaltados.r2": ("Verde", "Green", "緑"),
    "nombre.resaltados.r3": ("Azul", "Blue", "青"),
    "nombre.resaltados.r4": ("Rosa", "Pink", "ピンク"),
    "nombre.colores.c1": ("Rojo", "Red", "赤"),
    "nombre.colores.c2": ("Azul", "Blue", "青"),
    "nombre.colores.c3": ("Verde", "Green", "緑"),
    "nombre.colores.c4": ("Gris", "Gray", "灰色"),
    "editor.pistaLectura": (
        "Doble clic o F2: cambiar la lectura",
        "Double-click or F2: change the reading",
        "ダブルクリックまたはF2: 読みを変更",
    ),
    "editor.sinSeleccionFormato": (
        "Selecciona primero el texto al que quieres dar formato",
        "First select the text you want to format",
        "先に書式を設定する文字を選択してください",
    ),
    "editor.sinSeleccionQuitarFormato": (
        "Selecciona primero el texto al que quieres quitar el formato",
        "First select the text you want to clear the formatting from",
        "先に書式をクリアする文字を選択してください",
    ),
    "editor.saltoEnTabla": (
        "No se puede poner un salto de página dentro de una tabla",
        "A page break cannot go inside a table",
        "表の中には改ページを挿入できません",
    ),
    "editor.saltoDePagina": ("改ページ · Salto de página", "改ページ · Page break", "改ページ"),
}

TEXTS: Final[dict[str, dict[str, str]]] = {
    key: dict(zip(LANGUAGES, row, strict=True)) for key, row in _TABLE.items()
}

_THOUSANDS: Final[dict[str, str]] = {"es": ".", "en": ",", "ja": ","}

_current_language: str = DEFAULT_LANGUAGE


def language() -> str:
    """Return the current language code."""
    return _current_language


def set_language(code: str) -> None:
    """Change the text language."""
    global _current_language
    if code not in LANGUAGES:
        raise ValueError(f"Invalid language: {code!r}")
    _current_language = code


def t(key: str, **values: object) -> str:
    """Return the text for ``key`` in the current language, with placeholders filled."""
    row = TEXTS.get(key)
    if row is None:
        log.warning("Unknown text key: %s", key)
        return key
    template = row[_current_language]
    try:
        return template.format(**values)
    except (KeyError, IndexError, ValueError, AttributeError):
        log.warning("Placeholder without a value in text %s (%s)", key, _current_language)
        return template


def format_number(n: int) -> str:
    """Format 1234 as "1.234" in Spanish and "1,234" in English and Japanese."""
    return f"{n:,}".replace(",", _THOUSANDS[_current_language])


def language_from_locale(name: str) -> str:
    """Return the UI language for a system locale ("es_ES", "ja_JP", "en-US"…)."""
    code = name.replace("-", "_").split("_")[0].lower()
    return code if code in LANGUAGES else "en"


def default_name(table: str, ident: str, current: str) -> str:
    """Return the default name of a style, highlight, or color for a new document."""
    key = f"nombre.{table}.{ident}"
    return t(key) if key in TEXTS else current


def editor_texts() -> dict[str, str]:
    """Return the editor's own texts (its notices and the page-break label) in the current language."""
    prefix = "editor."
    return {key[len(prefix):]: t(key) for key in TEXTS if key.startswith(prefix)}
