"""Punto de entrada del `.exe` (Fase 7, ADR-11): lo mismo que `python -m furiedit.main`.

PyInstaller arranca por aquí (ver `packaging/furiedit.spec`); el código de la app no cambia.
"""

from furiedit.main import main

if __name__ == "__main__":
    main()
