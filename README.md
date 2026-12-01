# FuriEdit

Editor de escritorio para escribir en japonés con **furigana sobre los kanjis** (WYSIWYG).

> En desarrollo.

## Ejecutar desde el código (desarrollo)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e ".[dev]"
python -m furiedit.main
```

## El .exe y el instalador (Windows)

La app se empaqueta con PyInstaller en modo carpeta y se instala con Inno Setup 6 (ADR-11). Antes hace falta el build
del editor (`frontend/`, ADR-24):

```powershell
cd frontend
npm install
npm run build                   # deja src/furiedit/ui/editor.html

cd ..
python -m PyInstaller packaging\furiedit.spec        # deja dist\FuriEdit\FuriEdit.exe
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" packaging\installer.iss   # deja packaging\salida\FuriEdit-Setup.exe
```

El `.spec` mete en el `.exe` el editor, el modelo de lecturas, unidic-lite con su diccionario, fugashi, pydantic,
lxml, Jinja2, qasync, QtWebChannel y las traducciones de Qt en español y japonés (`qtbase_es`, `qtbase_ja`). El
instalador se instala por usuario (sin administrador) en `%LOCALAPPDATA%\Programs\FuriEdit`.

**Aviso de SmartScreen.** El `.exe` no está firmado, así que, la primera vez, Windows puede enseñar «Windows protegió
su PC» y no dejar abrirlo. Es lo normal en un programa sin firmar: *Más información* → *Ejecutar de todos modos*. Si
algún día se firma, este aviso desaparece.

El icono se genera con `python packaging\hacer_icono.py` (solo hace falta Pillow; no es dependencia de la app).
