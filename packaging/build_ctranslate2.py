"""Build the ctranslate2 wheel with oneDNN, without Intel MKL, Intel OpenMP or NVIDIA files.

The output folder gets the wheel and its licenses. It needs git, CMake and a C++ compiler.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

VERSION = "4.9.2"
COMMIT = "270f605ba80d3c4dc5a73e6a40351420b3deab25"
REPOSITORY = "https://github.com/OpenNMT/CTranslate2"
SUBMODULES = ("third_party/spdlog", "third_party/cpu_features")
ONEDNN_VERSION = "3.5.3"
ONEDNN_URL = f"https://github.com/oneapi-src/oneDNN/archive/refs/tags/v{ONEDNN_VERSION}.tar.gz"
ONEDNN_SHA256 = "ddbc26c75978c5e864050f699dbefbf5bff9c0b8d2af827845708e1376471f17"
LICENSES = {
    "ctranslate2": "ctranslate2/LICENSE",
    "spdlog": "ctranslate2/third_party/spdlog/LICENSE",
    "cpu_features": "ctranslate2/third_party/cpu_features/LICENSE",
    "onednn": f"oneDNN-{ONEDNN_VERSION}/LICENSE",
    "onednn-third-party": f"oneDNN-{ONEDNN_VERSION}/THIRD-PARTY-PROGRAMS",
}
WINDOWS = sys.platform == "win32"
OPENMP_DLL = "vcomp140.dll"
# Texts that only appear in a binary that contains or loads the parts that must stay out.
FORBIDDEN = (b"oneAPI Math Kernel Library", b"libiomp5", b"cudnn", b"cublas")


def run(*command: object, **options: object) -> None:
    print(">", *command, flush=True)
    subprocess.run([str(part) for part in command], check=True, **options)


def fetch_sources(work: Path) -> tuple[Path, Path]:
    """Download the pinned sources. Return the folders of oneDNN and ctranslate2."""
    archive = work / "onednn.tar.gz"
    urllib.request.urlretrieve(ONEDNN_URL, archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != ONEDNN_SHA256:
        sys.exit(f"oneDNN: unexpected SHA-256 {digest}")
    with tarfile.open(archive) as stream:
        stream.extractall(work, filter="data")

    source = work / "ctranslate2"
    run("git", "clone", "--quiet", "--depth", 1, "--branch", f"v{VERSION}", REPOSITORY, source)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, check=True, capture_output=True, text=True)
    if head.stdout.strip() != COMMIT:
        sys.exit(f"ctranslate2: unexpected commit {head.stdout.strip()}")
    run("git", "submodule", "--quiet", "update", "--init", "--depth", 1, *SUBMODULES, cwd=source)
    return work / f"oneDNN-{ONEDNN_VERSION}", source


def build_library(source: Path, build: Path, install: Path, *options: str) -> None:
    platform = ["-A", "x64"] if WINDOWS else ["-DCMAKE_BUILD_TYPE=Release"]
    run("cmake", "-S", source, "-B", build, *platform, f"-DCMAKE_INSTALL_PREFIX={install.as_posix()}",
        f"-DCMAKE_PREFIX_PATH={install.as_posix()}", "-DCMAKE_POLICY_VERSION_MINIMUM=3.5", *options)
    run("cmake", "--build", build, "--config", "Release", "--target", "install", "--parallel", os.cpu_count() or 1)


def openmp_runtime() -> Path:
    """Return the OpenMP library that Visual Studio lets programs redistribute."""
    vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    found = subprocess.run([str(vswhere), "-latest", "-products", "*", "-property", "installationPath"],
                           check=True, capture_output=True, text=True)
    redistributables = Path(found.stdout.strip()) / "VC" / "Redist" / "MSVC"
    libraries = sorted(redistributables.glob(f"*/x64/Microsoft.VC*.OpenMP/{OPENMP_DLL}"))
    if not libraries:
        sys.exit(f"{OPENMP_DLL} not found in {redistributables}")
    return libraries[-1]


def build_wheel(source: Path, install: Path, output: Path) -> Path:
    """Build the Python package around the installed library. Return the wheel."""
    python = source / "python"
    package = python / "ctranslate2"
    shutil.copy(source / "README.md", python)
    (package / "version.py").write_text(f'"""Version information."""\n\n__version__ = "{VERSION}+onednn"\n',
                                        encoding="utf-8")
    if WINDOWS:
        shutil.copy(install / "bin" / "ctranslate2.dll", package)
        shutil.copy(openmp_runtime(), package)
    environment = {**os.environ, "CTRANSLATE2_ROOT": str(install)}
    run(sys.executable, "-m", "pip", "wheel", python, "--no-deps", "--no-build-isolation", "--wheel-dir", output,
        env=environment)
    return next(output.glob("ctranslate2-*.whl"))


def check_wheel(wheel: Path) -> None:
    """Stop if the wheel contains or loads anything from Intel MKL, Intel OpenMP or NVIDIA."""
    with zipfile.ZipFile(wheel) as archive:
        binaries = [name for name in archive.namelist() if name.endswith((".dll", ".pyd", ".so"))]
        print("Binaries:", *binaries, flush=True)
        for name in binaries:
            content = archive.read(name).lower()
            for text in FORBIDDEN:
                if text.lower() in content:
                    sys.exit(f"{name} contains «{text.decode()}»")
        if WINDOWS:
            libraries = {Path(name).name for name in binaries if name.endswith(".dll")}
            if libraries != {"ctranslate2.dll", OPENMP_DLL}:
                sys.exit(f"Unexpected libraries in the wheel: {sorted(libraries)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ctranslate2 with oneDNN and without Intel MKL.")
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    work, output = options.work.resolve(), options.output.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        sys.exit(f"{work} is not empty")
    (output / "licenses").mkdir(parents=True, exist_ok=True)

    onednn, ctranslate2 = fetch_sources(work)
    install = work / "install"
    # The same oneDNN options as the official wheel.
    build_library(onednn, work / "build-onednn", install, "-DONEDNN_LIBRARY_TYPE=STATIC", "-DONEDNN_BUILD_EXAMPLES=OFF",
                  "-DONEDNN_BUILD_TESTS=OFF", "-DONEDNN_ENABLE_WORKLOAD=INFERENCE",
                  "-DONEDNN_ENABLE_PRIMITIVE=CONVOLUTION;REORDER", "-DONEDNN_BUILD_GRAPH=OFF",
                  "-DCMAKE_POSITION_INDEPENDENT_CODE=ON")
    build_library(ctranslate2, work / "build-ctranslate2", install, "-DBUILD_CLI=OFF", "-DWITH_MKL=OFF",
                  "-DWITH_DNNL=ON", "-DOPENMP_RUNTIME=COMP")
    wheel = build_wheel(ctranslate2, install, output)
    for name, file in LICENSES.items():
        shutil.copy(work / file, output / "licenses" / f"{name}.txt")
    if WINDOWS:
        check_wheel(wheel)
    else:
        print("The wheel needs the libraries in", install, flush=True)
    print(wheel, hashlib.sha256(wheel.read_bytes()).hexdigest(), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
