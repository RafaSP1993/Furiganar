"""The docstrings of the app follow the style of the project."""

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "src" / "furiganar"
MAX_LINES, MAX_WORDS = 2, 20
IDENTIFIER = re.compile(r"\b(?:RF|RNF|ADR|H)-?\d|\b(?:fase|phase|tarea|task) \d", re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n\s*\n")

Documented = ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef


def nodes(path: Path) -> Iterator[tuple[str, Documented]]:
    """Yield ``(place, node)`` for the module and each class and function in it."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, Documented):
            yield f"{path.relative_to(SOURCE).as_posix()}:{getattr(node, 'lineno', 1)}", node


@pytest.fixture(scope="module")
def docstrings() -> list[tuple[str, str]]:
    """Return ``(place, docstring)`` for every docstring of the app."""
    found = [(place, ast.get_docstring(node)) for path in SOURCE.rglob("*.py") for place, node in nodes(path)]
    return [(place, text) for place, text in found if text]


def test_docstrings_have_at_most_two_lines(docstrings):
    assert docstrings
    assert [place for place, text in docstrings if len(list(filter(str.strip, text.splitlines()))) > MAX_LINES] == []


def test_docstring_sentences_have_at_most_twenty_words(docstrings):
    long = [place for place, text in docstrings
            if any(len(sentence.split()) > MAX_WORDS for sentence in SENTENCE_END.split(text))]
    assert long == []


def test_docstrings_have_no_task_identifiers(docstrings):
    assert [place for place, text in docstrings if IDENTIFIER.search(text)] == []


def test_modules_and_classes_have_a_docstring():
    missing = [place for path in SOURCE.rglob("*.py") for place, node in nodes(path)
               if isinstance(node, ast.Module | ast.ClassDef) and node.body and not ast.get_docstring(node)]
    assert missing == []
