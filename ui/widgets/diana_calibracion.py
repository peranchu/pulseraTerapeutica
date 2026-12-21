"""
Componente visual de la diana cinemática 2D (ui/widgets/diana_calibracion.py).

Renderiza una esfera interactiva que muestra en tiempo real:
- La inclinación actual de la muñeca en grados (Vertical y Horizontal).
- La posición normalizada del puntero dentro del rango calibrado del paciente.
- Un anillo central dinámico proporcional al porcentaje de zona muerta activo.
- Los límites máximos configurados en los cuatro puntos cardinales (↑ ↓ ← →) y
  botones exteriores para fijar cada tope individualmente al instante.
"""

import flet as ft
from ui.theme import BG_SUBCARD, BORDER_SUBTLE, ACCENT_CYAN, ACCENT_AMBER, TEXT_MUTED


class DianaCalibracion:
    """
    Widget autónomo de visualización 2D y captura cardinal de rangos articulares.
    """

    def __init__(self, cinematica, on_capturar_tope_cb):
        """
        Inicializa los elementos gráficos de la diana en estado desconectado (gris).

        Args:
            cinematica (ProcesadorCinematico): Instancia del motor cinemático que provee
                ángulos, topes y coordenadas normalizadas.
            on_capturar_tope_cb (Callable[[str], None]): Función callback invocada al
                pulsar cualquiera de los botones cardinales ('ARRIBA', 'ABAJO', 'IZQUIERDA', 'DERECHA').
        """
        self.cinematica = cinematica
        self.on_capturar_tope_cb = on_capturar_tope_cb

        # Cabecera superior con título y telemetría numérica en grados
        self.txt_titulo = ft.Text(
            "VISTA PREVIA EN TIEMPO REAL",
            size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )
        self.txt_grados_v = ft.Text(
            "V: --.-°",
            size=14, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_grados_h = ft.Text(
            "H: --.-°",
            size=14, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )

        # Etiquetas interiores situadas en los bordes de la diana con los topes activos
        self.txt_tope_arr = ft.Text(
            f"↑ {cinematica.tope_arriba:.0f}°",
            size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_tope_aba = ft.Text(
            f"↓ {abs(cinematica.tope_abajo):.0f}°",
            size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_tope_izq = ft.Text(
            f"← {abs(cinematica.tope_izquierda):.0f}°",
            size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_tope_der = ft.Text(
            f"→ {cinematica.tope_derecha:.0f}°",
            size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )

        # Botones exteriores alrededor de la diana para fijar cada tope individualmente
        estilo_gris = self._estilo_fijar(TEXT_MUTED)
        self.btn_tope_arr = ft.OutlinedButton(
            "Fijar ↑", height=28, disabled=True,
            tooltip="Fijar límite superior con la inclinación actual",
            style=estilo_gris,
            on_click=lambda e: self.on_capturar_tope_cb("ARRIBA")
        )
        self.btn_tope_aba = ft.OutlinedButton(
            "Fijar ↓", height=28, disabled=True,
            tooltip="Fijar límite inferior con la inclinación actual",
            style=estilo_gris,
            on_click=lambda e: self.on_capturar_tope_cb("ABAJO")
        )
        self.btn_tope_izq = ft.OutlinedButton(
            "Fijar ←", height=28, disabled=True,
            tooltip="Fijar límite izquierdo con la inclinación actual",
            style=estilo_gris,
            on_click=lambda e: self.on_capturar_tope_cb("IZQUIERDA")
        )
        self.btn_tope_der = ft.OutlinedButton(
            "Fijar →", height=28, disabled=True,
            tooltip="Fijar límite derecho con la inclinación actual",
            style=estilo_gris,
            on_click=lambda e: self.on_capturar_tope_cb("DERECHA")
        )
        # Anillo central concéntrico que representa visualmente el umbral de zona muerta
        diametro_zm = max(0, int(cinematica.zona_muerta * 220))
        self.circulo_zona_muerta = ft.Container(
            width=diametro_zm,
            height=diametro_zm,
            border_radius=diametro_zm // 2,
            bgcolor="#161B22",
            border=ft.Border.all(1.5, BORDER_SUBTLE),
            opacity=0.45,
            visible=diametro_zm > 0
        )

        # Cruceta de referencia (acotada para no solaparse con las etiquetas numéricas)
        self.linea_vertical = ft.Container(width=2, height=195, border_radius=1, bgcolor=BORDER_SUBTLE)
        self.linea_horizontal = ft.Container(width=155, height=2, border_radius=1, bgcolor=BORDER_SUBTLE)

        # Puntero circular móvil que refleja la posición normalizada (-1.0 a +1.0)
        self.punto_cursor = ft.Container(
            width=26, height=26, border_radius=13,
            bgcolor=TEXT_MUTED, border=ft.Border.all(2, BORDER_SUBTLE),
            opacity=0.35
        )
        self.capa_cursor = ft.Container(content=self.punto_cursor, alignment=ft.Alignment(0, 0), expand=True)

    @staticmethod
    def _estilo_fijar(color: str) -> ft.ButtonStyle:
        """
        Genera un estilo uniforme para los botones cardinales de captura rápida.

        Args:
            color (str): Código hexadecimal del color del texto del botón.

        Returns:
            ft.ButtonStyle: Estilo configurado con bordes redondeados y fondo oscuro.
        """
        return ft.ButtonStyle(
            bgcolor=BG_SUBCARD,
            color=color,
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
            shape=ft.RoundedRectangleBorder(radius=8),
            side=ft.BorderSide(1, BORDER_SUBTLE)
        )

    def construir(self) -> ft.Column:
        """
        Ensambla la cabecera de telemetría y la diana rodeada por sus botones cardinales.

        Returns:
            ft.Column: Contenedor vertical listo para insertarse en la vista.
        """
        diana = ft.Container(
            width=260, height=260, border_radius=130, bgcolor=BG_SUBCARD,
            border=ft.Border.all(2, BORDER_SUBTLE),
            content=ft.Stack(
                controls=[
                    ft.Container(
                        alignment=ft.Alignment.CENTER,
                        content=ft.Container(width=155, height=155, border_radius=78, border=ft.Border.all(1, "#21262D"))
                    ),
                    ft.Container(alignment=ft.Alignment.CENTER, content=self.circulo_zona_muerta),
                    ft.Container(alignment=ft.Alignment.CENTER, content=self.linea_vertical),
                    ft.Container(alignment=ft.Alignment.CENTER, content=self.linea_horizontal),
                    ft.Container(alignment=ft.Alignment.TOP_CENTER, padding=8, content=self.txt_tope_arr),
                    ft.Container(alignment=ft.Alignment.BOTTOM_CENTER, padding=8, content=self.txt_tope_aba),
                    ft.Container(alignment=ft.Alignment.CENTER_LEFT, padding=10, content=self.txt_tope_izq),
                    ft.Container(alignment=ft.Alignment.CENTER_RIGHT, padding=10, content=self.txt_tope_der),
                    self.capa_cursor,
                ]
            )
        )

        panel_diana = ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
            controls=[
                self.btn_tope_arr,
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8,
                    controls=[self.btn_tope_izq, diana, self.btn_tope_der]
                ),
                self.btn_tope_aba,
            ]
        )

        return ft.Column(
            spacing=10,
            controls=[
                ft.Row(
                    controls=[self.txt_titulo, ft.Row(controls=[self.txt_grados_v, self.txt_grados_h], spacing=12)],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN
                ),
                ft.Container(content=panel_diana, alignment=ft.Alignment.CENTER),
            ]
        )
    def set_conectado(self, estado: bool):
        """
        Alterna el estado visual de la diana entre activo (a todo color) y desconectado (en gris).

        Args:
            estado (bool): True si existe conexión BLE activa; False en caso contrario.
        """
        deshabilitado = not estado
        for btn in (self.btn_tope_arr, self.btn_tope_aba, self.btn_tope_izq, self.btn_tope_der):
            btn.disabled = deshabilitado

        if estado:
            self.btn_tope_arr.style = self._estilo_fijar(ACCENT_CYAN)
            self.btn_tope_aba.style = self._estilo_fijar(ACCENT_CYAN)
            self.btn_tope_izq.style = self._estilo_fijar(ACCENT_AMBER)
            self.btn_tope_der.style = self._estilo_fijar(ACCENT_AMBER)

            self.txt_grados_v.color = ACCENT_CYAN
            self.txt_grados_h.color = ACCENT_AMBER
            self.txt_tope_arr.color = ACCENT_CYAN
            self.txt_tope_aba.color = ACCENT_CYAN
            self.txt_tope_izq.color = ACCENT_AMBER
            self.txt_tope_der.color = ACCENT_AMBER

            self.circulo_zona_muerta.bgcolor = "#1F2937"
            self.circulo_zona_muerta.border = ft.Border.all(1.5, ACCENT_CYAN)
            self.linea_vertical.bgcolor = ACCENT_CYAN
            self.linea_horizontal.bgcolor = ACCENT_AMBER

            self.punto_cursor.bgcolor = ACCENT_CYAN
            self.punto_cursor.border = ft.Border.all(3, "#FFFFFF")
            self.punto_cursor.shadow = ft.BoxShadow(blur_radius=12, color=ACCENT_CYAN)
            self.punto_cursor.opacity = 1.0
        else:
            estilo_gris = self._estilo_fijar(TEXT_MUTED)
            for btn in (self.btn_tope_arr, self.btn_tope_aba, self.btn_tope_izq, self.btn_tope_der):
                btn.style = estilo_gris

            self.txt_grados_v.value = "V: --.-°"
            self.txt_grados_h.value = "H: --.-°"
            self.txt_grados_v.color = TEXT_MUTED
            self.txt_grados_h.color = TEXT_MUTED
            self.txt_tope_arr.color = TEXT_MUTED
            self.txt_tope_aba.color = TEXT_MUTED
            self.txt_tope_izq.color = TEXT_MUTED
            self.txt_tope_der.color = TEXT_MUTED

            self.circulo_zona_muerta.bgcolor = "#161B22"
            self.circulo_zona_muerta.border = ft.Border.all(1.5, BORDER_SUBTLE)
            self.linea_vertical.bgcolor = BORDER_SUBTLE
            self.linea_horizontal.bgcolor = BORDER_SUBTLE

            self.punto_cursor.bgcolor = TEXT_MUTED
            self.punto_cursor.border = ft.Border.all(2, BORDER_SUBTLE)
            self.punto_cursor.shadow = None
            self.punto_cursor.opacity = 0.35
            self.capa_cursor.alignment = ft.Alignment(0, 0)

    def actualizar_visibilidad_ejes(self, modo: str):
        """
        Muestra u oculta ejes, etiquetas y botones exteriores según el modo de trabajo seleccionado.

        Args:
            modo (str): Modo activo ('2D', 'VERTICAL' o 'HORIZONTAL').
        """
        ver_v = modo in ("2D", "VERTICAL")
        ver_h = modo in ("2D", "HORIZONTAL")

        self.linea_vertical.visible = ver_v
        self.txt_tope_arr.visible = ver_v
        self.txt_tope_aba.visible = ver_v
        self.btn_tope_arr.visible = ver_v
        self.btn_tope_aba.visible = ver_v

        self.linea_horizontal.visible = ver_h
        self.txt_tope_izq.visible = ver_h
        self.txt_tope_der.visible = ver_h
        self.btn_tope_izq.visible = ver_h
        self.btn_tope_der.visible = ver_h

    def actualizar_zona_muerta(self, zona_muerta: float):
        """
        Redimensiona el anillo central de zona muerta de forma proporcional al umbral configurado.

        Args:
            zona_muerta (float): Fracción normalizada de zona muerta (0.0 a 0.35).
        """
        diametro = max(0, int(zona_muerta * 220))
        self.circulo_zona_muerta.width = diametro
        self.circulo_zona_muerta.height = diametro
        self.circulo_zona_muerta.border_radius = diametro // 2
        self.circulo_zona_muerta.visible = diametro > 0

    def actualizar_etiquetas_topes(self):
        """Sincroniza los textos interiores de grados (↑ ↓ ← →) con los límites de la cinemática."""
        self.txt_tope_arr.value = f"↑ {self.cinematica.tope_arriba:.0f}°"
        self.txt_tope_aba.value = f"↓ {abs(self.cinematica.tope_abajo):.0f}°"
        self.txt_tope_izq.value = f"← {abs(self.cinematica.tope_izquierda):.0f}°"
        self.txt_tope_der.value = f"→ {self.cinematica.tope_derecha:.0f}°"

    def actualizar_cursor(self, grabando: bool = False):
        """
        Actualiza a alta frecuencia las lecturas numéricas en grados y la posición del puntero.

        Args:
            grabando (bool): Si es True, actualiza también en vivo las etiquetas de topes máximos.
        """
        self.txt_grados_v.value = f"V: {self.cinematica.grados_vertical:+05.1f}°"
        self.txt_grados_h.value = f"H: {self.cinematica.grados_horizontal:+05.1f}°"
        if grabando:
            self.actualizar_etiquetas_topes()
        self.capa_cursor.alignment = ft.Alignment(self.cinematica.horizontal_norm, -self.cinematica.vertical_norm)
