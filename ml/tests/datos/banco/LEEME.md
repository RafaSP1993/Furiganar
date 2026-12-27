# Banco de pruebas de la 6i (tarea 6): partición congelada

Congelado el 2026-11-22 con `python ml/benchmark.py` (semilla 0). **No se rehace**: `ml/tests/test_benchmark.py` comprueba que, con los mismos datos, sale exactamente lo mismo. Plan de la 6i, §5.1; ADR-15.

## Archivos

| Archivo | Qué es | ¿Git? |
|---|---|---|
| `particion.tsv.gz` | Una fila por unidad (frase de Tanaka, obra de Aozora, documento de KWDLC y Wikipedia): `corpus, unidad, grupo, parte, pliegue`. Solo identificadores, sin texto | sí |
| `fugas.tsv` | Frases de Tanaka y Aozora iguales o casi iguales a una de los textos de las capas 4 y 5 | sí |
| `LEEME.md` | Este archivo | sí |
| `informe_*.md`, `resultados_*` | Informes y resultados de las pruebas (llevan frases de los corpus) | no |

## De dónde sale

- `examples.utf.gz`: sha256 309821b4e49a473f…
- `aozora_dataset.zip`: sha256 8df5aa0722686cf6…
- `kwdlc.zip`: sha256 00eac9263a948c97…
- `wikipedia.zip`: sha256 84747fab53c86ece…
- `candidatas_lexico.json.gz`: sha256 242239b900dbb50e…
- Textos vigilados (no pueden entrar en el entrenamiento): textos_control_propios.md, textos_control_prensa.md, texto_auditoria_noticia.md, lecturas_contexto.tsv, pegado_web_1.html, pegado_web_2.html, pegado_web_3.html, pegado_web_4.html.

## Reglas

- **Partes:** `train` (entrenar), `dev` (validar: elegir modelo, mínimo de ejemplos, hiperparámetros y umbral; capa 1), `test` (capa 2; en KWDLC y Wikipedia, también la medida aparte de la capa 3) y `excluido` (fuga: no se usa).
- **Tanaka:** 60/20/20 por grupos. Un grupo junta las frases iguales tras quitar signos y cambiar las cifras por # y las que comparten ≥ 70% de sus trigramas (Jaccard; MinHash con 32 funciones y comprobación exacta). Si una frase del grupo tiene fuga, todo el grupo queda excluido.
- **Aozora:** 60/20/20 por obras enteras (barajadas con la semilla y repartidas por número de frases). Una frase con fuga se salta al entrenar (`fugas.tsv`); su obra sigue en su parte.
- **KWDLC y Wikipedia:** su partición oficial por documento (KWDLC: `id/split_for_pas/train.id`, `dev.id` e `id/test.id`; Wikipedia: `id/train.id`, `dev.id` y `test.id`). Un documento con fuga, o la entrada de Wikipedia de una página pegada, queda excluido.
- **Pliegues:** 0..4, por grupo, obra o documento, solo en `train` y `dev`: la validación cruzada de la capa 1 para las palabras con pocos ejemplos.
- **Fuga:** frase igual tras normalizar (≥ 6 caracteres) o ≥ 80% de trigramas compartidos sobre la más larga (≥ 10 caracteres).

## Recuentos

| Corpus | train: unidades | dev: unidades | test: unidades | excluido: unidades | frases (train/dev/test) | puntos de decisión ≥ 10 (train/dev/test) |
|---|---|---|---|---|---|---|
| tanaka | 53.751 | 17.918 | 17.916 | 6 | 53.751/17.918/17.916 | 73.219/24.364/24.235 |
| aozora | 1.115 | 421 | 404 | 0 | 918.341/305.453/305.914 | 3.338.039/1.131.212/1.127.173 |
| kwdlc | 3.915 | 512 | 700 | 0 | — | 33.346/3.763/6.064 |
| wikipedia | 3.677 | 100 | 200 | 2 | — | 30.270/918/1.634 |

- Grupos de Tanaka: 88.291; con más de una frase: 1.167 (2.467 frases).
- Trozos ambiguos (≥ 10 por lectura en el léxico) con dos o más lecturas vistas: total 3.947; en train 3.900, dev 3.548 y test 3.591.
- Fugas en Tanaka y Aozora: 6 frases (`fugas.tsv`). Documentos excluidos: wikipedia: wiki00031163, wiki00058814; kwdlc: ninguno.
