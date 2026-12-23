"""
Actividad 4: Radar Sonoro Multi-Objetivo (ui/actividades/radar_sonoro/radar_sonoro.py).

Orquestador clínico que conecta:
- `MotorRadarSonoro`: gestión de hasta `MAX_OBJETIVOS` (6) puntos sonoros persistentes,
  selector de nota o acorde MIDI por nodo, control de volumen maestro con botón Mute y
  guardado/carga de paisajes sonoros en formato JSON.
- `PanelRadarSonoro`: lienzo interactivo con anillo de progreso de permanencia en el cursor,
  halo de audición y radio de captura ajustables en vivo.
- Sincronización estricta motor + parpadeo LED (`cmd=0x01`): cada pulso háptico dispara
  simultáneamente un destello LED en el color de la zona actual (verde exterior -> naranja halo ->
  verde diana) tanto al acercarse como al alejarse, disparando inmediatamente al cruzar fronteras.
"""

import asyncio
import time
from tkinter import Tk, filedialog
import flet as ft
from ui.actividades.base import ActividadBase
from ui.actividades.radar_sonoro.radar_motor import MotorRadarSonoro
from ui.actividades.radar_sonoro.radar_canvas_ui import PanelRadarSonoro
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, TEXT_MUTED,
    EFECTOS_HAPTICOS
)


