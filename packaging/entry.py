"""Entry point for the .exe (phase 7, ADR-11): the same as ``python -m furiganar.main``.

PyInstaller starts here (see ``packaging/furiganar.spec``); the app code is unchanged.
"""

from furiganar.main import main

if __name__ == "__main__":
    main()
