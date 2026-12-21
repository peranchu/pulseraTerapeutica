"""
Vista principal de Calibración y Monitorización (ui/monitor_view.py).

Orquesta las secciones clínicas de gestión de perfiles, calibración de rango articular
y ajuste de filtros cinemáticos, delegando la visualización 2D, las pruebas hápticas/LED
y el enlace MIDI en sus respectivos widgets modulares (`ui/widgets/`).
"""

import flet as ft
from core.perfiles import GestorPerfiles
from ui.theme import BG_CARD, BG_SUBCARD, BORDER_SUBTLE, ACCENT_CYAN, ACCENT_GREEN, ACCENT_RED, TEXT_MUTED
from ui.widgets.diana_calibracion import DianaCalibracion
from ui.widgets.panel_haptica import PanelHaptica
from ui.widgets.panel_midi import PanelMidi


class VistaCalibracion:
    """
    Controlador principal de la pestaña de Calibración.
    """

    def __init__(self, page: ft.Page, cinematica, cabecera, ble, midi=None):
        """
        Inicializa los controles clínicos y ensambla los widgets modulares de apoyo.

        Args:
            page (ft.Page): Página principal de Flet para refrescos de interfaz.
            cinematica (ProcesadorCinematico): Motor de cálculo cinemático y rangos.
            cabecera (CabeceraGlobal): Barra superior para sincronizar la lista de perfiles.
            ble (GestorBLE): Cliente Bluetooth Low Energy de la pulsera.
            midi (GestorMIDI, opcional): Controlador de salida MIDI hacia el DAW.
        """
        self.page = page
        self.cinematica = cinematica
        self.cabecera = cabecera
        self.ble = ble
        self.midi = midi
        self.grabando = False
        self.conectado = False

        # Instanciación de widgets modulares reutilizables
        self.diana = DianaCalibracion(cinematica, on_capturar_tope_cb=self._on_capturar_tope)
        self.panel_haptica = PanelHaptica(cinematica, ble)
        self.panel_midi = PanelMidi(page, midi)

        # Encabezados de sección (inician en gris hasta establecer enlace BLE)
        self.lbl_sec_1 = ft.Text("1. PERFIL DEL PACIENTE", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.lbl_sec_2 = ft.Text("2. RANGO DE MOVIMIENTO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.lbl_sec_3 = ft.Text("3. SENSIBILIDAD Y FILTROS", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)

        # Sección 1: Gestión de perfiles por paciente
        self.txt_nombre_paciente = ft.TextField(
            label="Nombre del paciente",
            hint_text="Ej. Lucía G.",
            expand=True,
            height=42,
            disabled=True,
            border_color=BORDER_SUBTLE,
            text_size=13,
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=4)
        )
        self.btn_guardar_perfil = ft.FilledButton(
            "Guardar",
            icon=ft.Icons.SAVE,
            height=42,
            disabled=True,
            style=ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._guardar_perfil
        )

        # Sección 2: Selección de ejes activos y captura de rango articular
        self.btn_eje_2d = ft.FilledButton(
            "2D Completo", height=36, disabled=True,
            on_click=lambda e: self._seleccionar_modo_ejes("2D")
        )
        self.btn_eje_v = ft.FilledButton(
            "Solo Vertical", height=36, disabled=True,
            on_click=lambda e: self._seleccionar_modo_ejes("VERTICAL")
        )
        self.btn_eje_h = ft.FilledButton(
            "Solo Horizontal", height=36, disabled=True,
            on_click=lambda e: self._seleccionar_modo_ejes("HORIZONTAL")
        )

        self.btn_grabar_rango = ft.FilledButton(
            "GRABAR RANGO",
            icon=ft.Icons.FIBER_MANUAL_RECORD,
            height=42,
            disabled=True,
            style=ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._toggle_grabacion_rango
        )
        self.btn_tarar = ft.OutlinedButton(
            "Centrar (Espacio)",
            icon=ft.Icons.CENTER_FOCUS_STRONG,
            height=42,
            disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._on_tarar
        )
        self.btn_reset = ft.IconButton(
            icon=ft.Icons.RESTART_ALT,
            tooltip="Restaurar valores por defecto",
            disabled=True,
            on_click=self._on_reset
        )
        self.txt_estado_rango = ft.Text(
            "⚠ Pulsera desconectada: conecta la pulsera arriba para calibrar en tiempo real.",
            size=12, color=TEXT_MUTED
        )
        self.txt_atajo_espacio = ft.Text(
            "💡 Atajo rápido: pulsa la Barra Espaciadora en cualquier momento para centrar (tarar) la postura neutra.",
            size=11, color=TEXT_MUTED
        )

        # Sección 3: Filtros cinemáticos (zona muerta y suavizado) e inversión de ejes
        self.txt_muerte = ft.Text(f"Zona muerta: {int(cinematica.zona_muerta*100)}%", size=12, color=TEXT_MUTED)
        self.slider_muerte = ft.Slider(
            min=0, max=0.35, divisions=35,
            value=cinematica.zona_muerta,
            disabled=True,
            active_color=TEXT_MUTED,
            on_change=self._al_cambiar_ajustes
        )
        self.txt_desc_muerte = ft.Text("", size=11, color=TEXT_MUTED)

        self.txt_suav = ft.Text(f"Suavizado: {int(cinematica.suavizado*100)}%", size=12, color=TEXT_MUTED)
        self.slider_suav = ft.Slider(
            min=0, max=0.90, divisions=18,
            value=cinematica.suavizado,
            disabled=True,
            active_color=TEXT_MUTED,
            on_change=self._al_cambiar_ajustes
        )
        self.txt_desc_suav = ft.Text("", size=11, color=TEXT_MUTED)

        self.chk_inv_v = ft.Checkbox(
            label="Invertir Vertical", value=cinematica.inv_vertical, disabled=True, on_change=self._al_cambiar_ajustes
        )
        self.chk_inv_h = ft.Checkbox(
            label="Invertir Horizontal", value=cinematica.inv_horizontal, disabled=True, on_change=self._al_cambiar_ajustes
        )

        # Sincronización inicial de textos y visibilidad en estado desconectado
        self._actualizar_textos_filtros()
        self._actualizar_visibilidad_ejes()

    def set_conectado(self, estado: bool):
        """
        Habilita a todo color o desactiva en escala de grises toda la vista
        según el estado de conexión Bluetooth de la pulsera.

        Args:
            estado (bool): True si la pulsera está conectada por BLE; False en caso contrario.
        """
        self.conectado = estado
        deshabilitado = not estado

        for ctrl in (
            self.txt_nombre_paciente, self.btn_guardar_perfil,
            self.btn_eje_2d, self.btn_eje_v, self.btn_eje_h,
            self.btn_grabar_rango, self.btn_tarar, self.btn_reset,
            self.slider_muerte, self.slider_suav, self.chk_inv_v, self.chk_inv_h
        ):
            ctrl.disabled = deshabilitado

        # Propagamos el estado de conexión a los tres widgets modulares
        self.diana.set_conectado(estado)
        self.panel_haptica.set_conectado(estado)
        self.panel_midi.set_conectado(estado)
        self._actualizar_visibilidad_ejes()

        if estado:
            self.lbl_sec_1.color = ACCENT_GREEN
            self.lbl_sec_2.color = ACCENT_CYAN
            self.btn_guardar_perfil.style = ft.ButtonStyle(bgcolor=ACCENT_GREEN, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8))
            self.btn_grabar_rango.style = ft.ButtonStyle(bgcolor=ACCENT_RED, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8))
            self.txt_estado_rango.value = "Pulsa 'Grabar Rango' o usa los botones exteriores (Fijar ↑ ↓ ← →) para marcar cada límite."
            self.txt_atajo_espacio.color = ACCENT_CYAN
            self.slider_muerte.active_color = ACCENT_CYAN
            self.slider_suav.active_color = ACCENT_CYAN
            self.txt_desc_muerte.color = ACCENT_CYAN
            self.txt_desc_suav.color = ACCENT_CYAN
        else:
            self.grabando = False
            self.cinematica.detener_grabacion_rango()
            self.lbl_sec_1.color = TEXT_MUTED
            self.lbl_sec_2.color = TEXT_MUTED
            estilo_gris = ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8))
            self.btn_guardar_perfil.style = estilo_gris
            self.btn_grabar_rango.content = "GRABAR RANGO"
            self.btn_grabar_rango.icon = ft.Icons.FIBER_MANUAL_RECORD
            self.btn_grabar_rango.style = estilo_gris
            self.txt_estado_rango.value = "⚠ Pulsera desconectada: conecta la pulsera arriba para calibrar en tiempo real."
            self.txt_estado_rango.color = TEXT_MUTED
            self.txt_atajo_espacio.color = TEXT_MUTED
            self.slider_muerte.active_color = TEXT_MUTED
            self.slider_suav.active_color = TEXT_MUTED
            self.txt_desc_muerte.color = TEXT_MUTED
            self.txt_desc_suav.color = TEXT_MUTED

    def construir(self) -> ft.Row:
        """
        Ensambla y devuelve la estructura de dos columnas de la vista de calibración.

        Returns:
            ft.Row: Fila principal con el panel izquierdo de controles y el panel derecho visual.
        """
        self.set_conectado(self.conectado)

        columna_controles = ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=8,
                controls=[
                    self.lbl_sec_1,
                    ft.Row(controls=[self.txt_nombre_paciente, self.btn_guardar_perfil], spacing=8),
                    ft.Divider(color=BORDER_SUBTLE, height=8),
                    self.lbl_sec_2,
                    ft.Row(controls=[self.btn_eje_2d, self.btn_eje_v, self.btn_eje_h], spacing=8),
                    ft.Row(controls=[self.btn_grabar_rango, self.btn_tarar, self.btn_reset], spacing=8),
                    self.txt_estado_rango,
                    self.txt_atajo_espacio,
                    ft.Divider(color=BORDER_SUBTLE, height=8),
                    self.lbl_sec_3,
                    ft.Row(
                        spacing=12, vertical_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            ft.Column(controls=[self.txt_muerte, self.slider_muerte, self.txt_desc_muerte], expand=1, spacing=2),
                            ft.Column(controls=[self.txt_suav, self.slider_suav, self.txt_desc_suav], expand=1, spacing=2),
                        ]
                    ),
                    ft.Row(controls=[self.chk_inv_v, self.chk_inv_h], spacing=16),
                ]
            )
        )

        columna_visual = ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=10,
                controls=[
                    self.diana.construir(),
                    self.panel_haptica.construir(),
                    self.panel_midi.construir(),
                ]
            )
        )

        return ft.Row(controls=[columna_controles, columna_visual], spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)

    def _actualizar_textos_filtros(self):
        """
        Actualiza las descripciones clínicas dinámicas de zona muerta y suavizado,
        y sincroniza el diámetro del anillo de zona muerta en la diana.
        """
        zm = self.cinematica.zona_muerta
        if zm == 0:
            self.txt_desc_muerte.value = "Sin zona muerta: detecta cualquier micro-movimiento."
        elif zm <= 0.10:
            self.txt_desc_muerte.value = "Baja: filtra oscilaciones mínimas en reposo."
        elif zm <= 0.22:
            self.txt_desc_muerte.value = "Media: ideal para temblor esencial leve o fatiga."
        else:
            self.txt_desc_muerte.value = "Alta: requiere movimiento amplio e intencional."
        self.diana.actualizar_zona_muerta(zm)

        sv = self.cinematica.suavizado
        if sv <= 0.15:
            self.txt_desc_suav.value = "Respuesta directa e inmediata (sin retardo)."
        elif sv <= 0.45:
            self.txt_desc_suav.value = "Equilibrado: suaviza sin perder agilidad."
        elif sv <= 0.70:
            self.txt_desc_suav.value = "Alto: amortigua sacudidas o movimientos bruscos."
        else:
            self.txt_desc_suav.value = "Máximo: movimiento muy lento, fluido y amortiguado."

    def _actualizar_visibilidad_ejes(self):
        """Sincroniza los botones de modo de eje y la visibilidad de ejes en la diana."""
        modo = self.cinematica.modo_ejes
        self.diana.actualizar_visibilidad_ejes(modo)

        estilo_inactivo = ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8))
        estilo_activo = (
            ft.ButtonStyle(bgcolor=ACCENT_CYAN, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8))
            if self.conectado else
            ft.ButtonStyle(bgcolor=BORDER_SUBTLE, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8))
        )
        self.btn_eje_2d.style = estilo_activo if modo == "2D" else estilo_inactivo
        self.btn_eje_v.style = estilo_activo if modo == "VERTICAL" else estilo_inactivo
        self.btn_eje_h.style = estilo_activo if modo == "HORIZONTAL" else estilo_inactivo

    def _seleccionar_modo_ejes(self, modo: str):
        """
        Cambia el modo de ejes activo ('2D', 'VERTICAL' o 'HORIZONTAL') y refresca la vista.

        Args:
            modo (str): Identificador del modo de ejes seleccionado.
        """
        self.cinematica.modo_ejes = modo
        self._actualizar_visibilidad_ejes()
        self.page.update()

    def _on_capturar_tope(self, direccion: str):
        """
        Callback ejecutado al pulsar un botón cardinal exterior de la diana para fijar ese límite.

        Args:
            direccion (str): Dirección cardinal ('ARRIBA', 'ABAJO', 'IZQUIERDA' o 'DERECHA').
        """
        if not self.conectado:
            return
        self.cinematica.capturar_tope(direccion)
        self.diana.actualizar_etiquetas_topes()
        self.diana.actualizar_cursor()
        self.txt_estado_rango.value = f"Tope {direccion.lower()} fijado con la posición actual."
        self.txt_estado_rango.color = ACCENT_GREEN
        self.page.update()

    def _toggle_grabacion_rango(self, e):
        """Inicia o detiene el barrido continuo de límites articulares máximos del paciente."""
        if not self.conectado:
            return
        if not self.grabando:
            self.grabando = True
            self.cinematica.tarar_postura()
            self.cinematica.iniciar_grabacion_rango()
            self.btn_grabar_rango.content = "GUARDAR RANGO"
            self.btn_grabar_rango.icon = ft.Icons.CHECK_CIRCLE
            self.btn_grabar_rango.style = ft.ButtonStyle(bgcolor=ACCENT_GREEN, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8))
            self.txt_estado_rango.value = "● GRABANDO: Mueve la mano arriba, abajo, izquierda y derecha..."
            self.txt_estado_rango.color = ACCENT_RED
        else:
            self.grabando = False
            self.cinematica.detener_grabacion_rango()
            self.btn_grabar_rango.content = "GRABAR RANGO"
            self.btn_grabar_rango.icon = ft.Icons.FIBER_MANUAL_RECORD
            self.btn_grabar_rango.style = ft.ButtonStyle(bgcolor=ACCENT_RED, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8))
            self.txt_estado_rango.value = "Rango fijado correctamente. Puedes probarlo en la diana."
            self.txt_estado_rango.color = ACCENT_GREEN
            self.diana.actualizar_etiquetas_topes()
        self.page.update()

    def _guardar_perfil(self, e):
        """Persiste la configuración actual en disco (JSON) y actualiza el selector de la cabecera."""
        nombre = self.txt_nombre_paciente.value.strip() or (
            self.cabecera.paciente_actual if self.cabecera.paciente_actual != "Sin perfil" else "Paciente_1"
        )
        nombre_final = GestorPerfiles.guardar(nombre, self.cinematica)
        self.txt_nombre_paciente.value = nombre_final
        self.cabecera.refrescar_lista_perfiles(seleccionar=nombre_final)
        self.txt_estado_rango.value = f"Perfil '{nombre_final}' guardado."
        self.txt_estado_rango.color = ACCENT_GREEN
        self.page.update()

    def sincronizar_desde_perfil(self, nombre_paciente: str):
        """
        Refresca todos los controles de la vista tras cargar un perfil desde la cabecera.

        Args:
            nombre_paciente (str): Nombre del perfil recién cargado.
        """
        self.txt_nombre_paciente.value = nombre_paciente
        self.panel_haptica.sincronizar_perfil()
        self.slider_muerte.value = self.cinematica.zona_muerta
        self.slider_suav.value = self.cinematica.suavizado
        self.chk_inv_v.value = self.cinematica.inv_vertical
        self.chk_inv_h.value = self.cinematica.inv_horizontal
        self.txt_muerte.value = f"Zona muerta: {int(self.cinematica.zona_muerta*100)}%"
        self.txt_suav.value = f"Suavizado: {int(self.cinematica.suavizado*100)}%"
        self._actualizar_textos_filtros()
        self.diana.actualizar_etiquetas_topes()
        self._actualizar_visibilidad_ejes()

    def _on_tarar(self, e):
        """Fija la orientación actual de la muñeca como posición neutra (0°, 0°)."""
        if self.conectado:
            self.cinematica.tarar_postura()
            self.page.update()

    def _on_reset(self, e):
        """Restaura los valores de fábrica de la cinemática y actualiza toda la vista."""
        self.grabando = False
        self.cinematica.detener_grabacion_rango()
        self.cinematica.restaurar_defecto()
        self.sincronizar_desde_perfil(self.txt_nombre_paciente.value)
        self.page.update()

    def _al_cambiar_ajustes(self, e):
        """Aplica en vivo los cambios en deslizadores de zona muerta, suavizado e inversión de ejes."""
        self.cinematica.zona_muerta = self.slider_muerte.value
        self.cinematica.suavizado = self.slider_suav.value
        self.cinematica.inv_vertical = self.chk_inv_v.value
        self.cinematica.inv_horizontal = self.chk_inv_h.value
        self.txt_muerte.value = f"Zona muerta: {int(self.cinematica.zona_muerta*100)}%"
        self.txt_suav.value = f"Suavizado: {int(self.cinematica.suavizado*100)}%"
        self._actualizar_textos_filtros()
        self.page.update()

    def actualizar_etiquetas_topes(self):
        """Delega en la diana la actualización de las etiquetas cardinales de grados."""
        self.diana.actualizar_etiquetas_topes()

    def actualizar_cursor(self):
        """Delega en la diana el refresco a alta frecuencia de grados y puntero."""
        self.diana.actualizar_cursor(self.grabando)


