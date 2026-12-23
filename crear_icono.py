"""
crear_icono.py
--------------
Genera `icon.ico` (multiresolución hasta 256x256) con el diseño del reloj inteligente
en azul cian (#38BDF8) sobre fondo oscuro (#0D1117) a juego con la cabecera de la app.
"""

from PIL import Image, ImageDraw

TAMANO = 512
img = Image.new("RGBA", (TAMANO, TAMANO), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# Fondo circular/cuadrado redondeado oscuro (#0D1117) con borde cian (#38BDF8)
draw.rounded_rectangle(
    [20, 20, TAMANO - 20, TAMANO - 20],
    radius=110,
    fill="#0D1117",
    outline="#38BDF8",
    width=18,
)

# Correas superior e inferior del reloj
cian = "#38BDF8"
draw.rounded_rectangle([196, 68, 316, 155], radius=24, fill=cian)
draw.rounded_rectangle([196, 357, 316, 444], radius=24, fill=cian)

# Caja circular del reloj
draw.ellipse([136, 136, 376, 376], fill="#161B22", outline=cian, width=22)

# Agujas del reloj (en blanco brillante para máximo contraste)
blanco = "#F1F5F9"
draw.line([256, 256, 256, 185], fill=blanco, width=18)  # Minutero
draw.line([256, 256, 305, 285], fill=cian, width=18)    # Horario
draw.ellipse([242, 242, 270, 270], fill=blanco)         # Eje central

# Guardar como .ico multiresolución para Windows
img.save(
    "icon.ico",
    format="ICO",
    sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
)
print("Icono 'icon.ico' generado correctamente.")
