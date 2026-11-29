"""El puente tipado entre Python y el editor (6i.3, ADR-22): un `QObject` registrado en un `QWebChannel`.

Sustituye a los avisos por `document.title` y a los f-strings de `runJavaScript()`:

- **Editor → Python:** el editor llama a un slot por aviso (`cambio`, `furigana`, `lectura`, `seleccion`,
  `paginas`, `marcas`) y el puente lo reemite como señal de Qt con su tipo (`documento_cambiado`,
  `furigana_pedido(int)`…). La ventana las conecta a `MainPresenter`.
- **Python → editor:** `llamar(funcion, args, respuesta)` manda por la señal `comando` una `LlamadaAlEditor`
  (`schemas.py`) en JSON: el nombre de la función (de `ComandoEditor`), sus argumentos y el número de la respuesta.
  El editor la ejecuta y, si se pidió respuesta, contesta con `responder(json)`, una `RespuestaDelEditor` que se
  valida antes de dársela a quien la pidió.

Hasta que el editor conecta (`listo`), lo que no espera respuesta se omite (como `js()` antes de cargar: al cargar,
la ventana vuelve a aplicar la vista) y las consultas esperan su turno: se mandan, en orden, al conectar.
Las respuestas siguen siendo un `respuesta` (callback): los puertos de `presenters/puertos.py` no cambian.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable, Sequence
from typing import Any

from pydantic import ValidationError
from PySide6.QtCore import QObject, Signal, Slot

from ..log import get_logger
from ..schemas import ComandoEditor, LlamadaAlEditor, RespuestaDelEditor

logger = get_logger(__name__)

Respuesta = Callable[[Any], None]


def _como_json(valor: Any) -> Any:
    """Las tuplas, como listas (lo que hacía `json.dumps` con los argumentos): los tramos del análisis son tuplas."""
    if isinstance(valor, tuple | list):
        return [_como_json(v) for v in valor]
    if isinstance(valor, dict):
        return {k: _como_json(v) for k, v in valor.items()}
    return valor


class EditorBridge(QObject):
    """El objeto `puente` del `QWebChannel` del editor."""

    # Python → editor: una `LlamadaAlEditor` en JSON.
    comando = Signal(str)
    # Los avisos del editor, con su tipo (antes, «mod:N», «furi:N», «f2:», «sel:», «pag:» y «marcas:» en el título).
    documento_cambiado = Signal()  # el documento cambió
    furigana_pedido = Signal(int)  # el IME confirmó un texto con kanji: el número del pendiente
    lectura_pedida = Signal()  # doble clic sobre una palabra con furigana (F2)
    seleccion_movida = Signal()  # se movió la selección
    paginas_cambiadas = Signal()  # cambió el número de hojas del modo página
    marcas_pedidas = Signal()  # Ctrl+Mayús+8 en el editor
    # El editor ha conectado con el canal: ya se le puede llamar.
    conectado = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._listo = False
        self._ids = itertools.count(1)
        self._respuestas: dict[int, Respuesta] = {}
        self._en_espera: list[str] = []  # llamadas con respuesta pedidas antes de que el editor conectara

    @property
    def esta_listo(self) -> bool:
        return self._listo

    # ---------- Python → editor ----------

    def llamar(self, funcion: ComandoEditor, args: Sequence[Any] = (), respuesta: Respuesta | None = None) -> None:
        """Llama a `funcion(*args)` en el editor; si hay `respuesta`, se le pasa lo que devuelva (JSON decodificado;
        None si la función no existe o falla, como con `runJavaScript`)."""
        if respuesta is None and not self._listo:
            return  # sin respuesta y antes de conectar: se omite (al cargar se vuelve a aplicar todo)
        ident = 0 if respuesta is None else next(self._ids)
        # pydantic valida la llamada (función conocida, argumentos JSON; si no, ValidationError y no se manda nada);
        # json.dumps la escribe como antes (con escapes \uXXXX: un texto con una sustituta suelta también pasa).
        llamada = LlamadaAlEditor(id=ident, funcion=funcion, args=_como_json(list(args)))
        texto = json.dumps(llamada.model_dump(mode="python"))
        if respuesta is not None:
            self._respuestas[ident] = respuesta
        if self._listo:
            self.comando.emit(texto)
        else:
            self._en_espera.append(texto)

    def desconectar(self) -> None:
        """La página se vuelve a cargar: hasta que el editor conecte otra vez, se espera."""
        self._listo = False

    # ---------- editor → Python (slots que llama el JS) ----------

    @Slot()
    def listo(self) -> None:
        self._listo = True
        espera, self._en_espera = self._en_espera, []
        for texto in espera:
            self.comando.emit(texto)
        self.conectado.emit()

    @Slot(str)
    def responder(self, texto: str) -> None:
        try:
            # json.loads y luego pydantic: igual que antes con `json.loads` (admite sustitutas sueltas).
            respuesta_del_editor = RespuestaDelEditor.model_validate(json.loads(texto))
        except (ValueError, ValidationError) as err:
            logger.error("El editor contestó algo que no es una respuesta: %s", err)
            return
        respuesta = self._respuestas.pop(respuesta_del_editor.id, None)
        if respuesta is None:
            logger.warning("Respuesta del editor sin nadie que la espere (id %d).", respuesta_del_editor.id)
            return
        respuesta(respuesta_del_editor.valor)

    @Slot()
    def cambio(self) -> None:
        self.documento_cambiado.emit()

    @Slot(int)
    def furigana(self, ident: int) -> None:
        self.furigana_pedido.emit(int(ident))

    @Slot()
    def lectura(self) -> None:
        self.lectura_pedida.emit()

    @Slot()
    def seleccion(self) -> None:
        self.seleccion_movida.emit()

    @Slot()
    def paginas(self) -> None:
        self.paginas_cambiadas.emit()

    @Slot()
    def marcas(self) -> None:
        self.marcas_pedidas.emit()
