"""Tables in the window (PySide6): the dialog, the Insert menu, the toolbar button and the context menu."""
import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_common as qt  # noqa: E402
from PySide6.QtWidgets import QMenu, QToolButton  # noqa: E402
from qt_common import js, pause, set_html, wait_until  # noqa: E402

from furiganar.schemas import TABLE_ACTIONS, TABLE_MAX_COLUMNS, TABLE_MAX_ROWS  # noqa: E402

pytestmark = pytest.mark.qt


@pytest.fixture(scope="module")
def window(bot, saved_settings):
    v = qt.open_window()
    yield v
    v.dirty = False
    v.close()


def tables(v):
    return js(v, "pruebas.tablas()")


def test_the_table_dialog_offers_1_to_50_rows_and_1_to_10_columns_with_3_by_default(window):
    from furiganar.ui.dialogs import TableDialog

    dialog = TableDialog(window)
    assert dialog.table() == (3, 3)
    assert (dialog.rows_box.minimum(), dialog.rows_box.maximum()) == (1, TABLE_MAX_ROWS)
    assert (dialog.columns_box.minimum(), dialog.columns_box.maximum()) == (1, TABLE_MAX_COLUMNS)
    dialog.rows_box.setValue(99)
    assert dialog.table() == (TABLE_MAX_ROWS, 3)
    dialog.deleteLater()


def test_insert_table_puts_the_table_of_the_dialog_at_the_cursor(window, monkeypatch):
    v = window
    set_html(v, "<div>前後</div>")
    js(v, "pruebas.ponerCursor(1)")
    monkeypatch.setattr(v, "ask_table", lambda: (2, 4))
    v.action_table.trigger()
    wait_until(lambda: tables(v) == [[["", "", "", ""], ["", "", "", ""]]])
    assert js(v, "pruebas.celdaDelCursor()") == [0, 0, 0]


def test_the_edit_table_submenu_has_the_seven_actions_and_they_change_the_table(window):
    v = window
    set_html(v, "<table><tbody><tr><td><div>a</div></td><td><div>b</div></td></tr></tbody></table>")
    js(v, "pruebas.cursorEnCelda(0, 0, 0, true)")
    assert len(v.table_actions) == len(TABLE_ACTIONS) == 7
    assert [a for a in v.table_menu.actions() if not a.isSeparator()] == v.table_actions
    v.table_actions[TABLE_ACTIONS.index("fila-despues")].trigger()
    wait_until(lambda: tables(v) == [[["a", "b"], ["", ""]]])
    v.table_actions[TABLE_ACTIONS.index("borrar-columna")].trigger()
    wait_until(lambda: tables(v) == [[["b"], [""]]])
    v.table_actions[TABLE_ACTIONS.index("borrar-tabla")].trigger()
    wait_until(lambda: tables(v) == [])


def test_the_insert_group_has_a_table_button_with_the_edit_actions(window):
    buttons = [b for b in window.paragraph_toolbar.findChildren(QToolButton) if b.defaultAction() is window.action_table]
    assert len(buttons) == 1
    assert buttons[0].menu() is window.table_menu
    assert buttons[0].popupMode() == QToolButton.ToolButtonPopupMode.MenuButtonPopup
    assert not window.action_table.icon().isNull()


def test_the_context_menu_has_the_table_actions_only_in_a_table(window, monkeypatch):
    from furiganar.ui import actions

    shown = []

    class RecordingMenu(QMenu):
        def exec(self, *_args):
            shown.append(self.actions())

    monkeypatch.setattr(actions, "QMenu", RecordingMenu)
    v = window
    set_html(v, "<div>前</div><table><tbody><tr><td><div>a</div></td></tr></tbody></table><div>後</div>")
    js(v, "pruebas.ponerCursor(0)")
    pause()
    actions.show_context_menu(v, v.view.rect().center())
    wait_until(lambda: len(shown) == 1)
    js(v, "pruebas.cursorEnCelda(0, 0, 0)")
    pause()
    actions.show_context_menu(v, v.view.rect().center())
    wait_until(lambda: len(shown) == 2)
    assert not any(a in shown[0] for a in v.table_actions)
    assert all(a in shown[1] for a in v.table_actions)
