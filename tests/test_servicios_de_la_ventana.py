"""Los servicios de la ventana de F3.3, sin Qt (RNF-03): la lista de recientes (RF-18) y las copias de
autorrecuperación con su candado (RF-19)."""
from vistas_falsas import AjustesFalsos, CandadosFalsos

from furiedit import recuperacion
from furiedit.services.autorrecuperacion import AutoRecoveryService
from furiedit.services.recientes import CLAVE, RecentFilesService

# ---------- recientes ----------


def test_los_recientes_se_guardan_con_la_clave_de_siempre():
    ajustes = AjustesFalsos()
    s = RecentFilesService(ajustes)
    s.anadir("C:/a.html")
    s.anadir("C:/b.html")
    s.anadir("C:/a.html")  # sin repetir: sube al principio
    assert ajustes.valores[CLAVE] == ["C:/a.html", "C:/b.html"] and CLAVE == "archivos/recientes"


def test_qsettings_da_un_texto_si_solo_hay_uno_y_none_si_no_hay():
    ajustes = AjustesFalsos()
    s = RecentFilesService(ajustes)
    assert s.lista() == []
    ajustes.valores[CLAVE] = "C:/solo.html"
    assert s.lista() == ["C:/solo.html"]


def test_quitar_un_reciente():
    ajustes = AjustesFalsos()
    ajustes.valores[CLAVE] = ["a", "b"]
    RecentFilesService(ajustes).quitar("a")
    assert ajustes.valores[CLAVE] == ["b"]


def test_como_mucho_diez():
    s = RecentFilesService(AjustesFalsos())
    for i in range(12):
        s.anadir(f"d{i}.html")
    assert len(s.lista()) == 10 and s.lista()[0] == "d11.html"


# ---------- autorrecuperación ----------


def test_cada_ventana_tiene_su_identificador_y_toma_su_candado(tmp_path):
    candados = CandadosFalsos()
    a = AutoRecoveryService(tmp_path / "c", candados)
    b = AutoRecoveryService(tmp_path / "c", candados)
    assert a.ident != b.ident and len(a.ident) == 12
    a.tomar_candado()
    assert (tmp_path / "c").is_dir() and candados.eventos == [("tomar", str(tmp_path / "c" / f"{a.ident}.lock"))]


def test_si_la_carpeta_no_se_puede_crear_sigue_sin_candado(tmp_path):
    archivo = tmp_path / "soy_un_archivo"
    archivo.write_text("x")
    candados = CandadosFalsos()
    s = AutoRecoveryService(archivo / "c", candados)
    s.tomar_candado()  # no lanza (RF-19, criterio 5)
    s.soltar_candado()
    assert candados.eventos == []


def test_la_ventana_de_una_copia_sigue_abierta_si_su_candado_esta_tomado(tmp_path):
    carpeta = tmp_path / "c"
    candados = CandadosFalsos({str(carpeta / "otra.lock")})
    s = AutoRecoveryService(carpeta, candados, ident="mia")
    assert s.ventana_abierta("mia") is True  # la propia, sin mirar candados
    assert s.ventana_abierta("otra") is True
    assert s.ventana_abierta("caida") is False
    # El de la ventana caída se toma y se suelta (QLockFile lo borra): no se queda tomado por esta ventana.
    assert candados.eventos[-2:] == [("tomar", str(carpeta / "caida.lock")), ("soltar", str(carpeta / "caida.lock"))]
    assert str(carpeta / "caida.lock") not in candados.ocupados


def test_guardar_borrar_cargar_y_pendientes_usan_el_identificador_de_la_ventana(tmp_path):
    carpeta = tmp_path / "c"
    s = AutoRecoveryService(carpeta, CandadosFalsos(), ident="mia")
    s.guardar("<div>a</div>", None, "C:/doc.html")
    assert (carpeta / "mia.html").exists()
    assert s.cargar("mia")[0] == "<div>a</div>"
    assert s.pendientes() == []  # la de esta ventana no es de un cierre brusco
    recuperacion.guardar(carpeta, "caida", "<div>b</div>", None, None)
    assert [p["id"] for p in s.pendientes()] == ["caida"]
    s.descartar("caida")
    s.borrar()
    assert list(carpeta.glob("*.html")) == []
