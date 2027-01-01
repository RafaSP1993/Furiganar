"""Checks that stop the build when a component is missing or must not be distributed."""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PureWindowsPath

OWN_BUILD = "+onednn"

# What the application folder may contain. Each package has its line in THIRD_PARTY_NOTICES.md (_pyi_rth_utils is part
# of PyInstaller).
PACKAGES = frozenset({
    "PySide6", "_pyi_rth_utils", "annotated_types", "ctranslate2", "fugashi", "furiganar", "jinja2", "lxml",
    "markupsafe", "pydantic", "pydantic_core", "qasync", "sentencepiece", "shiboken6", "typing_extensions",
    "typing_inspection", "unidic_lite",
})
QT_BINDINGS = frozenset({
    "QtCore", "QtGui", "QtNetwork", "QtPrintSupport", "QtWebChannel", "QtWebEngineCore", "QtWebEngineWidgets",
    "QtWidgets",
})
# Qt WebEngine needs the Qml and Quick libraries, although the application has no QML.
QT_LIBRARIES = frozenset({
    "Qt6Core", "Qt6Gui", "Qt6Network", "Qt6OpenGL", "Qt6Positioning", "Qt6PrintSupport", "Qt6Qml", "Qt6QmlMeta",
    "Qt6QmlModels", "Qt6QmlWorkerScript", "Qt6Quick", "Qt6QuickWidgets", "Qt6Svg", "Qt6WebChannel", "Qt6WebEngineCore",
    "Qt6WebEngineWidgets", "Qt6Widgets",
})
QT_PLUGINS = frozenset({
    "iconengines/qsvgicon", "imageformats/qgif", "imageformats/qico", "imageformats/qjpeg", "imageformats/qsvg",
    "imageformats/qwebp", "networkinformation/qnetworklistmanager", "platforms/qwindows", "styles/qmodernwindowsstyle",
    "tls/qschannelbackend",
})
# PyInstaller takes these from the PATH of the computer, for a Qt plugin that is not in the list. Python has its own.
QT_OPENSSL = frozenset({"libcrypto-3-x64.dll", "libssl-3-x64.dll"})


def model_problems(folder: Path, manifest: Path) -> list[str]:
    """Return one line per model file that differs from ``manifest`` and per folder that is not in it."""
    models = json.loads(manifest.read_text(encoding="utf-8"))
    # The build packs the whole folder: a model that is no longer used would go into the application.
    extra = [path for path in sorted(folder.iterdir()) if path.is_dir() and path.name not in models]
    problems = [f"Translation model folder that must not be distributed: {path}" for path in extra]
    for language, files in models.items():
        for name, expected in files.items():
            path = folder / language / name
            if not path.is_file():
                problems.append(f"Missing translation model file: {path}")
            elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                problems.append(f"Unexpected SHA-256 in translation model file: {path}")
    return problems


def ctranslate2_problems() -> list[str]:
    """Return why the installed ctranslate2 cannot be distributed. The PyPI one contains Intel and NVIDIA parts."""
    try:
        installed = version("ctranslate2")
    except PackageNotFoundError:
        return ["ctranslate2 is not installed"]
    if installed.endswith(OWN_BUILD):
        return []
    return [f"ctranslate2 {installed} is not the build made with packaging/build_ctranslate2.py ({OWN_BUILD})"]


def is_unused_qt(path: str) -> bool:
    """Return whether a file of the application folder is a part of Qt that the application does not use."""
    if path in QT_OPENSSL:
        return True
    parts = PureWindowsPath(path).parts
    if len(parts) < 2 or parts[0] != "PySide6":
        return False
    file = PureWindowsPath(parts[-1])
    if parts[1] == "plugins":
        return f"{parts[-2]}/{file.stem}" not in QT_PLUGINS
    if parts[1] == "qml" or ".debug." in file.name or file.stem == "pyside6qml.abi3":
        return True
    if file.suffix == ".pyd":
        return file.stem not in QT_BINDINGS
    return file.suffix == ".dll" and file.stem.startswith("Qt6") and file.stem not in QT_LIBRARIES


def component_problems(files: Iterable[str], modules: Iterable[str]) -> list[str]:
    """Return one line per package or part of Qt that must not be distributed."""
    files = list(files)
    folders = {PureWindowsPath(file).parts[0] for file in files if len(PureWindowsPath(file).parts) > 1}
    names = {folder.removesuffix(".libs") for folder in folders if not folder.endswith(".dist-info")}
    names |= {module.partition(".")[0] for module in modules} - sys.stdlib_module_names
    problems = [f"Package that must not be distributed: {name}" for name in sorted(names - PACKAGES)]
    unused = [file for file in sorted(files) if is_unused_qt(file)]
    return problems + [f"Part of Qt that must not be distributed: {file}" for file in unused]


def missing_qt_libraries(imports: dict[str, set[str]]) -> list[str]:
    """Return one line per Qt library that a file of ``imports`` needs and that is not in it."""
    present = {name.lower() for name in imports}
    return [
        f"Missing Qt library: {library} (needed by {name})"
        for name, needed in sorted(imports.items())
        for library in sorted(needed)
        if library.lower().startswith(("qt6", "pyside6", "shiboken6")) and library.lower() not in present
    ]


def qt_imports(folder: Path) -> dict[str, set[str]]:
    """Return the libraries that each file of PySide6 and shiboken6 in ``folder`` loads."""
    import pefile

    imports = {}
    for path in (*folder.glob("PySide6/**/*"), *folder.glob("shiboken6/*")):
        if path.suffix in (".dll", ".pyd", ".exe"):
            with pefile.PE(str(path), fast_load=True) as file:
                file.parse_data_directories([
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
                ])
                tables = ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT")
                imports[path.name] = {entry.dll.decode() for table in tables for entry in getattr(file, table, [])}
    return imports


def check_folder(folder: Path, modules: Iterable[str]) -> None:
    """Stop the build with every problem found in the finished application folder."""
    files = [str(path.relative_to(folder)) for path in folder.rglob("*") if path.is_file()]
    problems = component_problems(files, modules) + missing_qt_libraries(qt_imports(folder))
    if problems:
        raise SystemExit("\n".join(problems))


def check_build(folder: Path, manifest: Path) -> None:
    """Stop the build with every problem found."""
    problems = model_problems(folder, manifest) + ctranslate2_problems()
    if problems:
        raise SystemExit("\n".join(problems))
