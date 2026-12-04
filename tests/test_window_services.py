"""Window services exercised without Qt."""
from fake_views import FakeLocks, FakeSettings

from furiganar import recovery
from furiganar.services.autorecovery import AutoRecoveryService
from furiganar.services.recent_files import SETTINGS_KEY, RecentFilesService


def test_recent_files_are_saved_with_the_usual_key():
    settings = FakeSettings()
    service = RecentFilesService(settings)
    service.add("C:/a.html")
    service.add("C:/b.html")
    service.add("C:/a.html")
    assert settings.values[SETTINGS_KEY] == ["C:/a.html", "C:/b.html"] and SETTINGS_KEY == "archivos/recientes"


def test_qsettings_returns_a_string_for_a_single_entry_and_none_when_empty():
    settings = FakeSettings()
    service = RecentFilesService(settings)
    assert service.items() == []
    settings.values[SETTINGS_KEY] = "C:/solo.html"
    assert service.items() == ["C:/solo.html"]


def test_remove_a_recent_file():
    settings = FakeSettings()
    settings.values[SETTINGS_KEY] = ["a", "b"]
    RecentFilesService(settings).remove("a")
    assert settings.values[SETTINGS_KEY] == ["b"]


def test_at_most_ten():
    service = RecentFilesService(FakeSettings())
    for i in range(12):
        service.add(f"d{i}.html")
    assert len(service.items()) == 10 and service.items()[0] == "d11.html"


def test_each_window_has_its_identifier_and_takes_its_lock(tmp_path):
    locks = FakeLocks()
    a = AutoRecoveryService(tmp_path / "c", locks)
    b = AutoRecoveryService(tmp_path / "c", locks)
    assert a.ident != b.ident and len(a.ident) == 12
    a.acquire_lock()
    assert (tmp_path / "c").is_dir() and locks.events == [("tomar", str(tmp_path / "c" / f"{a.ident}.lock"))]


def test_a_folder_that_cannot_be_created_still_leaves_no_lock(tmp_path):
    file_path = tmp_path / "soy_un_archivo"
    file_path.write_text("x")
    locks = FakeLocks()
    service = AutoRecoveryService(file_path / "c", locks)
    service.acquire_lock()
    service.release_lock()
    assert locks.events == []


def test_a_recovery_window_stays_open_while_its_lock_is_taken(tmp_path):
    folder = tmp_path / "c"
    locks = FakeLocks({str(folder / "otra.lock")})
    service = AutoRecoveryService(folder, locks, ident="mia")
    assert service.is_window_open("mia") is True
    assert service.is_window_open("otra") is True
    assert service.is_window_open("caida") is False
    assert locks.events[-2:] == [("tomar", str(folder / "caida.lock")), ("soltar", str(folder / "caida.lock"))]
    assert str(folder / "caida.lock") not in locks.busy


def test_save_delete_load_and_pending_use_the_window_identifier(tmp_path):
    folder = tmp_path / "c"
    service = AutoRecoveryService(folder, FakeLocks(), ident="mia")
    service.save("<div>a</div>", None, "C:/doc.html")
    assert (folder / "mia.html").exists()
    assert service.load("mia")[0] == "<div>a</div>"
    assert service.pending() == []
    recovery.save(folder, "caida", "<div>b</div>", None, None)
    assert [p["id"] for p in service.pending()] == ["caida"]
    service.discard("caida")
    service.delete()
    assert list(folder.glob("*.html")) == []
