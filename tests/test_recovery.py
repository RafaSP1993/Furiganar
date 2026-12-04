"""Auto-recovery: temporary copies, without Qt."""

import json
import time

from furiganar import recovery
from furiganar.document import DEFAULT_DATA, normalize

HTML = "<div><ruby>漢字<rt>かんじ</rt></ruby>の練習</div>"
NO_WINDOW = lambda _id: False  # noqa: E731


def test_save_and_load(tmp_path):
    data = normalize({"furigana": 55})
    recovery.save(tmp_path, "a1", HTML, data, "C:/docs/text.html")
    assert recovery.load(tmp_path, "a1") == (HTML, data)
    pending = recovery.pending(tmp_path, NO_WINDOW)
    assert [(item["id"], item["ruta"]) for item in pending] == [("a1", "C:/docs/text.html")]
    assert abs(pending[0]["fecha"] - time.time()) < 60


def test_copy_is_a_regular_document(tmp_path):
    """It can be opened by hand with File → Open."""
    from furiganar.document import load

    recovery.save(tmp_path, "a1", HTML, None, None)
    assert load(str(tmp_path / "a1.html")) == (HTML, DEFAULT_DATA)
    assert recovery.pending(tmp_path, NO_WINDOW)[0]["ruta"] == ""


def test_saving_again_refreshes_it(tmp_path):
    recovery.save(tmp_path, "a1", "<div>one</div>", None, None)
    recovery.save(tmp_path, "a1", "<div>two</div>", None, None)
    assert recovery.load(tmp_path, "a1")[0] == "<div>two</div>"
    assert len(recovery.pending(tmp_path, NO_WINDOW)) == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_delete(tmp_path):
    recovery.save(tmp_path, "a1", HTML, None, None)
    recovery.delete(tmp_path, "a1")
    assert recovery.pending(tmp_path, NO_WINDOW) == []
    assert not any(tmp_path.iterdir())
    recovery.delete(tmp_path, "a1")
    recovery.delete(tmp_path / "missing", "a1")


def test_open_window_copies_are_not_offered(tmp_path):
    recovery.save(tmp_path, "mine", HTML, None, None)
    recovery.save(tmp_path, "broken", HTML, None, None)
    pending = recovery.pending(tmp_path, lambda ident: ident == "mine")
    assert [item["id"] for item in pending] == ["broken"]


def test_newest_first(tmp_path):
    for ident, date in (("old", 100), ("new", 300), ("middle", 200)):
        recovery.save(tmp_path, ident, HTML, None, None)
        (tmp_path / f"{ident}.json").write_text(json.dumps({"ruta": "", "fecha": date}), encoding="utf-8")
    assert [item["id"] for item in recovery.pending(tmp_path, NO_WINDOW)] == ["new", "middle", "old"]


def test_broken_copies_are_not_offered(tmp_path):
    recovery.save(tmp_path, "no-json", HTML, None, None)
    (tmp_path / "no-json.json").unlink()
    recovery.save(tmp_path, "bad-json", HTML, None, None)
    (tmp_path / "bad-json.json").write_text("{not json", encoding="utf-8")
    recovery.save(tmp_path, "odd-json", HTML, None, None)
    (tmp_path / "odd-json.json").write_text("[1, 2]", encoding="utf-8")
    (tmp_path / "stray.json").write_text('{"ruta": "", "fecha": 1}', encoding="utf-8")
    assert recovery.pending(tmp_path, NO_WINDOW) == []


def test_missing_folder_has_no_pending(tmp_path):
    assert recovery.pending(tmp_path / "missing", NO_WINDOW) == []


def test_creates_folder(tmp_path):
    folder = tmp_path / "Furiganar" / "recuperacion"
    recovery.save(folder, "a1", HTML, None, None)
    assert (folder / "a1.html").is_file() and (folder / "a1.json").is_file()


def test_ids_are_unique():
    ids = {recovery.new_id() for _ in range(100)}
    assert len(ids) == 100 and all(len(ident) == 12 and ident.isalnum() for ident in ids)