class RadarSonoro(ActividadBase):
    """Controlador principal de la actividad Radar Sonoro Multi-Objetivo."""

    id_actividad = "radar_sonoro"
    titulo = "4. Radar Sonoro"
    icono = ft.Icons.RADAR

    def __init__(self, page: ft.Page, cinematica, ble, midi=None):
        """Inicializa controles clínicos en distribución vertical ancha y compacta."""
        super().__init__(page, cinematica, ble, midi)
        self.motor = MotorRadarSonoro(midi=midi)
        self.panel_radar = PanelRadarSonoro(
            self.motor, on_colocar_manual=self._on_colocar_objetivo_manual
        )

        # Variables de estado de sesión y transición entre zonas concéntricas
        self.busqueda_activa = False
        self.tiempo_captura_s = 0.65
        self._inicio_en_diana = 0.0
        self._ultimo_pulso_ts = 0.0
        self._id_en_captura: int | None = None
        self._zona_anterior: int = -1

        borde_dd = ft.OutlineInputBorder(side=ft.BorderSide(1, BORDER_SUBTLE))
        self.lbl_config = ft.Text(
            "CONFIGURACIÓN DEL PAISAJE SONORO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )
        self.txt_contador_nodos = ft.Text(
            f"Nodos: {len(self.motor.objetivos)} / {self.motor.MAX_OBJETIVOS}",
            size=11, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )

        # Botones principales de sesión y calibración espacial
        self.btn_iniciar = ft.FilledButton(
            "INICIAR BÚSQUEDA", icon=ft.Icons.PLAY_ARROW, height=44, expand=True, disabled=True,
            style=ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_toggle_busqueda
        )
        self.btn_adaptar_rango = ft.OutlinedButton(
            "Adaptar Rango", icon=ft.Icons.FIT_SCREEN, height=42, disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_adaptar_rango
        )

        # Barra de volumen maestro, silencio rápido y guardado/carga JSON
        self.btn_mute = ft.IconButton(
            icon=ft.Icons.VOLUME_UP,
            tooltip="Silenciar / Activar sonido (Mute)",
            disabled=True,
            on_click=self._on_toggle_mute,
        )
        self.txt_volumen = ft.Text(
            f"Volumen: {int(self.motor.volumen_maestro * 100)} %", size=12, color=TEXT_MUTED
        )
        self.slider_volumen = ft.Slider(
            min=0.0, max=1.0, divisions=20, value=self.motor.volumen_maestro, expand=True, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_volumen
        )
        self.btn_guardar_escena = ft.IconButton(
            icon=ft.Icons.SAVE, tooltip="Guardar paisaje sonoro (.json)", disabled=True,
            on_click=self._on_guardar_escena
        )
        self.btn_cargar_escena = ft.IconButton(
            icon=ft.Icons.FOLDER_OPEN, tooltip="Cargar paisaje sonoro (.json)", disabled=True,
            on_click=self._on_cargar_escena
        )

        # Selector de presets MIDI, carga de audios y acciones sobre el mapa
        self.dd_preset_midi = ft.Dropdown(
            label="Nota / Acorde MIDI", expand=True, disabled=True, border=borde_dd, text_size=12,
            value="C4",
            options=[
                ft.dropdown.Option(key=k, text=etiqueta)
                for k, (etiqueta, _) in self.motor.PRESETS_MIDI.items()
            ],
            on_select=self._on_cambiar_preset_midi,
        )
        self.btn_agregar_midi = ft.OutlinedButton(
            "+ MIDI", icon=ft.Icons.MUSIC_NOTE, height=40, disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_agregar_nodo_midi
        )
        self.btn_cargar_audios = ft.OutlinedButton(
            "+ Audio(s)", icon=ft.Icons.GRAPHIC_EQ, height=40, disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_seleccionar_audios
        )
        self.btn_reiniciar_desc = ft.IconButton(
            icon=ft.Icons.REFRESH, tooltip="Reiniciar descubiertos (mantener mapa)", disabled=True,
            on_click=self._on_reiniciar_descubiertos
        )
        self.btn_vaciar_nodos = ft.IconButton(
            icon=ft.Icons.DELETE_SWEEP, tooltip="Eliminar todos los puntos sonoros", disabled=True,
            on_click=self._on_vaciar_nodos
        )
        # Lista visual interactiva de nodos sembrados en el mapa
        self.lista_nodos_ui = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, height=96)
        self.panel_lista_nodos = ft.Container(
            padding=8,
            border_radius=10,
            bgcolor=BG_SUBCARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=self.lista_nodos_ui,
        )

        # Parámetros geométricos, hápticos y de permanencia
        self.dd_modo_espacio = ft.Dropdown(
            label="Geometría del espacio", expand=True, disabled=True, border=borde_dd, text_size=12,
            value=self.motor.modo_espacio,
            options=[
                ft.dropdown.Option(key="2D", text="Plano 2D (Horizontal + Vertical)"),
                ft.dropdown.Option(key="1D_VERTICAL", text="1D Vertical (Elevación)"),
                ft.dropdown.Option(key="1D_HORIZONTAL", text="1D Horizontal (Giro)"),
            ],
            on_select=self._on_cambiar_modo_espacio
        )
        self.dd_efecto_haptico = ft.Dropdown(
            label="Pulso háptico guía", expand=True, disabled=True, border=borde_dd, text_size=12,
            value="4",
            options=[ft.dropdown.Option(key="0", text="Sin vibración (Solo Luz + Audio)")] + [
                ft.dropdown.Option(key=k, text=txt) for k, txt in EFECTOS_HAPTICOS
            ]
        )

        self.txt_amplitud = ft.Text(
            f"Amplitud retícula: {int(self.motor.factor_amplitud * 100)} %", size=12, color=TEXT_MUTED
        )
        self.slider_amplitud = ft.Slider(
            min=0.50, max=1.20, divisions=14, value=self.motor.factor_amplitud, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_amplitud
        )

        self.txt_tolerancia = ft.Text(
            f"Radio captura: {int(self.motor.radio_captura * 100)} %", size=12, color=TEXT_MUTED
        )
        self.slider_tolerancia = ft.Slider(
            min=0.08, max=0.32, divisions=12, value=self.motor.radio_captura, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_tolerancia
        )

        self.txt_permanencia = ft.Text(
            f"Permanencia en diana: {self.tiempo_captura_s:.1f} s", size=12, color=TEXT_MUTED
        )
        self.slider_permanencia = ft.Slider(
            min=0.0, max=2.5, divisions=25, value=self.tiempo_captura_s, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_permanencia
        )

        self.chk_mostrar_objetivo = ft.Checkbox(
            label="Mostrar objetivos en pantalla",
            value=True, disabled=True, on_change=self._on_toggle_mostrar_objetivo
        )
        self.chk_led_guia = ft.Checkbox(
            label="Color LED guía en pulsera",
            value=True, disabled=True, on_change=self._on_toggle_led_guia
        )

    def construir(self) -> ft.Row:
        """Adapta la retícula al paciente y construye la vista vertical ancha y ordenada."""
        self.motor.adaptar_reticula_a_paciente(self.cinematica)
        self._refrescar_lista_nodos()
        self.panel_radar.refrescar_geometria_reticula()
        self.set_conectado(self.conectado)

        fila_volumen_escena = ft.Row(
            spacing=2,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self.btn_mute,
                self.txt_volumen,
                self.slider_volumen,
                self.btn_guardar_escena,
                self.btn_cargar_escena,
            ],
        )

        fila_nodos_acciones = ft.Row(
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self.dd_preset_midi,
                self.btn_agregar_midi,
                self.btn_cargar_audios,
                self.btn_reiniciar_desc,
                self.btn_vaciar_nodos,
            ],
        )

        fila_sliders_espacio = ft.Row(
            spacing=12,
            controls=[
                ft.Column(expand=1, spacing=0, controls=[self.txt_amplitud, self.slider_amplitud]),
                ft.Column(expand=1, spacing=0, controls=[self.txt_tolerancia, self.slider_tolerancia]),
            ],
        )

        fila_permanencia_checks = ft.Row(
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(expand=1, spacing=0, controls=[self.txt_permanencia, self.slider_permanencia]),
                ft.Column(expand=1, spacing=0, controls=[self.chk_mostrar_objetivo, self.chk_led_guia]),
            ],
        )

        panel_izquierdo = ft.Container(
            expand=1,
            padding=16,
            border_radius=16,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=8,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[self.lbl_config, self.txt_contador_nodos],
                    ),
                    ft.Row(controls=[self.btn_iniciar, self.btn_adaptar_rango], spacing=8),
                    fila_volumen_escena,
                    ft.Divider(color=BORDER_SUBTLE, height=4),
                    fila_nodos_acciones,
                    self.panel_lista_nodos,
                    ft.Row(controls=[self.dd_modo_espacio, self.dd_efecto_haptico], spacing=8),
                    fila_sliders_espacio,
                    fila_permanencia_checks,
                ],
            ),
        )

        return ft.Row(
            controls=[panel_izquierdo, self.panel_radar.construir()],
            spacing=16, vertical_alignment=ft.CrossAxisAlignment.START
        )

    def _refrescar_lista_nodos(self):
        """Actualiza la lista visual de nodos sembrados y sincroniza el selector de nota MIDI."""
        total = len(self.motor.objetivos)
        max_obj = self.motor.MAX_OBJETIVOS
        lleno = total >= max_obj

        self.txt_contador_nodos.value = f"Nodos: {total} / {max_obj}" + (" (Máx.)" if lleno else "")
        self.txt_contador_nodos.color = (
            ACCENT_AMBER if (self.conectado and lleno) else (ACCENT_CYAN if self.conectado else TEXT_MUTED)
        )

        self.btn_cargar_audios.disabled = (not self.conectado) or lleno
        self.btn_agregar_midi.disabled = (not self.conectado) or lleno

        nodo_sel = next((o for o in self.motor.objetivos if o["id"] == self.motor.id_seleccionado), None)
        if nodo_sel is not None and nodo_sel.get("sonido") is None:
            self.dd_preset_midi.value = nodo_sel.get("preset_midi", "C4")

        filas = []
        if not self.motor.objetivos:
            filas.append(
                ft.Text(
                    f"Sin puntos sonoros (máx. {max_obj}). Elige nota/acorde MIDI o añade audios.",
                    size=11, color=TEXT_MUTED, italic=True
                )
            )
        else:
            for obj in self.motor.objetivos:
                es_audio = obj.get("sonido") is not None
                icono = ft.Icons.GRAPHIC_EQ if es_audio else ft.Icons.MUSIC_NOTE
                color = ACCENT_GREEN if obj.get("descubierto") else obj["color"]
                id_nodo = obj["id"]
                seleccionado = id_nodo == self.motor.id_seleccionado

                filas.append(
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                        border_radius=6,
                        bgcolor="#1E293B" if (seleccionado and self.conectado) else None,
                        on_click=lambda e, nid=id_nodo: self._on_seleccionar_nodo_lista(nid),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Row(
                                    spacing=6,
                                    expand=True,
                                    controls=[
                                        ft.Icon(icono, size=15, color=color),
                                        ft.Text(
                                            f"{'✓ ' if obj.get('descubierto') else ''}{obj['nombre']}",
                                            size=12,
                                            weight=ft.FontWeight.BOLD if seleccionado else ft.FontWeight.NORMAL,
                                            color="#F1F5F9" if self.conectado else TEXT_MUTED,
                                            expand=True,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                    ],
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE,
                                    icon_size=14,
                                    tooltip="Quitar este sonido",
                                    disabled=not self.conectado,
                                    on_click=lambda e, nid=id_nodo: self._on_eliminar_nodo(nid),
                                ),
                            ],
                        ),
                    )
                )
        self.lista_nodos_ui.controls = filas
    def set_conectado(self, estado: bool):
        """Habilita o atenúa los controles según el estado del enlace BLE."""
        super().set_conectado(estado)
        deshabilitado = not estado

        for ctrl in (
            self.btn_iniciar, self.btn_adaptar_rango, self.btn_mute, self.slider_volumen,
            self.dd_preset_midi, self.btn_guardar_escena, self.btn_cargar_escena,
            self.btn_reiniciar_desc, self.btn_vaciar_nodos, self.dd_modo_espacio,
            self.dd_efecto_haptico, self.slider_amplitud, self.slider_tolerancia,
            self.slider_permanencia, self.chk_mostrar_objetivo, self.chk_led_guia
        ):
            ctrl.disabled = deshabilitado

        self.lbl_config.color = ACCENT_CYAN if estado else TEXT_MUTED
        self._refrescar_lista_nodos()

        if estado:
            self._actualizar_boton_iniciar()
            self._actualizar_ui_volumen()
            self.slider_amplitud.active_color = ACCENT_CYAN
            self.slider_tolerancia.active_color = ACCENT_CYAN
            self.slider_permanencia.active_color = ACCENT_CYAN
        else:
            self.page.run_task(self.detener)
            self.btn_iniciar.style = ft.ButtonStyle(
                bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=10)
            )
            self.slider_volumen.active_color = TEXT_MUTED
            self.slider_amplitud.active_color = TEXT_MUTED
            self.slider_tolerancia.active_color = TEXT_MUTED
            self.slider_permanencia.active_color = TEXT_MUTED

        self.panel_radar.set_conectado(estado)

    async def detener(self):
        """Detiene la búsqueda activa, silencia audios y apaga cualquier parpadeo pendiente."""
        self.busqueda_activa = False
        self._inicio_en_diana = 0.0
        self._id_en_captura = None
        self._zona_anterior = -1
        self.motor.detener_todos_audios()
        self._actualizar_boton_iniciar()
        if self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x00, efecto=0, bpm=0, r=0, g=0, b=0)
        await super().detener()

    def _actualizar_boton_iniciar(self):
        """Actualiza etiqueta, icono y color del botón principal de búsqueda."""
        if not self.conectado:
            self.btn_iniciar.content = "INICIAR BÚSQUEDA"
            self.btn_iniciar.icon = ft.Icons.PLAY_ARROW
            return
        activo = self.busqueda_activa
        self.btn_iniciar.content = "PAUSAR BÚSQUEDA" if activo else "INICIAR BÚSQUEDA"
        self.btn_iniciar.icon = ft.Icons.PAUSE if activo else ft.Icons.PLAY_ARROW
        self.btn_iniciar.style = ft.ButtonStyle(
            bgcolor=ACCENT_AMBER if activo else ACCENT_GREEN,
            color="#0D1117", shape=ft.RoundedRectangleBorder(radius=10)
        )

    def _actualizar_ui_volumen(self):
        """Refresca el icono Mute, la etiqueta de porcentaje y el color del slider de volumen."""
        mute = self.motor.silenciado or self.motor.volumen_maestro <= 0.0
        self.btn_mute.icon = ft.Icons.VOLUME_OFF if mute else ft.Icons.VOLUME_UP
        self.btn_mute.icon_color = ACCENT_AMBER if mute else ACCENT_CYAN
        self.txt_volumen.value = (
            "Silenciado" if self.motor.silenciado else f"Volumen: {int(self.motor.volumen_maestro * 100)} %"
        )
        self.txt_volumen.color = ACCENT_AMBER if mute else "#F1F5F9"
        self.slider_volumen.active_color = TEXT_MUTED if self.motor.silenciado else ACCENT_CYAN

    def actualizar_cursor(self):
        """
        Bucle de evaluación espacial (~30 Hz) con parpadeo LED + motor 100 % sincronizado.

        Cada ciclo del metrónomo envía un único comando `cmd=0x01` que dispara simultáneamente
        el golpe háptico del motor LRA y el destello LED del color de la zona:
          - Zona 0 (fuera de ambos círculos): Verde `(0, 220, 40)` parpadeando lento.
          - Zona 1 (entre círculo exterior e interior): Naranja `(255, 110, 0)` acelerando.
          - Zona 2 (dentro del círculo interior): Verde `(0, 220, 40)` parpadeando rápido.
        Al cruzar cualquier frontera (ida o vuelta), dispara inmediatamente el primer pulso de la nueva zona.
        """
        if not self.conectado:
            return

        cx = self.cinematica.horizontal_norm if self.motor.modo_espacio != "1D_VERTICAL" else 0.0
        cy = self.cinematica.vertical_norm if self.motor.modo_espacio != "1D_HORIZONTAL" else 0.0
        eval_data = self.motor.evaluar_espacio(cx, cy, self.busqueda_activa)

        if not self.busqueda_activa:
            self.panel_radar.actualizar_cursor_visual(cx, cy, ACCENT_CYAN, 0.0)
            return

        obj_cercano = eval_data.get("objetivo_cercano")
        if obj_cercano is None:
            self._inicio_en_diana = 0.0
            self._id_en_captura = None
            self._zona_anterior = -1
            self.panel_radar.actualizar_telemetria(eval_data, cx, cy, 0.0)
            return

        ahora = time.monotonic()

        # 1. Evaluación de permanencia en diana y captura de objetivo
        progreso_captura = 0.0
        if eval_data["en_diana"]:
            id_obj = obj_cercano["id"]
            if self._id_en_captura != id_obj:
                self._id_en_captura = id_obj
                self._inicio_en_diana = ahora
            transcurrido = ahora - self._inicio_en_diana
            if self.tiempo_captura_s <= 0.0:
                progreso_captura = 1.0
            else:
                progreso_captura = min(1.0, transcurrido / self.tiempo_captura_s)

            if transcurrido >= self.tiempo_captura_s and not obj_cercano.get("descubierto"):
                self.motor.registrar_descubrimiento(obj_cercano)
                self._refrescar_lista_nodos()
                self.panel_radar.refrescar_geometria_reticula()
                self.page.run_task(self._enviar_recompensa_ble)
        else:
            self._inicio_en_diana = 0.0
            self._id_en_captura = None

        # 2. Detección de cambio de zona concéntrica (ida y vuelta)
        zona_actual = int(eval_data.get("zona_idx", 0))
        cambio_de_zona = zona_actual != self._zona_anterior
        self._zona_anterior = zona_actual

        # 3. Disparo único sincronizado: motor + destello LED a la misma frecuencia
        if cambio_de_zona or (ahora - self._ultimo_pulso_ts) >= eval_data["intervalo_pulso_s"]:
            self._ultimo_pulso_ts = ahora
            if eval_data.get("en_zona_audicion"):
                self.motor.emitir_pulso_detector(obj_cercano, eval_data.get("ganancia_cercana", 0.5))

            efecto = int(self.dd_efecto_haptico.value or 0)
            if self.chk_led_guia.value:
                r_led, g_led, b_led = eval_data["rgb"]
            else:
                r_led, g_led, b_led = (0, 220, 40) if efecto > 0 else (0, 0, 0)

            if self.ble and (efecto > 0 or self.chk_led_guia.value):
                self.page.run_task(
                    self.ble.enviar_comando_control, cmd=0x01, efecto=efecto, bpm=0, r=r_led, g=g_led, b=b_led
                )

        self.panel_radar.actualizar_telemetria(eval_data, cx, cy, progreso_captura)

    async def _enviar_recompensa_ble(self):
        """Envía vibración continua y destello verde puro al descubrir un punto sonoro."""
        if self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x01, efecto=1, bpm=0, r=0, g=220, b=40)

    async def _on_toggle_busqueda(self, e):
        if not self.conectado:
            return
        self.busqueda_activa = not self.busqueda_activa
        self._inicio_en_diana = 0.0
        self._id_en_captura = None
        self._zona_anterior = -1
        if self.busqueda_activa:
            self.notificar_inicio_actividad()  # <-- AÑADIR ESTA LÍNEA
        else:
            self.notificar_fin_actividad()     # <-- AÑADIR ESTA LÍNEA
            self.motor.detener_todos_audios()
            if self.ble:
                await self.ble.enviar_comando_control(cmd=0x00, efecto=0, bpm=0, r=0, g=0, b=0)
        self._actualizar_boton_iniciar()
        self.page.update()
   

    async def _on_toggle_led_guia(self, e):
        """Apaga el destello guía si se desactiva el checkbox durante la sesión."""
        if not self.chk_led_guia.value and self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x00, efecto=0, bpm=0, r=0, g=0, b=0)
    def _on_cambiar_volumen(self, e):
        """Ajusta el volumen maestro (0 % - 100 %) para audios y notas MIDI."""
        self.motor.volumen_maestro = round(self.slider_volumen.value, 2)
        if self.motor.volumen_maestro > 0.0 and self.motor.silenciado:
            self.motor.silenciado = False
        self._actualizar_ui_volumen()
        self.page.update()

    def _on_toggle_mute(self, e):
        """Activa o desactiva el silencio rápido manteniendo el nivel del slider."""
        self.motor.silenciado = not self.motor.silenciado
        if self.motor.silenciado:
            self.motor.detener_todos_audios()
        self._actualizar_ui_volumen()
        self.page.update()

    def _on_colocar_objetivo_manual(self, x_norm: float, y_norm: float):
        """Selecciona un nodo existente si se pulsa sobre él, o mueve el nodo seleccionado."""
        self.motor.gestionar_clic_lienzo(x_norm, y_norm)
        self._refrescar_lista_nodos()
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_seleccionar_nodo_lista(self, id_objetivo: int):
        """Selecciona un nodo desde la lista lateral para moverlo o cambiar su nota MIDI."""
        if not self.conectado:
            return
        self.motor.id_seleccionado = id_objetivo
        self._refrescar_lista_nodos()
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_cambiar_preset_midi(self, e):
        """Actualiza la nota/acorde MIDI del nodo seleccionado si es un nodo de tipo MIDI."""
        preset = e.control.value or str(e.data or "C4")
        if self.motor.id_seleccionado is not None:
            if self.motor.actualizar_preset_midi_nodo(self.motor.id_seleccionado, preset):
                self._refrescar_lista_nodos()
                self.panel_radar.refrescar_geometria_reticula()
                self.page.update()

    async def _on_seleccionar_audios(self, e):
        """Permite seleccionar archivos de audio hasta completar el cupo `MAX_OBJETIVOS` (6)."""
        cupo_disponible = self.motor.MAX_OBJETIVOS - len(self.motor.objetivos)
        if cupo_disponible <= 0:
            return

        def _abrir_dialogo_multiple() -> tuple[str, ...]:
            raiz = Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            rutas_sel = filedialog.askopenfilenames(
                title=f"Seleccionar hasta {cupo_disponible} sonido(s) de la historia sonora",
                filetypes=[("Archivos de audio", "*.wav *.mp3 *.ogg"), ("Todos los archivos", "*.*")],
            )
            raiz.destroy()
            return rutas_sel

        rutas = await asyncio.to_thread(_abrir_dialogo_multiple)
        if rutas:
            for ruta in rutas[:cupo_disponible]:
                self.motor.agregar_objetivo(ruta_audio=ruta)
            self._refrescar_lista_nodos()
            self.panel_radar.refrescar_geometria_reticula()
            self.page.update()

    async def _on_guardar_escena(self, e):
        """Abre un diálogo para guardar la configuración completa del paisaje sonoro en JSON."""
        def _dialogo_guardar() -> str:
            raiz = Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            ruta = filedialog.asksaveasfilename(
                title="Guardar paisaje sonoro",
                defaultextension=".json",
                filetypes=[("Paisaje Sonoro JSON", "*.json")],
            )
            raiz.destroy()
            return ruta

        ruta_json = await asyncio.to_thread(_dialogo_guardar)
        if ruta_json:
            self.motor.guardar_escena_json(ruta_json, tiempo_captura_s=self.tiempo_captura_s)

    async def _on_cargar_escena(self, e):
        """Carga un paisaje sonoro desde un archivo JSON y refresca los controles visuales."""
        def _dialogo_abrir() -> str:
            raiz = Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            ruta = filedialog.askopenfilename(
                title="Cargar paisaje sonoro",
                filetypes=[("Paisaje Sonoro JSON", "*.json")],
            )
            raiz.destroy()
            return ruta

        ruta_json = await asyncio.to_thread(_dialogo_abrir)
        if ruta_json:
            ok, _, tiempo_cap = self.motor.cargar_escena_json(ruta_json)
            if ok:
                self.tiempo_captura_s = tiempo_cap
                self.motor.adaptar_reticula_a_paciente(self.cinematica)
                self.dd_modo_espacio.value = self.motor.modo_espacio
                self.slider_amplitud.value = self.motor.factor_amplitud
                self.txt_amplitud.value = f"Amplitud retícula: {int(self.motor.factor_amplitud * 100)} %"
                self.slider_tolerancia.value = self.motor.radio_captura
                self.txt_tolerancia.value = f"Radio captura: {int(self.motor.radio_captura * 100)} %"
                self.slider_permanencia.value = self.tiempo_captura_s
                self.txt_permanencia.value = f"Permanencia en diana: {self.tiempo_captura_s:.1f} s"
                self._refrescar_lista_nodos()
                self.panel_radar.refrescar_geometria_reticula()
                self.page.update()

    def _on_agregar_nodo_midi(self, e):
        """Siembra un nuevo nodo con la nota o acorde MIDI elegido en el desplegable."""
        preset = self.dd_preset_midi.value or "C4"
        self.motor.agregar_objetivo(ruta_audio=None, preset_midi=preset)
        self._refrescar_lista_nodos()
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_reiniciar_descubiertos(self, e):
        """Pone a cero los descubiertos manteniendo los audios y posiciones actuales."""
        self.motor.reiniciar_descubiertos()
        self._refrescar_lista_nodos()
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_eliminar_nodo(self, id_objetivo: int):
        """Elimina un punto sonoro concreto de la retícula."""
        self.motor.eliminar_objetivo(id_objetivo)
        self._refrescar_lista_nodos()
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_vaciar_nodos(self, e):
        """Elimina todos los puntos sonoros del radar."""
        self.motor.limpiar_todos_objetivos()
        self._refrescar_lista_nodos()
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_adaptar_rango(self, e):
        """Recalcula el área accesible usando los grados calibrados del paciente."""
        self.motor.adaptar_reticula_a_paciente(self.cinematica)
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_cambiar_modo_espacio(self, e):
        """Alterna entre búsqueda bidimensional (2D) o unidimensional (1D Vertical / Horizontal)."""
        val = e.control.value or str(e.data or "")
        if val in ("2D", "1D_VERTICAL", "1D_HORIZONTAL"):
            self.motor.modo_espacio = val
            self.motor.adaptar_reticula_a_paciente(self.cinematica)
            self.panel_radar.refrescar_geometria_reticula()
            self.page.update()

    def _on_cambiar_amplitud(self, e):
        """Modifica el factor multiplicador de amplitud terapéutica (50 % - 120 %)."""
        self.motor.factor_amplitud = round(self.slider_amplitud.value, 2)
        self.txt_amplitud.value = f"Amplitud retícula: {int(self.motor.factor_amplitud * 100)} %"
        self.motor.adaptar_reticula_a_paciente(self.cinematica)
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_cambiar_tolerancia(self, e):
        """Ajusta el radio de captura y actualiza en vivo el tamaño del círculo y su halo."""
        self.motor.radio_captura = round(self.slider_tolerancia.value, 2)
        self.txt_tolerancia.value = f"Radio captura: {int(self.motor.radio_captura * 100)} %"
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()

    def _on_cambiar_permanencia(self, e):
        """Ajusta el tiempo de permanencia requerido en diana (0.0 s - 2.5 s)."""
        self.tiempo_captura_s = round(self.slider_permanencia.value, 1)
        self.txt_permanencia.value = f"Permanencia en diana: {self.tiempo_captura_s:.1f} s"
        self.page.update()

    def _on_toggle_mostrar_objetivo(self, e):
        """Muestra u oculta los objetivos y sus círculos en pantalla (modo búsqueda ciega)."""
        self.panel_radar.mostrar_objetivo = bool(self.chk_mostrar_objetivo.value)
        self.panel_radar.refrescar_geometria_reticula()
        self.page.update()
