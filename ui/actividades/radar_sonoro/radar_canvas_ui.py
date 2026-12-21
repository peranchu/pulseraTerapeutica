"""
Lienzo Visual Interactivo del Radar Sonoro (ui/actividades/radar_sonoro/radar_canvas_ui.py).

Dibuja el espacio terapéutico calibrado:
- Retícula de amplitud del paciente (límites H/V en tiempo real).
- Puntos sonoros persistentes (hasta 6) con halo de audición y diana de captura escalables.
- Cursor de la muñeca con anillo dinámico de progreso de permanencia al entrar en diana.
- Telemetría clínica: estado de silencio/audición, objetivo cercano, porcentaje de progreso y
  contador de descubiertos.
"""

import flet as ft
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, TEXT_MUTED
)


class PanelRadarSonoro:
    """Componente visual derecho que representa el espacio sonoro y el cursor del paciente."""

    TAM_LIENZO = 380
    RADIO_CURSOR = 11

    def __init__(self, motor, on_colocar_manual):
        """Inicializa el lienzo interactivo del radar y sus indicadores clínicos."""
        self.motor = motor
        self.on_colocar_manual = on_colocar_manual
        self.conectado = False
        self.mostrar_objetivo = True

        self.lbl_titulo = ft.Text(
            "ESPACIO CALIBRADO DE EXPLORACIÓN SONORA", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )
        self.txt_pista = ft.Text(
            "Clic en un nodo para seleccionarlo • Clic libre para mover el nodo activo",
            size=11, color=TEXT_MUTED
        )

        self.zona_paciente = ft.Container(
            border_radius=12,
            border=ft.Border.all(1.5, ACCENT_CYAN),
            bgcolor="#0D192B",
        )
        self.eje_h = ft.Container(height=1, bgcolor="#1E293B")
        self.eje_v = ft.Container(width=1, bgcolor="#1E293B")

        self.capa_objetivos = ft.Stack(width=self.TAM_LIENZO, height=self.TAM_LIENZO)

        self.anillo_progreso = ft.Container(
            width=36,
            height=36,
            border_radius=18,
            visible=False,
            border=ft.Border.all(2.5, ACCENT_GREEN),
            bgcolor="#1A34D399",
        )
        self.cursor_muneca = ft.Container(
            width=self.RADIO_CURSOR * 2,
            height=self.RADIO_CURSOR * 2,
            border_radius=self.RADIO_CURSOR,
            bgcolor=ACCENT_CYAN,
            border=ft.Border.all(2, "#FFFFFF"),
        )

        self.stack_radar = ft.Stack(
            width=self.TAM_LIENZO,
            height=self.TAM_LIENZO,
            controls=[
                self.zona_paciente,
                self.eje_h,
                self.eje_v,
                self.capa_objetivos,
                self.anillo_progreso,
                self.cursor_muneca,
            ],
        )

        self.detector_clics = ft.GestureDetector(
            content=ft.Container(
                width=self.TAM_LIENZO,
                height=self.TAM_LIENZO,
                border_radius=16,
                bgcolor="#090D16",
                border=ft.Border.all(1, BORDER_SUBTLE),
                content=self.stack_radar,
            ),
            on_tap_down=self._on_tap_lienzo,
        )

        self.txt_estado_zona = ft.Text("Silencio espacial", size=13, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.txt_objetivo_cercano = ft.Text("Nodo cercano: --", size=12, color=TEXT_MUTED)
        self.txt_descubiertos = ft.Text("Descubiertos: 0 / 1", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.barra_progreso_captura = ft.ProgressBar(value=0.0, height=6, color=ACCENT_GREEN, bgcolor=BG_SUBCARD)

    def construir(self) -> ft.Container:
        """Devuelve el contenedor completo del radar sonoro y su barra de telemetría."""
        self.refrescar_geometria_reticula()
        self.actualizar_cursor_visual(0.0, 0.0, TEXT_MUTED)

        panel_telemetria = ft.Container(
            width=self.TAM_LIENZO,
            padding=10,
            border_radius=10,
            bgcolor=BG_SUBCARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=6,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[self.txt_estado_zona, self.txt_descubiertos],
                    ),
                    self.txt_objetivo_cercano,
                    self.barra_progreso_captura,
                ],
            ),
        )

        return ft.Container(
            padding=16,
            border_radius=16,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    self.lbl_titulo,
                    self.txt_pista,
                    self.detector_clics,
                    panel_telemetria,
                ],
            ),
        )

    def _norm_a_px(self, x_norm: float, y_norm: float) -> tuple[float, float]:
        """Convierte coordenadas normalizadas `[-1, 1]` a píxeles del lienzo."""
        centro = self.TAM_LIENZO / 2.0
        escala = centro - 22.0
        px = centro + max(-1.0, min(1.0, x_norm)) * escala
        py = centro - max(-1.0, min(1.0, y_norm)) * escala
        return px, py

    def _px_a_norm(self, px: float, py: float) -> tuple[float, float]:
        """Convierte píxeles del lienzo a coordenadas normalizadas `[-1, 1]`."""
        centro = self.TAM_LIENZO / 2.0
        escala = centro - 22.0
        x_norm = max(-1.0, min(1.0, (px - centro) / escala))
        y_norm = max(-1.0, min(1.0, (centro - py) / escala))
        return x_norm, y_norm

    def refrescar_geometria_reticula(self):
        """Redibuja los límites calibrados y todos los nodos sonoros con sus halos y radios."""
        centro = self.TAM_LIENZO / 2.0
        escala = centro - 22.0

        ancho_zona = max(14.0, self.motor.limite_x * escala * 2.0)
        alto_zona = max(14.0, self.motor.limite_y * escala * 2.0)
        self.zona_paciente.width = ancho_zona
        self.zona_paciente.height = alto_zona
        self.zona_paciente.left = centro - ancho_zona / 2.0
        self.zona_paciente.top = centro - alto_zona / 2.0

        self.eje_h.width = ancho_zona
        self.eje_h.left = centro - ancho_zona / 2.0
        self.eje_h.top = centro

        self.eje_v.height = alto_zona
        self.eje_v.left = centro
        self.eje_v.top = centro - alto_zona / 2.0

        radio_cap_px = max(14.0, self.motor.radio_captura * escala)
        radio_aud_px = max(radio_cap_px + 10.0, self.motor.radio_audicion * escala)

        controles_nodos = []
        if self.mostrar_objetivo:
            for obj in self.motor.objetivos:
                ox, oy = self._norm_a_px(obj["x"], obj["y"])
                color_nodo = ACCENT_GREEN if obj.get("descubierto") else obj["color"]
                seleccionado = obj["id"] == self.motor.id_seleccionado
                es_audio = obj.get("sonido") is not None

                # Halo externo donde empieza a escucharse el sonido
                controles_nodos.append(
                    ft.Container(
                        width=radio_aud_px * 2.0,
                        height=radio_aud_px * 2.0,
                        border_radius=radio_aud_px,
                        left=ox - radio_aud_px,
                        top=oy - radio_aud_px,
                        border=ft.Border.all(1, color_nodo),
                        bgcolor="#0D38BDF8" if not es_audio else "#0DFBBF24",
                    )
                )

                # Círculo interno de captura
                controles_nodos.append(
                    ft.Container(
                        width=radio_cap_px * 2.0,
                        height=radio_cap_px * 2.0,
                        border_radius=radio_cap_px,
                        left=ox - radio_cap_px,
                        top=oy - radio_cap_px,
                        border=ft.Border.all(2.5 if seleccionado else 1.5, color_nodo),
                        bgcolor="#2434D399" if obj.get("descubierto") else "#1A38BDF8",
                        alignment=ft.Alignment.CENTER,
                        content=ft.Icon(
                            ft.Icons.GRAPHIC_EQ if es_audio else ft.Icons.MUSIC_NOTE,
                            size=16,
                            color=color_nodo,
                        ),
                    )
                )

                # Etiqueta con el nombre del nodo
                controles_nodos.append(
                    ft.Container(
                        left=max(4.0, min(self.TAM_LIENZO - 104.0, ox - 50.0)),
                        top=max(4.0, oy - radio_cap_px - 18.0),
                        width=100,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Text(
                            obj["nombre"],
                            size=10,
                            weight=ft.FontWeight.BOLD if seleccionado else ft.FontWeight.NORMAL,
                            color="#F8FAFC",
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    )
                )

        self.capa_objetivos.controls = controles_nodos
        total = len(self.motor.objetivos)
        desc = sum(1 for o in self.motor.objetivos if o.get("descubierto"))
        self.txt_descubiertos.value = f"Descubiertos: {desc} / {total}"

    def actualizar_cursor_visual(self, cx: float, cy: float, color: str, progreso_captura: float = 0.0):
        """Actualiza la posición del puntero de la muñeca y su anillo de permanencia."""
        px, py = self._norm_a_px(cx, cy)
        self.cursor_muneca.left = px - self.RADIO_CURSOR
        self.cursor_muneca.top = py - self.RADIO_CURSOR
        self.cursor_muneca.bgcolor = color

        if progreso_captura > 0.0:
            tam_anillo = 26.0 + progreso_captura * 22.0
            self.anillo_progreso.visible = True
            self.anillo_progreso.width = tam_anillo
            self.anillo_progreso.height = tam_anillo
            self.anillo_progreso.border_radius = tam_anillo / 2.0
            self.anillo_progreso.left = px - tam_anillo / 2.0
            self.anillo_progreso.top = py - tam_anillo / 2.0
        else:
            self.anillo_progreso.visible = False

    def actualizar_telemetria(self, eval_data: dict, cx: float, cy: float, progreso_captura: float):
        """Actualiza cursor, anillo de permanencia y textos clínicos en vivo."""
        color_hex = eval_data.get("color_hex", ACCENT_CYAN)
        self.actualizar_cursor_visual(cx, cy, color_hex, progreso_captura)

        obj = eval_data.get("objetivo_cercano")
        if obj is None:
            self.txt_estado_zona.value = "Sin puntos sonoros"
            self.txt_estado_zona.color = TEXT_MUTED
            self.txt_objetivo_cercano.value = "Añade notas MIDI o audios para explorar"
            self.barra_progreso_captura.value = 0.0
            return

        if eval_data.get("en_diana"):
            if obj.get("descubierto"):
                self.txt_estado_zona.value = "Sonido descubierto"
            else:
                pct = int(progreso_captura * 100)
                self.txt_estado_zona.value = f"Manteniendo en diana ({pct} %)"
            self.txt_estado_zona.color = ACCENT_GREEN
        elif eval_data.get("en_zona_audicion"):
            self.txt_estado_zona.value = "Dentro del halo sonoro"
            self.txt_estado_zona.color = ACCENT_AMBER
        else:
            self.txt_estado_zona.value = "Silencio espacial (fuera de halo)"
            self.txt_estado_zona.color = ACCENT_CYAN

        self.txt_objetivo_cercano.value = f"Nodo cercano: {obj['nombre']} (dist. {eval_data['distancia']:.2f})"
        self.barra_progreso_captura.value = 1.0 if obj.get("descubierto") else progreso_captura

        total = len(self.motor.objetivos)
        desc = sum(1 for o in self.motor.objetivos if o.get("descubierto"))
        self.txt_descubiertos.value = f"Descubiertos: {desc} / {total}"

    def set_conectado(self, estado: bool):
        """Atenúa o ilumina el radar según la conexión BLE."""
        self.conectado = estado
        self.lbl_titulo.color = ACCENT_CYAN if estado else TEXT_MUTED
        self.zona_paciente.border = ft.Border.all(1.5, ACCENT_CYAN if estado else TEXT_MUTED)
        if not estado:
            self.anillo_progreso.visible = False
            self.actualizar_cursor_visual(0.0, 0.0, TEXT_MUTED, 0.0)

    def _on_tap_lienzo(self, e: ft.TapEvent):
        """Traduce el toque en el lienzo a coordenadas normalizadas y notifica al controlador."""
        if not self.conectado:
            return
        x_norm, y_norm = self._px_a_norm(e.local_position.x, e.local_position.y)
        if self.on_colocar_manual:
            self.on_colocar_manual(x_norm, y_norm)

