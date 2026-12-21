"""
Componente Visual del Radar Sonoro Adaptativo (ui/actividades/radar_sonoro/radar_canvas_ui.py).

Dibuja el espacio interactivo 2D/1D donde el musicoterapeuta coloca el sonido oculto
y donde se visualiza en tiempo real:
- El rectángulo de movilidad accesible adaptado al rango calibrado del paciente.
- Los anillos concéntricos de referencia espacial y ejes cartesianos.
- El punto objetivo (`🎯`) ocultable al paciente y posicionable mediante clic directo.
- El cursor de la muñeca del paciente y una barra de proximidad ("Frío -> Caliente").
"""

import flet as ft
from ui.actividades.radar_sonoro.radar_motor import MotorRadarSonoro
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, TEXT_MUTED
)

TAMANO_RADAR = 320.0
RADIO_CURSOR = 11.0
RADIO_DIANA = 16.0

class PanelRadarSonoro:
    """
    Lienzo visual del radar espacial adaptativo y tarjetas de métricas de búsqueda.

    Attributes:
        motor (MotorRadarSonoro): Instancia del motor espacial y de audio.
        conectado (bool): Estado de conexión BLE para atenuar o iluminar controles.
        mostrar_objetivo (bool): Si True, muestra el punto objetivo en pantalla; si False, lo oculta.
        on_colocar_manual (callable | None): Callback invocado al hacer clic en el radar `(x_norm, y_norm)`.
    """

    def __init__(self, motor: MotorRadarSonoro, on_colocar_manual=None):
        """
        Inicializa los elementos gráficos del radar, barra de proximidad y KPIs.

        Args:
            motor (MotorRadarSonoro): Motor matemático y de audio de la actividad.
            on_colocar_manual (callable | None): Función `fn(x_norm, y_norm)` al pulsar el radar.
        """
        self.motor = motor
        self.conectado = False
        self.mostrar_objetivo = True
        self.on_colocar_manual = on_colocar_manual

        self.lbl_titulo = ft.Text(
            "RADAR ESPACIAL ADAPTATIVO (CLIC PARA COLOCAR SONIDO)",
            size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )

        # Rectángulo que delimita el rango articular accesible calibrado del paciente
        self.zona_accesible = ft.Container(
            width=TAMANO_RADAR * 0.85,
            height=TAMANO_RADAR * 0.85,
            left=(TAMANO_RADAR * (1 - 0.85)) / 2,
            top=(TAMANO_RADAR * (1 - 0.85)) / 2,
            border_radius=12,
            bgcolor="#162232",
            border=ft.Border.all(1.5, ACCENT_CYAN),
        )

        # Marcador visual del objetivo sonoro oculto (configurable por el terapeuta)
        self.marcador_objetivo = ft.Container(
            width=RADIO_DIANA * 2,
            height=RADIO_DIANA * 2,
            border_radius=RADIO_DIANA,
            bgcolor="#33FBBF24",
            border=ft.Border.all(2, ACCENT_AMBER),
            alignment=ft.Alignment.CENTER,
            content=ft.Text("🎯", size=14),
            visible=True,
        )

        # Cursor en tiempo real de la posición de la muñeca del paciente
        self.cursor_paciente = ft.Container(
            width=RADIO_CURSOR * 2,
            height=RADIO_CURSOR * 2,
            border_radius=RADIO_CURSOR,
            bgcolor=ACCENT_CYAN,
            border=ft.Border.all(2, "#FFFFFF"),
        )

        self.barra_proximidad = ft.ProgressBar(
            value=0.0, height=10, border_radius=6, color=ACCENT_CYAN, bgcolor=BG_SUBCARD
        )
        self.txt_estado_guia = ft.Text(
            "Pulsa 'INICIAR BÚSQUEDA' y mueve la muñeca para localizar el sonido",
            size=12, color=TEXT_MUTED
        )
        self.txt_proximidad_pct = ft.Text(
            "0 %", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_encontrados = ft.Text(
            "0", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_reticula_info = ft.Text(
            "Área activa: 85 % x 85 %", size=11, color=TEXT_MUTED
        )
    def construir(self) -> ft.Container:
        """
        Ensambla el lienzo interactivo del radar (anillos, ejes, zona adaptativa, objetivo y cursor)
        junto con la barra de cercanía y las tarjetas de KPIs.

        Returns:
            ft.Container: Tarjeta completa del panel derecho de la actividad.
        """
        centro = TAMANO_RADAR / 2

        anillo_ext = ft.Container(
            width=TAMANO_RADAR - 16, height=TAMANO_RADAR - 16, left=8, top=8,
            border_radius=(TAMANO_RADAR - 16) / 2, border=ft.Border.all(1, BORDER_SUBTLE)
        )
        anillo_med = ft.Container(
            width=TAMANO_RADAR * 0.55, height=TAMANO_RADAR * 0.55,
            left=(TAMANO_RADAR * 0.45) / 2, top=(TAMANO_RADAR * 0.45) / 2,
            border_radius=(TAMANO_RADAR * 0.55) / 2, border=ft.Border.all(1, BORDER_SUBTLE)
        )
        eje_h = ft.Container(width=TAMANO_RADAR, height=1, left=0, top=centro, bgcolor=BORDER_SUBTLE)
        eje_v = ft.Container(width=1, height=TAMANO_RADAR, left=centro, top=0, bgcolor=BORDER_SUBTLE)

        stack_radar = ft.Stack(
            width=TAMANO_RADAR,
            height=TAMANO_RADAR,
            controls=[
                self.zona_accesible,
                anillo_ext,
                anillo_med,
                eje_h,
                eje_v,
                self.marcador_objetivo,
                self.cursor_paciente,
            ]
        )

        detector_clics = ft.GestureDetector(
            content=ft.Container(
                width=TAMANO_RADAR, height=TAMANO_RADAR, border_radius=16,
                bgcolor="#0D1117", border=ft.Border.all(1, BORDER_SUBTLE),
                content=stack_radar
            ),
            on_tap_down=self._manejar_clic_radar,
        )

        self.refrescar_geometria_reticula()
        self.actualizar_cursor_visual(0.0, 0.0, "#38BDF8")

        return ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                controls=[
                    self.lbl_titulo,
                    detector_clics,
                    self.txt_reticula_info,
                    ft.Column(spacing=4, controls=[self.barra_proximidad, self.txt_estado_guia]),
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Container(
                                expand=1, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
                                    controls=[ft.Text("PROXIMIDAD", size=10, color=TEXT_MUTED), self.txt_proximidad_pct]
                                )
                            ),
                            ft.Container(
                                expand=1, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
                                    controls=[ft.Text("ENCONTRADOS", size=10, color=TEXT_MUTED), self.txt_encontrados]
                                )
                            ),
                        ]
                    )
                ]
            )
        )

    def _manejar_clic_radar(self, e: ft.TapEvent):
        """
        Traduce un clic del terapeuta sobre el radar a coordenadas normalizadas `[-1.0, 1.0]`
        y notifica al controlador para colocar allí el objetivo sonoro.
        """
        if not self.conectado or self.on_colocar_manual is None:
            return
        mitad = TAMANO_RADAR / 2.0
        x_norm = max(-1.0, min(1.0, (e.local_position.x - mitad) / mitad))
        y_norm = max(-1.0, min(1.0, (mitad - e.local_position.y) / mitad))
        self.on_colocar_manual(x_norm, y_norm)

    def refrescar_geometria_reticula(self):
        """
        Actualiza el tamaño del rectángulo accesible del paciente y recoloca el icono
        del objetivo (`🎯`) en pantalla según `motor.limite_x` y `motor.limite_y`.
        """
        ancho = max(28.0, TAMANO_RADAR * self.motor.limite_x)
        alto = max(28.0, TAMANO_RADAR * self.motor.limite_y)
        self.zona_accesible.width = ancho
        self.zona_accesible.height = alto
        self.zona_accesible.left = (TAMANO_RADAR - ancho) / 2.0
        self.zona_accesible.top = (TAMANO_RADAR - alto) / 2.0

        mitad = TAMANO_RADAR / 2.0
        px = mitad + (self.motor.objetivo_x * mitad) - RADIO_DIANA
        py = mitad - (self.motor.objetivo_y * mitad) - RADIO_DIANA
        self.marcador_objetivo.left = max(0.0, min(TAMANO_RADAR - RADIO_DIANA * 2, px))
        self.marcador_objetivo.top = max(0.0, min(TAMANO_RADAR - RADIO_DIANA * 2, py))
        self.marcador_objetivo.visible = self.mostrar_objetivo

        self.txt_reticula_info.value = (
            f"Retícula accesible paciente: H ±{int(self.motor.limite_x * 100)} %  |  "
            f"V ±{int(self.motor.limite_y * 100)} %  ({self.motor.modo_espacio})"
        )

    def actualizar_cursor_visual(self, cursor_x: float, cursor_y: float, color_hex: str):
        """
        Desplaza el cursor de la muñeca en el radar y colorea el borde según cercanía.

        Args:
            cursor_x (float): Posición horizontal normalizada (`-1.0` a `1.0`).
            cursor_y (float): Posición vertical normalizada (`-1.0` a `1.0`).
            color_hex (str): Color guía actual (`#38BDF8` frío -> `#FBBF24` -> `#34D399` caliente).
        """
        mitad = TAMANO_RADAR / 2.0
        cx = mitad + (max(-1.0, min(1.0, cursor_x)) * mitad) - RADIO_CURSOR
        cy = mitad - (max(-1.0, min(1.0, cursor_y)) * mitad) - RADIO_CURSOR
        self.cursor_paciente.left = max(0.0, min(TAMANO_RADAR - RADIO_CURSOR * 2, cx))
        self.cursor_paciente.top = max(0.0, min(TAMANO_RADAR - RADIO_CURSOR * 2, cy))
        self.cursor_paciente.bgcolor = color_hex

    def actualizar_telemetria(self, eval_data: dict, cursor_x: float, cursor_y: float, progreso_captura: float):
        """
        Refresca barra de proximidad, porcentaje, color de guía y mensaje de estado en vivo.

        Args:
            eval_data (dict): Resultado devuelto por `motor.evaluar_proximidad()`.
            cursor_x (float): Posición horizontal normalizada de la muñeca.
            cursor_y (float): Posición vertical normalizada de la muñeca.
            progreso_captura (float): Progreso (`0.0` a `1.0`) de permanencia dentro de la diana.
        """
        prox = eval_data["proximidad"]
        color = eval_data["color_hex"]
        self.actualizar_cursor_visual(cursor_x, cursor_y, color)
        self.barra_proximidad.value = prox
        self.barra_proximidad.color = color
        self.txt_proximidad_pct.value = f"{int(prox * 100)} %"
        self.txt_proximidad_pct.color = color
        self.txt_encontrados.value = str(self.motor.objetivos_encontrados)

        if eval_data["en_diana"]:
            self.txt_estado_guia.value = f"¡EN EL BLANCO! Mantén la posición ({int(progreso_captura * 100)} %)..."
            self.txt_estado_guia.color = ACCENT_GREEN
        elif prox >= 0.80:
            self.txt_estado_guia.value = "🔥 ¡Muy caliente! Estás casi encima del sonido"
            self.txt_estado_guia.color = ACCENT_GREEN
        elif prox >= 0.45:
            self.txt_estado_guia.value = "🌤️ Templado: sigue acercándote en esta dirección"
            self.txt_estado_guia.color = ACCENT_AMBER
        else:
            self.txt_estado_guia.value = "❄️ Frío: explora el espacio buscando mayor pulso y luz"
            self.txt_estado_guia.color = "#38BDF8"

    def set_conectado(self, estado: bool):
        """Atenúa o ilumina los textos y controles según el estado del enlace BLE."""
        self.conectado = estado
        self.lbl_titulo.color = ACCENT_CYAN if estado else TEXT_MUTED
        self.txt_proximidad_pct.color = ACCENT_CYAN if estado else TEXT_MUTED
        self.txt_encontrados.color = ACCENT_GREEN if estado else TEXT_MUTED
        self.zona_accesible.border = ft.Border.all(1.5, ACCENT_CYAN if estado else BORDER_SUBTLE)
