"""Conjunto de control de las lecturas: textos completos con su furigana (RF-11, criterio 4; plan de la 6i, §4.0).

Los textos están en tests/datos/textos_control_*.md (uno o más textos por archivo, `## clave · título`;
un párrafo por línea) con el furigana de referencia en la notación de Aozora Bunko:

    漢字《かんじ》      la lectura va sobre los kanjis seguidos que preceden a 《
    ｜２日《ふつか》    la lectura cubre lo que va entre ｜ y 《 (por ejemplo, la cifra)
    《a|b》            dos lecturas válidas
    《?》              lectura no comprobada (un nombre propio): no se evalúa

Todo kanji del texto lleva su referencia. El test pasa cada párrafo por el camino de
Añadir furigana (render.furiganize_html, como hace la app con el documento) y compara cada
palabra anotada con lo que sale. Escribe tests/datos/control_informe.md con:

- aciertos y fallos por texto, y cada fallo en su contexto con el furigana de la app;
- qué cambia el modelo de lecturas (con y sin modelo: gana, pierde);
- si los espacios cambian alguna lectura (el párrafo tal cual y sin ningún espacio).

Los fallos conocidos están en tests/datos/textos_control_defectos.tsv. El test falla si
aparece un fallo que no está en esa lista; un defecto que ya sale bien sale en el informe
para quitarlo de la lista.

textos_control_prensa.md (artículos de prensa con derechos de autor) no se versiona: solo está
en el PC del usuario. Sin él, el test funciona con los textos propios y se ignoran los defectos
de los textos de prensa (TEXTOS_PRENSA).

Uso:  pytest tests/test_conjunto_de_control.py -v
"""
import re
from collections import Counter

import pytest
from banco_comun import (
    DATOS,
    ES_KANJI,
    LECTURA,
    PRENSA,
    TEXTOS_PRENSA,
    Palabra,
    comparar,
    defectos,
    furigana_alrededor,
    segmentos_app,
    textos,
)

INFORME = DATOS / "control_informe.md"


def test_textos_de_control_bien_anotados():
    """RF-11: los textos de control están bien anotados (no necesita MeCab)."""
    todos = textos()
    assert len(todos) >= (14 if PRENSA.exists() else 9)
    for clave, parrafos in todos.items():
        for p in parrafos:
            assert not re.search("[｜《》]", p.texto), f"{clave}: anotación mal cerrada en «{p.texto[:40]}…»"
            cubierto = set()
            for w in p.palabras:
                assert w.fin > w.ini and ES_KANJI.search(p.texto[w.ini:w.fin]), (clave, p.texto[w.ini:w.fin])
                assert all(LECTURA.fullmatch(x) for x in w.lecturas), (clave, p.texto[w.ini:w.fin], w.lecturas)
                cubierto.update(range(w.ini, w.fin))
            sin = [c for i, c in enumerate(p.texto) if ES_KANJI.match(c) and i not in cubierto]
            assert not sin, f"{clave}: kanji sin lectura de referencia {sin} en «{p.texto[:40]}…»"
    for texto, palabra, aparicion in defectos():
        assert texto in todos or (texto in TEXTOS_PRENSA and not PRENSA.exists()), (
            f"defecto de un texto que no existe: {texto}")


