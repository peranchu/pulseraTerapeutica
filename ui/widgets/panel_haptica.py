"""
Subtarjeta reutilizable para pruebas de vibración háptica y LED RGB (ui/widgets/panel_haptica.py).

Permite al terapeuta seleccionar un efecto de la ROM del controlador DRV2605L y un color
para los LEDs WS2812B, disparando pulsos de prueba (cmd BLE 0x01) o fijando iluminación
ambiental continua (cmd BLE 0x03) en la pulsera, y sincronizando ambos ajustes con el
perfil del paciente.
"""

import flet as ft
from ui.theme import BG_SUBCARD, BORDER_SUBTLE, ACCENT_AMBER, TEXT_MUTED, EFECTOS_HAPTICOS, COLORES_LED


class PanelHaptica:
    """
    Controlador de la subtarjeta de respuesta háptica (DRV2605L) e iluminación (WS2812B).
    """

    def __init__(self, cinematica, ble, titulo: str = "4. RESPUESTA HÁPTICA Y LED (PULSERA)"):
        """
        Inicializa los controles del panel háptico en estado deshabilitado (gris).

        Args:
            cinematica (ProcesadorCinematico): Referencia para almacenar el efecto y color del perfil.
            ble (GestorBLE): Cliente Bluetooth Low Energy para enviar tramas binarias de control.
            titulo (str, opcional): Encabezado de la subtarjeta (personalizable según la vista).
        """
        self.cinematica = cinematica
        self.ble = ble

        if not hasattr(self.cinematica, "color_led"):
            self.cinematica.color_led = "Cian Terapia"

        self.lbl_titulo = ft.Text(titulo, size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.dd_efecto_haptico = ft.Dropdown(
            label="Efecto vibración (DRV2605L)",
            expand=True,
            disabled=True,
            border_color=BORDER_SUBTLE,
            text_size=13,
            value=str(self.cinematica.efecto_haptico),
            options=[ft.dropdown.Option(key=k, text=txt) for k, txt in EFECTOS_HAPTICOS],
            on_select=self._al_cambiar_efecto
        )
        self.dd_color_led = ft.Dropdown(
            label="Color LED (WS2812B)",
            width=165,
            disabled=True,
            border_color=BORDER_SUBTLE,
            text_size=13,
            value=self.cinematica.color_led,
            options=[ft.dropdown.Option(c) for c in COLORES_LED.keys()],
            on_select=self._al_cambiar_color
        )
        self.btn_probar_pulso = ft.FilledButton(
            "Probar Pulso",
            icon=ft.Icons.VIBRATION,
            height=42,
            disabled=True,
            style=ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._on_probar_pulso
        )
        self.btn_luz_fija = ft.OutlinedButton(
            "Fijar Luz",
            icon=ft.Icons.LIGHTBULB_OUTLINE,
            height=42,
            disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._on_fijar_luz
        )

    def construir(self) -> ft.Container:
        """
        Ensambla y devuelve el contenedor visual de la subtarjeta háptica.

        Returns:
            ft.Container: Subtarjeta configurada con bordes y espaciado estándar.
        """
        return ft.Container(
            padding=12, border_radius=12, bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                controls=[
                    self.lbl_titulo,
                    ft.Row(controls=[self.dd_efecto_haptico, self.dd_color_led], spacing=8),
                    ft.Row(controls=[self.btn_probar_pulso, self.btn_luz_fija], spacing=8)
                ],
                spacing=8
            )
        )

    def set_conectado(self, estado: bool):
        """
        Activa a todo color o atenúa en gris los controles hápticos y de iluminación.

        Args:
            estado (bool): True si la pulsera está conectada por BLE; False en caso contrario.
        """
        deshabilitado = not estado
        self.dd_efecto_haptico.disabled = deshabilitado
        self.dd_color_led.disabled = deshabilitado
        self.btn_probar_pulso.disabled = deshabilitado
        self.btn_luz_fija.disabled = deshabilitado

        if estado:
            self.lbl_titulo.color = ACCENT_AMBER
            self.btn_probar_pulso.style = ft.ButtonStyle(
                bgcolor=ACCENT_AMBER, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8)
            )
        else:
            self.lbl_titulo.color = TEXT_MUTED
            self.btn_probar_pulso.style = ft.ButtonStyle(
                bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8)
            )

    def sincronizar_perfil(self):
        """Actualiza los desplegables de efecto vibratorio y color LED tras cargar un perfil."""
        self.dd_efecto_haptico.value = str(self.cinematica.efecto_haptico)
        color = getattr(self.cinematica, "color_led", "Cian Terapia")
        self.dd_color_led.value = color if color in COLORES_LED else "Cian Terapia"

    def _al_cambiar_efecto(self, e):
        """Guarda el ID de efecto vibratorio seleccionado en el estado cinemático actual."""
        if self.dd_efecto_haptico.value:
            self.cinematica.efecto_haptico = int(self.dd_efecto_haptico.value)

    def _al_cambiar_color(self, e):
        """Guarda el color LED seleccionado en el estado cinemático actual."""
        if self.dd_color_led.value:
            self.cinematica.color_led = self.dd_color_led.value

    async def _on_probar_pulso(self, e):
        """Envía por BLE la orden 0x01 para ejecutar un pulso háptico y destello RGB inmediato."""
        efecto = int(self.dd_efecto_haptico.value or 1)
        r, g, b = COLORES_LED.get(self.dd_color_led.value, (56, 189, 248))
        await self.ble.enviar_orden(cmd=0x01, efecto=efecto, bpm=0, r=r, g=g, b=b)

    async def _on_fijar_luz(self, e):
        """Envía por BLE la orden 0x03 para mantener encendido el LED en el color elegido."""
        r, g, b = COLORES_LED.get(self.dd_color_led.value, (56, 189, 248))
        await self.ble.enviar_orden(cmd=0x03, efecto=0, bpm=0, r=r, g=g, b=b)
