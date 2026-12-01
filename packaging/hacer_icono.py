"""Genera el icono de la app (Fase 7): `icono.png` y `icono.ico`, junto a `ui/`.

Una sola idea, la de la app: un kanji con su furigana encima. Cuadrado oscuro redondeado, «文» en color papel y
«ぶん» en bermellón arriba. Se ejecuta a mano cuando se quiera cambiar el icono (solo hace falta Pillow; no es
dependencia de la app):

    python packaging/hacer_icono.py

Escribe `src/furiedit/ui/icono.png` (512×512, para el README y el instalador) y `src/furiedit/ui/icono.ico`
(16, 24, 32, 48, 64, 128, 256; el que llevan la ventana y el .exe).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "src" / "furiedit" / "ui"

# Los colores del editor (editor.css): papel, tinta y el bermellón del furigana.
PAPEL = (252, 251, 248, 255)
TINTA = (31, 31, 31, 255)
BERMELLON = (192, 57, 43, 255)
FUENTE = "C:/Windows/Fonts/BIZ-UDMinchoM.ttc"
TAMANOS_ICO = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def dibujar(lado: int = 1024) -> Image.Image:
    """El icono a un lado grande; luego se reduce a cada tamaño."""
    lienzo = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    pincel = ImageDraw.Draw(lienzo)
    radio = int(lado * 0.22)
    pincel.rounded_rectangle((0, 0, lado - 1, lado - 1), radius=radio, fill=TINTA)

    kanji = ImageFont.truetype(FUENTE, int(lado * 0.50), index=0)
    lectura = ImageFont.truetype(FUENTE, int(lado * 0.165), index=0)
    # La lectura arriba y el kanji debajo, con aire en los cuatro lados.
    pincel.text((lado * 0.5, lado * 0.275), "ぶん", font=lectura, fill=BERMELLON, anchor="mm")
    pincel.text((lado * 0.5, lado * 0.625), "文", font=kanji, fill=PAPEL, anchor="mm")
    return lienzo


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    grande = dibujar()
    grande.resize((512, 512), Image.LANCZOS).save(DESTINO / "icono.png")
    # El .ico con sus tamaños: Pillow los guarda con `sizes` (se reducen del grande, con LANCZOS).
    grande.save(DESTINO / "icono.ico", sizes=TAMANOS_ICO)
    print("Escritos:", DESTINO / "icono.png", "y", DESTINO / "icono.ico")


if __name__ == "__main__":
    main()
