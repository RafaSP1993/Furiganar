# Furiganar

Furiganar es un editor de escritorio para Windows para escribir japonés con **furigana encima de los kanjis**, como
en un libro. Es WYSIWYG: las lecturas aparecen sobre los kanjis mientras escribes y nunca ves marcas ni corchetes.

> English version: [README.md](README.md).

## Estado

Última versión publicada: [`v1.1.0`](https://github.com/RafaSP1993/Furiganar/releases/tag/v1.1.0) (2026-12-30) · Windows
10 y 11.

## Funciones

- **Furigana al escribir.** La lectura sale del kana tecleado en el IME japonés, así que las palabras ambiguas se
  leen como querías.
- **Furigana automático para texto existente.** *Furigana → Añadir furigana* analiza la selección (o el documento
  entero) con MeCab/UniDic y un pequeño modelo de lecturas entrenado para la app.
- **Corrección manual.** Pulsa `F2` sobre una palabra para elegir una lectura en una lista junto a ella, o escribir ahí
  la tuya. También puedes quitar el furigana de una selección o de todo el documento.
- **Formato pensado para japonés.** Estilos de párrafo, resaltados y colores de texto con nombre, negrita,
  subrayado, tachado y puntos de énfasis (傍点), además del tamaño del furigana.
- **Herramientas de párrafo.** Alineación, sangría, interlineado, viñetas, numeración, bordes y sombreado.
- **Enlaces, imágenes y tablas.** Las imágenes se guardan dentro del documento, y las celdas admiten furigana y formato.
- **Texto vertical y modo página.** Escribe en 縦書き, pasa a hojas A4 en pantalla, numera las páginas y exporta el
  documento a PDF con la misma maquetación.
- **Ayudas de tipografía japonesa.** Conversión del tipo de carácter, 禁則処理, 縦中横 para cifras en texto
  vertical, símbolos japoneses, buscar y reemplazar sin distinguir ancho ni kana.
- **Análisis gramatical.** Un panel lateral colorea las categorías gramaticales sin tocar el documento.
- **Traducción sin conexión.** *Traducir* pasa los párrafos seleccionados, o todo el documento, al inglés en
  un panel lateral, en tu equipo y sin internet. Sirve para entender un texto, pero comete errores.
- **Tres idiomas de interfaz.** Español, inglés y japonés, con cambio desde el menú Ver sin reiniciar.
- **Archivos HTML estándar.** Un documento guardado es HTML normal con `<ruby>`; se abre en cualquier navegador.

## Requisitos

| Qué | Versión |
|---|---|
| Sistema operativo | Windows 10 u 11 |
| Python (solo para desarrollo) | 3.11 o posterior |
| Node.js (para compilar el editor) | 22.12+ o 24+ |
| Inno Setup (para compilar el instalador) | 6 |

## Instalación

Furiganar se distribuye como `Furiganar-Setup.exe`. La última compilación se publica en la
[página de Releases](https://github.com/RafaSP1993/Furiganar/releases); los pasos para compilarlo desde el código están
más abajo.

- El instalador es **por usuario**: no pide permisos de administrador y se instala en
  `%LOCALAPPDATA%\Programs\Furiganar`.
- Añade una entrada al menú Inicio y, opcionalmente, un acceso directo en el escritorio; el desinstalador aparece
  en **Configuración → Aplicaciones**. Al desinstalar se conservan tus documentos y también los ajustes, las copias de
  recuperación y el registro de la aplicación: la clave `HKCU\Software\Furiganar` y las carpetas `%APPDATA%\Furiganar` y
  `%LOCALAPPDATA%\Furiganar`.
- El ejecutable aún no está firmado, así que el primer arranque puede mostrar **«Windows protegió su PC»**. Es lo
  normal en un programa sin firmar: elige **Más información → Ejecutar de todos modos**. El aviso desaparecerá
  cuando el build esté firmado.

## Ejecutar desde el código

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m furiganar.main
```

El editor ya está compilado en `src/furiganar/ui/editor.html`, así que para ejecutar la app no hace falta Node.js.
Para traducir hace falta el modelo de traducción, que no está en el repositorio; todo lo demás funciona sin él. Para
descargarlo (unos 80 MB), ejecuta `python packaging/fetch_translation_model.py`.
En el primer comando, usa la versión de Python 3.11 o posterior que tengas instalada (por ejemplo `py -3.12`).

## Compilar el editor y el instalador

El editor es un proyecto TypeScript en `frontend/`. Su build genera el único `src/furiganar/ui/editor.html` que
carga la aplicación.

```powershell
cd frontend
npm ci
npm run build
cd ..
python -m PyInstaller packaging\furiganar.spec
ISCC.exe packaging\installer.iss
```

- `ISCC.exe` es el compilador de Inno Setup; si no está en el `PATH`, ejecútalo desde
  `%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe` o `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`.
- PyInstaller se para si falta un archivo del modelo de traducción, si su SHA-256 no es el de
  `packaging/translation_models.json` o si hay otro modelo. El modelo va en
  `src/furiganar/translation_models/en/`; `python packaging/fetch_translation_model.py` lo descarga y lo comprueba.
- PyInstaller también se para si `ctranslate2` no es el compilado con `packaging/build_ctranslate2.py`. El paquete de PyPI
  lleva componentes de Intel y de NVIDIA que no son de código abierto.
- PyInstaller también se para si la carpeta de la aplicación tiene un paquete o una parte de Qt que no está en las listas de
  `packaging/build_checks.py`, o si falta una biblioteca de Qt.
- La versión está solo en `src/furiganar/__init__.py`. PyInstaller la escribe en `Furiganar.exe` y de ahí la lee Inno
  Setup.
- PyInstaller deja la carpeta de la aplicación en `dist\Furiganar\` (`dist\Furiganar\Furiganar.exe`).
- Inno Setup deja el instalador en `packaging\salida\Furiganar-Setup.exe`.
- La carpeta de la aplicación ocupa unos 740 MB y el instalador, unos 205 MB. Casi todo es Qt WebEngine, el diccionario
  UniDic y el modelo de traducción.

El instalador publicado lo compila GitHub Actions ([build.yml](.github/workflows/build.yml)), con las versiones exactas de
`packaging/requirements.txt`.

## Atajos de teclado

La tabla sale de los menús de `src/furiganar/ui/actions.py` y de las teclas que maneja el propio editor;
**Ayuda → Atajos de teclado** se construye con esos mismos menús al abrirse.

### Archivo

| Acción | Atajo |
|---|---|
| Nuevo | `Ctrl+N` |
| Abrir… | `Ctrl+O` |
| Abrir reciente | — |
| Importar texto… | — |
| Guardar | `Ctrl+S` |
| Guardar como… | `Ctrl+Shift+S` |
| Exportar → HTML / PDF / Texto | — |

### Editar

| Acción | Atajo |
|---|---|
| Deshacer | `Ctrl+Z` |
| Rehacer | `Ctrl+Y` |
| Cortar | `Ctrl+X` |
| Copiar | `Ctrl+C` |
| Pegar | `Ctrl+V` |
| Seleccionar todo | `Ctrl+A` |
| Buscar… | `Ctrl+F` |
| Reemplazar… | `Ctrl+H` |
| Ir a página… | `Ctrl+G` |

### Furigana

| Acción | Atajo |
|---|---|
| Añadir furigana | `Ctrl+Shift+F` |
| Editar lectura… | `F2` |
| Furigana manual… | `Ctrl+Shift+M` |
| Quitar furigana | `Ctrl+Shift+Q` |
| Mostrar furigana | `Ctrl+Shift+H` |
| Furigana automático al escribir | — |

### Insertar

| Acción | Atajo |
|---|---|
| Salto de página | `Ctrl+Enter` |
| Enlace… | `Ctrl+K` |
| Quitar enlace | — |
| Imagen… | — |
| Propiedades de la imagen… | — |
| Tabla… | — |
| Editar tabla → filas y columnas | — |
| Símbolos japoneses | — |

### Formato

| Acción | Atajo |
|---|---|
| Negrita | `Ctrl+B` |
| Subrayado | `Ctrl+U` |
| Puntos de énfasis (傍点) | `Ctrl+Shift+P` |
| Tachado | `Ctrl+Shift+X` |
| Quitar formato | `Ctrl+Espacio` |
| Alinear: izquierda / centro / derecha / justificado | `Ctrl+L` / `Ctrl+E` / `Ctrl+R` / `Ctrl+J` |

El espaciado, el tipo de carácter, el 縦中横, el tamaño del furigana, la numeración de páginas, los resaltados y colores,
los estilos de párrafo, la sangría, el interlineado, las listas, los bordes y el sombreado se eligen en el menú
Formato y en la barra de formato; no tienen atajo por defecto.

### Traducir

| Acción | Atajo |
|---|---|
| Traducir al inglés | — |
| Panel de traducción | — |

### Ver

| Acción | Atajo |
|---|---|
| Acercar | `Ctrl++` o `Ctrl+=` |
| Alejar | `Ctrl+-` |
| Zoom normal | `Ctrl+0` |
| Texto vertical | `Ctrl+Alt+V` |
| Modo página | `Ctrl+Alt+P` |
| Modo concentración | `F11` (`Esc` sale) |
| Marcas de formato | `Ctrl+Shift+8` |
| Análisis gramatical | `Ctrl+Shift+G` |
| Panel de navegación | — |
| Estadísticas… | — |
| Tema / Idioma | — |

### Ayuda

| Acción | Atajo |
|---|---|
| Atajos de teclado | `F1` |
| Acerca de | — |

Fuera de los menús: **doble clic en una palabra** edita su lectura, y **`Alt+Shift`** cambia el modo de entrada del
IME japonés de Windows.

## Formato de archivo

Un documento de Furiganar es HTML normal. El furigana es el marcado ruby estándar:

```html
<ruby>漢字<rt>かんじ</rt></ruby>
```

Los datos propios del documento (estilos de párrafo, resaltados, colores de texto, numeración de páginas) van en el
`<head>`, dentro de un único bloque `<script type="application/json" id="furiganar-datos">`. El formato usa
etiquetas y atributos corrientes (`<b>`, `<u>`, `<s>`, `<em class="bouten">`, `<mark data-r>`, `<span data-c>`).
Como no hay nada propietario, un archivo guardado se abre y se lee bien en un navegador, y exportar a HTML es casi
una copia del documento.

## Datos y modelo

El modelo de lecturas se entrenó solo con corpus japoneses de licencia abierta: Tanaka y Tatoeba (CC BY 2.0 FR), el corpus
con furigana de Aozora Bunko de NDL Lab, ITA y ROHAN. Los **pesos del modelo** (`src/furiganar/model_readings.json`)
tienen la licencia del proyecto. El código de entrenamiento es público, en [ml/](ml/README.md); los corpus no se
distribuyen.

El traductor usa un modelo OPUS-MT de la Universidad de Helsinki (Helsinki-NLP), con licencia Apache 2.0,
afinado con traducciones generadas por Mistral Large 3 y convertido a int8. Se distribuye dentro de la aplicación y en la
release [`translation-model-1`](https://github.com/RafaSP1993/Furiganar/releases/tag/translation-model-1).

Las licencias y atribuciones del software y los datos de terceros están en
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Comprobaciones de desarrollo

```powershell
pytest -m "not slow"
pytest
```

```powershell
cd frontend
npm test
cd ..
```

```powershell
ruff check src tests ml
mypy src/furiganar ml
```

`pytest -m "not slow"` ejecuta los tests de la aplicación y de Qt; `pytest` ejecuta también las
pruebas lentas: la de rendimiento y la de traducción con el modelo real, que necesita sus archivos.
Los marcadores de pytest son `mecab`, `slow`, `data` y `qt`. Los tests del editor son suites de Vitest en `frontend/test/`.

## Estructura del proyecto

| Ruta | Contenido |
|---|---|
| `src/furiganar/` | Aplicación Python: modelo del documento, lecturas, presentadores, servicios y vistas Qt |
| `frontend/` | Editor TypeScript (ProseMirror) compilado a un solo HTML |
| `packaging/` | Spec de PyInstaller, script de Inno Setup y punto de entrada |
| `tests/` | Suites de pytest, pruebas de Chrome y tests de Qt |
| `ml/` | Código de entrenamiento y medida del modelo de lecturas, con sus tests; ver [ml/README.md](ml/README.md) (en inglés) |
| `docs/` | Notas públicas de diseño, incluido `docs/design.md` |

## Licencia

© 2026 RafaSP1993. Furiganar se publica bajo la licencia MIT. Consulta [LICENSE](LICENSE). El software y los datos de terceros están en
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
