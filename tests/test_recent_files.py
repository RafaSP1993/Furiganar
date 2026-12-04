"""File → Open recent: the list rule."""

import os

from furiganar import recent_files


def test_last_goes_first_without_duplicates():
    items = recent_files.add([], "a.html")
    items = recent_files.add(items, "b.html")
    items = recent_files.add(items, "a.html")
    assert items == ["a.html", "b.html"]


def test_at_most_ten():
    items = []
    for i in range(15):
        items = recent_files.add(items, f"{i}.html")
    assert len(items) == 10
    assert items[0] == "14.html" and items[-1] == "5.html"


def test_same_path_written_differently():
    items = recent_files.add([], os.path.join("folder", "doc.html"))
    items = recent_files.add(items, os.path.join("folder", ".", "doc.html"))
    assert len(items) == 1
    if os.name == "nt":
        assert len(recent_files.add(items, os.path.join("FOLDER", "DOC.html"))) == 1


def test_remove():
    assert recent_files.remove(["a.html", "b.html"], "a.html") == ["b.html"]
    assert recent_files.remove(["a.html"], "c.html") == ["a.html"]


def test_clean_qsettings_value():
    assert recent_files.clean(None) == []
    assert recent_files.clean("a.html") == ["a.html"]
    assert recent_files.clean(["a.html", "", 3, "a.html", "b.html"]) == ["a.html", "b.html"]
    assert len(recent_files.clean([f"{i}.html" for i in range(20)])) == 10
