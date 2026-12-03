"""Entry point for the .exe (phase 7, ADR-11): the same as ``python -m furiedit.main``.

PyInstaller starts here (see ``packaging/furiedit.spec``); the app code is unchanged.
"""

from furiedit.main import main

if __name__ == "__main__":
    main()