@pytest.mark.mecab
@pytest.mark.lento
def test_ninguna_lectura_falla_salvo_los_defectos_conocidos(monkeypatch):
    """RF-11, criterio 4: ninguna lectura de los textos falla salvo los defectos conocidos."""
    pytest.importorskip("fugashi")
    from furiedit import readings

    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings.PersonalDictionaryService())  # el diccionario del usuario no cuenta
    conocidos = defectos()
    vistos: set = set()
    resumen, nuevos, arreglados, modelo, espacios, detalle = [], [], [], [], [], []
    total = Counter()
    todos = textos()
    for clave, parrafos in todos.items():
        cuenta = Counter()
        apariciones: Counter = Counter()
        for p in parrafos:
            segs = segmentos_app(p.texto)
            sin_modelo = {(i, f): o for i, f, _, o in comparar(p.texto, p.palabras, segmentos_app(p.texto, False))}
            # Sin espacios: el mismo párrafo sin ningún espacio (las posiciones se trasladan).
            mapa = [i for i, c in enumerate(p.texto) if not c.isspace()]
            nuevo = {v: k for k, v in enumerate(mapa)}
            limpio = "".join(p.texto[i] for i in mapa)
            palabras_limpio = [Palabra(nuevo[w.ini], nuevo[w.fin - 1] + 1, w.lecturas) for w in p.palabras]
            limpio_segs = segmentos_app(limpio)
            sin_espacios = {
                (mapa[i], mapa[f - 1] + 1): o for i, f, _, o in comparar(limpio, palabras_limpio, limpio_segs)
            }
            for ini, fin, esperadas, obtenida in comparar(p.texto, p.palabras, segs):
                palabra = p.texto[ini:fin]
                apariciones[palabra] += 1
                clave_def = (clave, palabra, apariciones[palabra])
                bien = obtenida in esperadas
                cuenta["bien" if bien else "mal"] += 1
                contexto = f"{p.texto[max(0, ini - 10):ini]}【{palabra}】{p.texto[fin:fin + 10]}".strip("　 ")
                if not bien:
                    linea = (f"{clave}\t{palabra}\t{apariciones[palabra]}\t{'|'.join(esperadas)}\tsale {obtenida}"
                             f"\t{contexto}  =>  {furigana_alrededor(segs, ini, fin)}")
                    if clave_def in conocidos:
                        vistos.add(clave_def)
                        detalle.append("  [conocido] " + linea)
                    else:
                        nuevos.append(linea)
                elif clave_def in conocidos:
                    vistos.add(clave_def)
                    arreglados.append(f"{clave}\t{palabra}\t{apariciones[palabra]}\t{contexto}")
                mecab = sin_modelo.get((ini, fin))
                if mecab is not None and mecab != obtenida:
                    efecto = "gana" if bien else ("pierde" if mecab in esperadas else "cambia (las dos mal)")
                    modelo.append(f"{efecto}: {palabra} {mecab} -> {obtenida} (esperada {'|'.join(esperadas)}) | {contexto}")
                otra = sin_espacios.get((ini, fin))
                if otra is not None and otra != obtenida:
                    espacios.append(f"{palabra}: tal cual {obtenida}, sin espacios {otra} "
                                    f"(esperada {'|'.join(esperadas)}) | {contexto}")
        total += cuenta
        n = cuenta["bien"] + cuenta["mal"]
        resumen.append(f"  {clave:<12} {cuenta['bien']:>4} / {n:<4} ({cuenta['bien'] / n:.1%})")
    no_vistos = sorted(k for k in set(conocidos) - vistos if k[0] in todos)  # los de prensa, si falta el archivo, no
    n = total["bien"] + total["mal"]
    efectos = Counter(x.split(":")[0] for x in modelo)
    informe = [
        f"Conjunto de control (textos): {n} palabras evaluadas, {total['bien']} bien ({total['bien'] / n:.1%}), "
        f"{total['mal']} mal. Fallos nuevos (no están en textos_control_defectos.tsv): {len(nuevos)}.",
        *([] if PRENSA.exists() else ["Sin textos_control_prensa.md (no se versiona): solo los textos propios."]),
        "",
        "Por texto (bien / evaluadas):",
        *resumen,
        "",
        f"Fallos nuevos ({len(nuevos)}). Para cada uno: ¿referencia mal escrita o defecto de la app? Los defectos se",
        "copian a textos_control_defectos.tsv (columnas: texto, palabra, aparición, esperada, nota).",
        *(f"  {x}" for x in nuevos),
        "",
        f"Defectos conocidos que ya salen bien ({len(arreglados)}): quitarlos de la lista.",
        *(f"  {x}" for x in arreglados),
        *([f"Defectos de la lista que ya no aparecen (texto cambiado): {no_vistos}"] if no_vistos else []),
        "",
        f"Modelo de lecturas: cambia {len(modelo)} lecturas de MeCab ({efectos['gana']} gana, {efectos['pierde']} "
        f"pierde, {efectos['cambia (las dos mal)']} cambia una lectura mala por otra).",
        *(f"  {x}" for x in modelo),
        "",
        f"Espacios: palabras cuya lectura cambia al quitar los espacios del párrafo ({len(espacios)}).",
        *(f"  {x}" for x in espacios),
        "",
        f"Defectos conocidos que siguen fallando ({len(detalle)}):",
        *detalle,
    ]
    INFORME.write_text("\n".join(informe) + "\n", encoding="utf-8")
    print(informe[0])
    assert not nuevos, f"{len(nuevos)} fallos nuevos; detalle en {INFORME}"
