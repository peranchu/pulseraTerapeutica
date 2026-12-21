"""
Lienzo Interactivo Multi-Objetivo del Radar Sonoro (ui/actividades/radar_sonoro/radar_canvas_ui.py).

Dibuja la retícula espacial calibrada del paciente y renderiza dinámicamente todos los
puntos sonoros sembrados en el espacio:
- Muestra el halo exterior de audición (`radio_audicion`) donde empieza a sonar el audio y el
  círculo interior de captura (`radio_captura`) ajustable en tiempo real con el slider.
- Diferencia visualmente los nodos con sonido grabado (`ft.Icons.GRAPHIC_EQ`) frente a los
  nodos de síntesis MIDI (`ft.Icons.MUSIC_NOTE`) y resalta el nodo seleccionado para moverlo.
"""

import flet as ft
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_GREEN, TEXT_MUTED
)


class PanelRadarSonoro:
    """Componente visual encargado del radar espacial multi-objetivo y la telemetría en vivo."""

    SIZE_LIENZO = 380

    def __init__(self, motor, on_colocar_manual):
        """Inicializa los indicadores de telemetría, la retícula adaptada y la capa de nodos."""
        self.motor = motor
        self.on_colocar_manual = on_colocar_manual
        self.mostrar_objetivo = True
        self._conectado = False

        self.lbl_titulo = ft.Text(
            "RADAR ESPACIAL MULTI-SONIDO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )
        self.badge_encontrados = ft.Container(
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
            border_radius=12,
            bgcolor=BG_SUBCARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Text("Descubiertos: 0 / 1", size=12, weight=ft.FontWeight.BOLD, color=ACCENT_GREEN),
        )

        self.zona_activa = ft.Container(
            bgcolor="#162238",
            border=ft.Border.all(1.5, ACCENT_CYAN),
            border_radius=12,
        )

        self.capa_objetivos = ft.Stack(width=self.SIZE_LIENZO, height=self.SIZE_LIENZO)

        self.aro_progreso = ft.Container(
            width=44, height=44, border_radius=22,
            border=ft.Border.all(3, ACCENT_GREEN),
            opacity=0.0,
        )
        self.punto_cursor = ft.Container(
            width=22, height=22, border_radius=11,
            bgcolor=ACCENT_CYAN,
            border=ft.Border.all(2.5, "#FFFFFF"),
        )
        self.grupo_cursor = ft.Stack(
            width=44, height=44,
            left=(self.SIZE_LIENZO / 2) - 22,
            top=(self.SIZE_LIENZO / 2) - 22,
            controls=[self.aro_progreso, ft.Container(left=11, top=11, content=self.punto_cursor)],
        )

        self.txt_proximidad = ft.Text(
            "Proximidad: -- %  |  Nodo cercano: --", size=14, weight=ft.FontWeight.BOLD, color="#F1F5F9"
        )
        self.barra_proximidad = ft.ProgressBar(
            value=0.0, color=ACCENT_CYAN, bgcolor=BG_SUBCARD, height=10, border_radius=5
        )
        self.txt_rango_activo = ft.Text(
            "Área adaptada: ±85% H  |  ±85% V", size=12, color=TEXT_MUTED
        )

    def construir(self) -> ft.Container:
        """Ensambla la tarjeta del radar interactivo con retícula, nodos diferenciados y telemetría."""
        mitad = self.SIZE_LIENZO / 2
        lienzo = ft.GestureDetector(
            on_tap_down=self._on_tap_lienzo,
            content=ft.Container(
                width=self.SIZE_LIENZO,
                height=self.SIZE_LIENZO,
                border_radius=16,
                bgcolor="#0B1220",
                border=ft.Border.all(1.5, BORDER_SUBTLE),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                content=ft.Stack(
                    controls=[
                        self.zona_activa,
                        ft.Container(left=mitad, top=0, width=1, height=self.SIZE_LIENZO, bgcolor=BORDER_SUBTLE),
                        ft.Container(left=0, top=mitad, width=self.SIZE_LIENZO, height=1, bgcolor=BORDER_SUBTLE),
                        self.capa_objetivos,
                        self.grupo_cursor,
                    ]
                ),
            ),
        )

        self.refrescar_geometria_reticula()

        return ft.Container(
            expand=1,
            padding=16,
            border_radius=16,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[self.lbl_titulo, self.badge_encontrados],
                    ),
                    lienzo,
                    self.txt_proximidad,
                    self.barra_proximidad,
                    self.txt_rango_activo,
                    ft.Text(
                        "Clic en un nodo para seleccionarlo; clic en el radar para moverlo. "
                        "Halo tenue = umbral inicio sonido.",
                        size=11, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER,
                    ),
                ],
            ),
        )

    def set_conectado(self, estado: bool):
        """Actualiza el color del título según el estado del enlace BLE."""
        self._conectado = estado
        self.lbl_titulo.color = ACCENT_CYAN if estado else TEXT_MUTED

    def refrescar_geometria_reticula(self):
        """
        Recalcula la zona accesible y redibuja cada objetivo con:
        - Halo exterior tenue (`radio_audicion`): umbral donde el audio empieza a sonar.
        - Círculo interior (`radio_captura`): zona de captura al 100 % de volumen.
        - Borde blanco si el nodo está seleccionado para moverlo.
        """
        mitad = self.SIZE_LIENZO / 2
        ancho_px = max(24.0, self.motor.limite_x * self.SIZE_LIENZO)
        alto_px = max(24.0, self.motor.limite_y * self.SIZE_LIENZO)

        self.zona_activa.left = mitad - (ancho_px / 2)
        self.zona_activa.top = mitad - (alto_px / 2)
        self.zona_activa.width = ancho_px
        self.zona_activa.height = alto_px

        total_nodos = len(self.motor.objetivos)
        descubiertos = sum(1 for o in self.motor.objetivos if o.get("descubierto"))
        self.badge_encontrados.content.value = f"Descubiertos: {descubiertos} / {total_nodos}"

        self.txt_rango_activo.value = (
            f"Área adaptada: ±{int(self.motor.limite_x * 100)}% H  |  "
            f"±{int(self.motor.limite_y * 100)}% V  |  Nodos: {total_nodos} / {self.motor.MAX_OBJETIVOS}"
        )

        controles_nodos = []
        if self.mostrar_objetivo:
            diam_diana = max(28.0, self.motor.radio_captura * self.SIZE_LIENZO)
            diam_audicion = max(diam_diana + 16.0, self.motor.radio_audicion * self.SIZE_LIENZO)

            for obj in self.motor.objetivos:
                ox_px = mitad + (obj["x"] * mitad)
                oy_px = mitad - (obj["y"] * mitad)
                es_audio_grabado = obj.get("sonido") is not None
                ya_descubierto = bool(obj.get("descubierto"))
                seleccionado = obj["id"] == self.motor.id_seleccionado
                color_nodo = ACCENT_GREEN if ya_descubierto else obj["color"]

                icono_tipo = ft.Icons.GRAPHIC_EQ if es_audio_grabado else ft.Icons.MUSIC_NOTE
                etiqueta_corta = obj["nombre"][:14] + ("…" if len(obj["nombre"]) > 14 else "")

                # 1. Halo exterior tenue que muestra dónde empieza a escucharse el sonido
                halo_audicion = ft.Container(
                    left=ox_px - (diam_audicion / 2),
                    top=oy_px - (diam_audicion / 2),
                    width=diam_audicion,
                    height=diam_audicion,
                    border_radius=diam_audicion / 2,
                    border=ft.Border.all(1, f"{color_nodo}44"),
                )

                # 2. Círculo interior de captura (se resalta con borde blanco si está seleccionado)
                halo_captura = ft.Container(
                    left=ox_px - (diam_diana / 2),
                    top=oy_px - (diam_diana / 2),
                    width=diam_diana,
                    height=diam_diana,
                    border_radius=diam_diana / 2,
                    bgcolor=f"{color_nodo}2B",
                    border=ft.Border.all(
                        2.5 if seleccionado else (2 if ya_descubierto else 1.5),
                        "#FFFFFF" if seleccionado else color_nodo,
                    ),
                    alignment=ft.Alignment(0, 0),
                    content=ft.Icon(icono_tipo, size=20, color=color_nodo),
                )

                # 3. Etiqueta con el nombre debajo del círculo de captura
                lbl_nodo = ft.Container(
                    left=max(4.0, min(self.SIZE_LIENZO - 104.0, ox_px - 50.0)),
                    top=min(self.SIZE_LIENZO - 20.0, oy_px + (diam_diana / 2) + 2),
                    width=100,
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text(
                        f"{'✓ ' if ya_descubierto else ''}{etiqueta_corta}",
                        size=10,
                        weight=ft.FontWeight.W_600,
                        color=color_nodo,
                        text_align=ft.TextAlign.CENTER,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                )
                controles_nodos.extend([halo_audicion, halo_captura, lbl_nodo])

        self.capa_objetivos.controls = controles_nodos

    def actualizar_cursor_visual(self, cx: float, cy: float, color_hex: str, progreso: float = 0.0):
        """Actualiza la posición de la muñeca en el lienzo y su anillo de captura."""
        mitad = self.SIZE_LIENZO / 2
        px = mitad + (cx * mitad)
        py = mitad - (cy * mitad)
        self.grupo_cursor.left = max(0.0, min(self.SIZE_LIENZO - 44.0, px - 22.0))
        self.grupo_cursor.top = max(0.0, min(self.SIZE_LIENZO - 44.0, py - 22.0))
        self.punto_cursor.bgcolor = color_hex
        self.aro_progreso.opacity = 1.0 if progreso > 0.05 else 0.0

    def actualizar_telemetria(self, eval_data: dict, cx: float, cy: float, progreso: float):
        """Refresca el cursor, la barra de proximidad y el nombre del nodo más cercano."""
        prox = eval_data["proximidad"]
        color_hex = eval_data["color_hex"]
        obj_cercano = eval_data.get("objetivo_cercano")
        nombre_cercano = obj_cercano["nombre"] if obj_cercano else "Ninguno"

        self.actualizar_cursor_visual(cx, cy, color_hex, progreso)
        self.txt_proximidad.value = f"Proximidad: {int(prox * 100)} %  |  Cercano: {nombre_cercano}"
        self.txt_proximidad.color = color_hex
        self.barra_proximidad.value = prox
        self.barra_proximidad.color = color_hex

    def _on_tap_lienzo(self, e: ft.TapEvent):
        """Convierte las coordenadas de clic del terapeuta a [-1.0, 1.0] para seleccionar o mover."""
        if not self._conectado:
            return
        mitad = self.SIZE_LIENZO / 2
        x_norm = (e.local_position.x - mitad) / mitad
        y_norm = (mitad - e.local_position.y) / mitad
        self.on_colocar_manual(x_norm, y_norm)

