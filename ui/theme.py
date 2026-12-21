"""
Constantes visuales y catálogos de hardware compartidos por toda la interfaz (ui/theme.py).

Centraliza la paleta cromática oscura de alto contraste para entornos clínicos y
los diccionarios/listas de referencia para el controlador háptico Texas Instruments
DRV2605L y los LEDs direccionables WS2812B integrados en la pulsera ESP32-S3.
"""

# ---------------------------------------------------------------------------
# PALETA DE COLORES CORPORATIVA (TEMA OSCURO CLÍNICO)
# ---------------------------------------------------------------------------
BG_APP        = "#0D1117"  # Fondo raíz de la ventana principal y texto oscuro sobre botones claros
BG_CARD       = "#161B22"  # Fondo de contenedores principales / tarjetas
BG_SUBCARD    = "#0D1117"  # Fondo de subtarjetas anidada y campos de entrada
BORDER_SUBTLE = "#30363D"  # Bordes divisorios y estados inactivos
ACCENT_CYAN   = "#38BDF8"  # Acento primario: eje vertical, zona muerta y estado activo
ACCENT_AMBER  = "#FBBF24"  # Acento secundario: eje horizontal y respuesta háptica
ACCENT_GREEN  = "#34D399"  # Confirmación positiva, perfiles guardados y conexión OK
ACCENT_RED    = "#F87171"  # Grabación activa, alertas y desconexión
TEXT_MUTED    = "#8B949E"  # Texto secundario y controles deshabilitados en gris

# ---------------------------------------------------------------------------
# CATÁLOGO DE EFECTOS HÁPTICOS (ROM INTERNA DEL DRV2605L)
# ---------------------------------------------------------------------------
# Cada tupla contiene: (ID_ROM_como_str, Etiqueta_descriptiva_para_UI)
EFECTOS_HAPTICOS = [
    ("1", "1 - Golpe firme (100%)"),
    ("4", "4 - Golpe medio (60%)"),
    ("6", "6 - Golpe suave (30%)"),
    ("10", "10 - Doble clic rápido"),
    ("14", "14 - Zumbido alerta"),
    ("16", "16 - Pulso largo suave"),
    ("47", "47 - Zumbido continuo 1s"),
    ("52", "52 - Latido doble"),
    ("118", "118 - Rampa creciente"),
]

# ---------------------------------------------------------------------------
# PREAJUSTES DE COLOR RGB PARA EL ARO LED (WS2812B)
# ---------------------------------------------------------------------------
# Diccionario que mapea nombres clínicos/terapéuticos a tuplas (R, G, B) de 8 bits
COLORES_LED = {
    "Cian Terapia": (56, 189, 248),
    "Verde Calma":  (52, 211, 153),
    "Ámbar Aviso":  (251, 191, 36),
    "Violeta":      (167, 139, 250),
    "Rojo Alerta":  (248, 113, 113),
    "Blanco Suave": (220, 220, 220),
    "Apagado":      (0, 0, 0),
}
