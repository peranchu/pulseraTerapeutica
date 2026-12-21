"""
Subtarjeta reutilizable para configuración y prueba de salida MIDI (ui/widgets/panel_midi.py).

Gestiona el descubrimiento de puertos virtuales (como loopMIDI), la selección del canal
MIDI (Ch 1–16) y el envío de un acorde de verificación hacia el DAW.
"""

import flet as ft
from ui.theme import BG_SUBCARD, BORDER_SUBTLE, ACCENT_CYAN, ACCENT_GREEN, ACCENT_RED, TEXT_MUTED


class PanelMidi:
    """
    Controlador de selección de puerto virtual MIDI, canal y prueba sonora hacia el DAW.
    """

    def __init__(self, page: ft.Page, midi, titulo: str = "5. SALIDA MIDI (DAW / LOOPMIDI)"):
        """
        Inicializa los controles MIDI en estado inactivo hasta que haya conexión BLE.

        Args:
            page (ft.Page): Página principal de Flet para refrescar cambios de estado.
            midi (GestorMIDI): Instancia del controlador de salida MIDI.
            titulo (str, opcional): Encabezado de la subtarjeta.
        """
        self.page = page
        self.midi = midi
        self.conectado_ble = False

        self.lbl_titulo = ft.Text(titulo, size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.dd_puerto_midi = ft.Dropdown(
            label="Puerto MIDI (loopMIDI / DAW)",
            expand=True,
            disabled=True,
            border_color=BORDER_SUBTLE,
            text_size=13,
            on_select=self._on_seleccionar_puerto
        )
        self.dd_canal_midi = ft.Dropdown(
            label="Canal",
            width=95,
            disabled=True,
            border_color=BORDER_SUBTLE,
            text_size=13,
            value=str(self.midi.canal) if self.midi else "0",
            options=[ft.dropdown.Option(key=str(i), text=f"Ch {i + 1}") for i in range(16)],
            on_select=self._on_seleccionar_canal
        )
        self.btn_refrescar_midi = ft.IconButton(
            icon=ft.Icons.SYNC,
            tooltip="Actualizar lista de puertos MIDI",
            disabled=True,
            on_click=self._on_refrescar
        )
        self.btn_probar_midi = ft.OutlinedButton(
            "Probar DAW",
            icon=ft.Icons.PIANO,
            height=42,
            disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._on_probar
        )
        self.txt_estado_midi = ft.Text("● Sin puerto MIDI", size=12, color=TEXT_MUTED)
        self.sincronizar()

    def construir(self) -> ft.Container:
        """
        Ensambla y devuelve el contenedor visual de la subtarjeta MIDI.

        Returns:
            ft.Container: Subtarjeta lista para insertarse en cualquier vista.
        """
        self.sincronizar()
        return ft.Container(
            padding=12, border_radius=12, bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                controls=[
                    ft.Row(controls=[self.lbl_titulo, self.txt_estado_midi], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Row(controls=[self.dd_puerto_midi, self.dd_canal_midi, self.btn_refrescar_midi, self.btn_probar_midi], spacing=6)
                ],
                spacing=8
            )
        )

    def set_conectado(self, estado: bool):
        """
        Habilita o desactiva en gris los controles MIDI según el estado de conexión BLE.

        Args:
            estado (bool): True si la pulsera está enlazada; False si está desconectada.
        """
        self.conectado_ble = estado
        deshabilitado = not estado
        self.dd_puerto_midi.disabled = deshabilitado
        self.dd_canal_midi.disabled = deshabilitado
        self.btn_refrescar_midi.disabled = deshabilitado
        self.lbl_titulo.color = ACCENT_CYAN if estado else TEXT_MUTED
        self.sincronizar()

    def sincronizar(self):
        """Actualiza la lista de puertos disponibles del sistema y el indicador de estado."""
        if not self.midi:
            return
        puertos = self.midi.listar_puertos()
        self.dd_puerto_midi.options = [ft.dropdown.Option(key=str(dev_id), text=nombre) for dev_id, nombre in puertos]
        if self.midi.conectado and self.midi.puerto_id is not None:
            self.dd_puerto_midi.value = str(self.midi.puerto_id)
            self.btn_probar_midi.disabled = not self.conectado_ble
            self.txt_estado_midi.value = f"● Conectado: {self.midi.nombre_puerto} (Ch {self.midi.canal + 1})"
            self.txt_estado_midi.color = ACCENT_GREEN if self.conectado_ble else TEXT_MUTED
        else:
            self.dd_puerto_midi.value = None
            self.btn_probar_midi.disabled = True
            self.txt_estado_midi.value = "● Sin puerto MIDI"
            self.txt_estado_midi.color = ACCENT_RED if self.conectado_ble else TEXT_MUTED

    def _on_seleccionar_puerto(self, e):
        """Abre el puerto MIDI seleccionado por el usuario."""
        if self.midi and self.dd_puerto_midi.value is not None:
            self.midi.conectar_puerto(int(self.dd_puerto_midi.value))
            self.sincronizar()
            self.page.update()

    def _on_seleccionar_canal(self, e):
        """Actualiza el canal MIDI de salida (0–15 interno, Ch 1–16 visual)."""
        if self.midi and self.dd_canal_midi.value is not None:
            self.midi.canal = int(self.dd_canal_midi.value)
            self.sincronizar()
            self.page.update()

    def _on_refrescar(self, e):
        """Reescanea los puertos MIDI del sistema e intenta autoenlazar loopMIDI si no hay conexión."""
        if self.midi:
            if not self.midi.conectado:
                self.midi.autoconectar_loopmidi()
            self.sincronizar()
            self.page.update()

    def _on_probar(self, e):
        """Envía una tríada de Do Mayor (C4-E4-G4) al DAW como prueba de sonido."""
        if self.midi and self.midi.conectado:
            self.midi.tocar_notas((60, 64, 67), velocidad=100, duracion=0.45)

