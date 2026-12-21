"""
Actividad 3: Theremin / Escala Musical Espacial (ui/actividades/escala_espacial.py).

Capa de interfaz Flet del instrumento terapéutico espacial conectada a `MotorEscalaEspacial`.
Gestiona el teclado visual de peldaños, la lectura de los ejes calibrados de muñeca,
el envío selectivo de expresión MIDI continua (`CC 11`, `CC 7`, `CC 1`, `Aftertouch` o
`Velocity`) y el feedback LED/háptico por Bluetooth Low Energy.
"""

import time
import flet as ft
from ui.actividades.base import ActividadBase
from ui.actividades.escala_motor import (
    MotorEscalaEspacial, ESCALAS_TERAPEUTICAS, TONICAS_MIDI, PALETA_PELDAÑOS
)
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, TEXT_MUTED,
    EFECTOS_HAPTICOS
)

class EscalaEspacial(ActividadBase):
    """
    Interfaz visual y control cinemático de la Escala Espacial.

    Attributes:
        id_actividad (str): Identificador único de la actividad ('escala_espacial').
        titulo (str): Nombre mostrado en el selector superior de la ventana.
        icono (str): Icono vectorial Flet asociado.
        motor (MotorEscalaEspacial): Instancia del motor musical y de estado MIDI.
        instrumento_activo (bool): True cuando el instrumento está habilitado para sonar.
        eje_notas (str): Eje asignado a la selección de peldaños ('VERTICAL' o 'HORIZONTAL').
        funcion_segundo_eje (str): Rol del eje secundario ('INTENSIDAD', 'OCTAVA' o 'NINGUNA').
        tiempo_sostenido_s (float): Tiempo requerido de quietud en modo 'SOSTENIDO'.
    """

    id_actividad = "escala_espacial"
    titulo = "3. Escala Espacial"
    icono = ft.Icons.PIANO

    def __init__(self, page: ft.Page, cinematica, ble, midi=None):
        """
        Inicializa los controles visuales de configuración, teclado en vivo y KPIs.

        Args:
            page (ft.Page): Página principal de Flet.
            cinematica (ProcesadorCinematico): Motor cinemático con rangos calibrados.
            ble (GestorBLE): Cliente Bluetooth Low Energy de la pulsera.
            midi (GestorMIDI | None): Controlador de salida MIDI hacia el DAW.
        """
        super().__init__(page, cinematica, ble, midi)
        self.motor = MotorEscalaEspacial(midi=midi)

        self.instrumento_activo = False
        self.eje_notas = "VERTICAL"
        self.funcion_segundo_eje = "INTENSIDAD"
        self.tiempo_sostenido_s = 0.45

        self.indice_peldaño_actual = -1
        self.indice_peldaño_candidato = -1
        self.inicio_permanencia = 0.0
        self.nota_disparada_sostenido = False
        self._ultima_intensidad_cc = -1

        borde_dd = ft.OutlineInputBorder(side=ft.BorderSide(1, BORDER_SUBTLE))

        self.lbl_config = ft.Text(
            "CONFIGURACIÓN DEL INSTRUMENTO ESPACIAL", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )
        self.lbl_visual = ft.Text(
            "TECLADO ESPACIAL EN VIVO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )

        self.btn_activar_instrumento = ft.FilledButton(
            "ACTIVAR INSTRUMENTO", icon=ft.Icons.VOLUME_UP, height=48, expand=True, disabled=True,
            style=ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_toggle_instrumento
        )
        self.btn_modo_diana = ft.OutlinedButton(
            "Modo Diana: OFF", icon=ft.Icons.TRACK_CHANGES, height=48, disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_toggle_diana
        )
        self.dd_objetivo_diana = ft.Dropdown(
            label="Nota objetivo Diana", expand=True, disabled=True, border=borde_dd, text_size=13,
            value="AUTO", options=[ft.dropdown.Option(key="AUTO", text="Aleatoria (Automática)")],
            on_select=self._on_cambiar_objetivo_diana
        )

        self.dd_escala = ft.Dropdown(
            label="Escala musical", expand=True, disabled=True, border=borde_dd, text_size=13,
            value=self.motor.escala_actual,
            options=[ft.dropdown.Option(k) for k in ESCALAS_TERAPEUTICAS.keys()],
            on_select=self._on_cambiar_escala
        )
        self.dd_tonica = ft.Dropdown(
            label="Nota base", width=155, disabled=True, border=borde_dd, text_size=13,
            value=str(self.motor.tonica_midi),
            options=[ft.dropdown.Option(key=k, text=txt) for k, txt in TONICAS_MIDI],
            on_select=self._on_cambiar_tonica
        )
        self.dd_eje_notas = ft.Dropdown(
            label="Eje para elegir notas", expand=True, disabled=True, border=borde_dd, text_size=13,
            value=self.eje_notas,
            options=[
                ft.dropdown.Option(key="VERTICAL", text="Eje Vertical (Arriba / Abajo)"),
                ft.dropdown.Option(key="HORIZONTAL", text="Eje Horizontal (Izq / Der)"),
            ],
            on_select=self._on_cambiar_ejes
        )
        self.dd_segundo_eje = ft.Dropdown(
            label="Función del otro eje", expand=True, disabled=True, border=borde_dd, text_size=13,
            value=self.funcion_segundo_eje,
            options=[
                ft.dropdown.Option(key="INTENSIDAD", text="Controlar Volumen / Intensidad"),
                ft.dropdown.Option(key="OCTAVA", text="Cambiar Octava (-1 / 0 / +1)"),
                ft.dropdown.Option(key="NINGUNA", text="Desactivado (Solo 1 eje)"),
            ],
            on_select=self._on_cambiar_ejes
        )
        self.dd_cc_intensidad = ft.Dropdown(
            label="Mensaje MIDI de intensidad", expand=True, disabled=True, border=borde_dd, text_size=13,
            value=self.motor.tipo_cc_intensidad,
            options=[
                ft.dropdown.Option(key="CC11", text="CC 11 — Expresión (Cuerdas/Pads)"),
                ft.dropdown.Option(key="CC7", text="CC 7 — Volumen de canal"),
                ft.dropdown.Option(key="CC1", text="CC 1 — Modulación / MIDI Learn"),
                ft.dropdown.Option(key="AFTERTOUCH", text="Aftertouch — Presión de canal"),
                ft.dropdown.Option(key="VELOCITY", text="Solo Velocity (Al pulsar nota)"),
            ],
            on_select=self._on_cambiar_cc_intensidad
        )
        self.dd_modo_sonido = ft.Dropdown(
            label="Comportamiento del sonido", expand=True, disabled=True, border=borde_dd, text_size=13,
            value=self.motor.modo_sonido,
            options=[
                ft.dropdown.Option(key="ARPA", text="Arpa (Pulso breve al cruzar)"),
                ft.dropdown.Option(key="LEGATO", text="Legato Continuo (Órgano / Cuerdas)"),
                ft.dropdown.Option(key="SOSTENIDO", text="Posición (Suena al mantener quieto)"),
            ],
            on_select=self._on_cambiar_modo_sonido
        )

        self.txt_tiempo_sostenido = ft.Text(
            f"Tiempo mantener posición: {self.tiempo_sostenido_s:.2f} s", size=12, color=TEXT_MUTED
        )
        self.slider_sostenido = ft.Slider(
            min=0.15, max=1.50, divisions=27, value=self.tiempo_sostenido_s, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_tiempo_sostenido
        )
        self.dd_efecto_haptico = ft.Dropdown(
            label="Pulso háptico al cambiar nota", expand=True, disabled=True, border=borde_dd, text_size=13,
            value="4",
            options=[ft.dropdown.Option(key="0", text="Sin vibración (Solo LED)")] + [
                ft.dropdown.Option(key=k, text=txt) for k, txt in EFECTOS_HAPTICOS
            ]
        )
        self.chk_drone = ft.Checkbox(
            label="Acompañamiento armónico de fondo (Acorde grave suave)",
            value=False, disabled=True, on_change=self._on_toggle_drone
        )
        self.chk_led_nota = ft.Checkbox(
            label="Sincronizar color LED de pulsera con la altura musical", value=True, disabled=True
        )

        self.columna_peldaños = ft.Column(spacing=6, alignment=ft.MainAxisAlignment.CENTER)
        self._reconstruir_peldaños_ui()

        self.txt_nota_actual = ft.Text("--", size=26, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")
        self.txt_detalle_ejes = ft.Text("Intensidad MIDI: -- | Octava: 0", size=11, color=TEXT_MUTED)
        self.txt_notas_totales = ft.Text("0", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")
        self.txt_dianas_totales = ft.Text("0", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")

    def _reconstruir_peldaños_ui(self):
        """
        Genera las barras visuales de la escala activa (agudos arriba, graves abajo)
        y actualiza las opciones del desplegable `dd_objetivo_diana`.
        """
        self.controles_peldaños = list()
        self.textos_peldaños = list()
        self.badges_peldaños = list()

        filas_visuales = list()
        opciones_diana = [ft.dropdown.Option(key="AUTO", text="Aleatoria (Automática)")]

        for idx in range(len(self.motor.intervalos)):
            nota_midi = self.motor.calcular_nota_peldano(idx)
            nombre_nota = self.motor.nota_a_texto(nota_midi)
            txt = ft.Text(f"{nombre_nota}  (MIDI {nota_midi})", size=13, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
            badge = ft.Text(f"Peldaño {idx + 1}", size=11, color=TEXT_MUTED)
            caja = ft.Container(
                height=33, padding=ft.Padding.symmetric(horizontal=14), border_radius=8,
                bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE), alignment=ft.Alignment.CENTER_LEFT,
                content=ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[txt, badge])
            )
            self.controles_peldaños.append(caja)
            self.textos_peldaños.append(txt)
            self.badges_peldaños.append(badge)
            filas_visuales.append(caja)
            opciones_diana.append(ft.dropdown.Option(key=str(idx), text=f"Peldaño {idx + 1}: {nombre_nota}"))

        filas_visuales.reverse()
        self.columna_peldaños.controls = filas_visuales

        self.dd_objetivo_diana.options = opciones_diana
        if self.motor.objetivo_diana_seleccionado != "AUTO" and int(self.motor.objetivo_diana_seleccionado) >= len(self.motor.intervalos):
            self.motor.objetivo_diana_seleccionado = "AUTO"
        self.dd_objetivo_diana.value = self.motor.objetivo_diana_seleccionado

    def construir(self) -> ft.Row:
        """
        Ensambla y devuelve el diseño de dos columnas de la actividad.

        Returns:
            ft.Row: Panel de configuración a la izquierda y teclado espacial en vivo a la derecha.
        """
        self.set_conectado(self.conectado)

        panel_izquierdo = ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=9,
                controls=[
                    self.lbl_config,
                    self.btn_activar_instrumento,
                    ft.Row(controls=[self.btn_modo_diana, self.dd_objetivo_diana], spacing=8),
                    ft.Divider(color=BORDER_SUBTLE, height=6),
                    ft.Row(controls=[self.dd_escala, self.dd_tonica], spacing=8),
                    ft.Row(controls=[self.dd_eje_notas, self.dd_segundo_eje], spacing=8),
                    ft.Row(controls=[self.dd_modo_sonido, self.dd_cc_intensidad], spacing=8),
                    ft.Column(controls=[self.txt_tiempo_sostenido, self.slider_sostenido], spacing=2),
                    self.dd_efecto_haptico,
                    self.chk_drone,
                    self.chk_led_nota,
                ]
            )
        )

        panel_derecho = ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=12,
                controls=[
                    self.lbl_visual,
                    self.columna_peldaños,
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Container(
                                expand=2, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2,
                                    controls=[
                                        ft.Text("NOTA ACTIVA", size=10, color=TEXT_MUTED),
                                        self.txt_nota_actual,
                                        self.txt_detalle_ejes,
                                    ]
                                )
                            ),
                            ft.Container(
                                expand=1, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6,
                                    controls=[ft.Text("NOTAS", size=10, color=TEXT_MUTED), self.txt_notas_totales]
                                )
                            ),
                            ft.Container(
                                expand=1, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6,
                                    controls=[ft.Text("DIANAS", size=10, color=TEXT_MUTED), self.txt_dianas_totales]
                                )
                            ),
                        ]
                    )
                ]
            )
        )

        self._pintar_peldaño_activo(self.indice_peldaño_actual)
        return ft.Row(controls=[panel_izquierdo, panel_derecho], spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)
    def set_conectado(self, estado: bool):
        """
        Habilita a todo color o atenúa en gris los controles según el estado del enlace BLE.

        Args:
            estado (bool): True si existe conexión BLE activa; False en caso contrario.
        """
        super().set_conectado(estado)
        deshabilitado = not estado

        for ctrl in (
            self.btn_activar_instrumento, self.btn_modo_diana, self.dd_objetivo_diana,
            self.dd_escala, self.dd_tonica, self.dd_eje_notas, self.dd_segundo_eje,
            self.dd_modo_sonido, self.slider_sostenido, self.dd_efecto_haptico,
            self.chk_drone, self.chk_led_nota
        ):
            ctrl.disabled = deshabilitado

        self.dd_cc_intensidad.disabled = deshabilitado or (self.funcion_segundo_eje != "INTENSIDAD")

        if estado:
            self.lbl_config.color = ACCENT_CYAN
            self.lbl_visual.color = ACCENT_CYAN
            self._actualizar_botones_principales()
            self.slider_sostenido.active_color = ACCENT_CYAN if self.motor.modo_sonido == "SOSTENIDO" else TEXT_MUTED
            self.txt_nota_actual.color = ACCENT_GREEN
            self.txt_notas_totales.color = ACCENT_AMBER
            self.txt_dianas_totales.color = ACCENT_CYAN
        else:
            self.page.run_task(self.detener)
            self.lbl_config.color = TEXT_MUTED
            self.lbl_visual.color = TEXT_MUTED
            self.btn_activar_instrumento.style = ft.ButtonStyle(
                bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=10)
            )
            self.slider_sostenido.active_color = TEXT_MUTED
            self.txt_nota_actual.color = TEXT_MUTED
            self.txt_notas_totales.color = TEXT_MUTED
            self.txt_dianas_totales.color = TEXT_MUTED
        self._pintar_peldaño_activo(-1)

    async def detener(self):
        """
        Silencia el instrumento, apaga notas MIDI activas, restaura el controlador MIDI
        continuo a 110 y devuelve el anillo LED de la pulsera a verde fijo.
        """
        self.instrumento_activo = False
        self.indice_peldaño_actual = -1
        self.indice_peldaño_candidato = -1
        self._ultima_intensidad_cc = -1
        self.motor.apagar_legato()
        self.motor.actualizar_drone(False)
        self.motor.actualizar_expresion_continua(110)
        self._actualizar_botones_principales()
        self._pintar_peldaño_activo(-1)
        if self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x03, efecto=0, bpm=0, r=52, g=211, b=153)
        await super().detener()

    def _actualizar_botones_principales(self):
        """Actualiza estilos, iconos y etiquetas de los botones de Instrumento y Modo Diana."""
        if not self.conectado:
            self.btn_activar_instrumento.content = "ACTIVAR INSTRUMENTO"
            self.btn_activar_instrumento.icon = ft.Icons.VOLUME_UP
            return

        if self.instrumento_activo:
            self.btn_activar_instrumento.content = "SILENCIAR INSTRUMENTO"
            self.btn_activar_instrumento.icon = ft.Icons.VOLUME_OFF
            self.btn_activar_instrumento.style = ft.ButtonStyle(
                bgcolor=ACCENT_AMBER, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=10)
            )
        else:
            self.btn_activar_instrumento.content = "ACTIVAR INSTRUMENTO"
            self.btn_activar_instrumento.icon = ft.Icons.VOLUME_UP
            self.btn_activar_instrumento.style = ft.ButtonStyle(
                bgcolor=ACCENT_GREEN, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=10)
            )

        self.btn_modo_diana.content = "Modo Diana: ON" if self.motor.modo_diana_activo else "Modo Diana: OFF"
        self.btn_modo_diana.style = ft.ButtonStyle(
            bgcolor=ACCENT_CYAN if self.motor.modo_diana_activo else BG_SUBCARD,
            color="#0D1117" if self.motor.modo_diana_activo else TEXT_MUTED,
            shape=ft.RoundedRectangleBorder(radius=10)
        )

    def actualizar_cursor(self):
        """
        Lee los ejes calibrados en tiempo real (~30 Hz), modula continuamente el parámetro
        MIDI seleccionado si el segundo eje controla intensidad, y dispara la nota y
        actualización visual de peldaños con latencia cero.
        """
        if not self.instrumento_activo or not self.conectado:
            return

        val_notas = self.cinematica.vertical_norm if self.eje_notas == "VERTICAL" else self.cinematica.horizontal_norm
        val_sec = self.cinematica.horizontal_norm if self.eje_notas == "VERTICAL" else self.cinematica.vertical_norm

        norm_notas = max(0.0, min(1.0, (val_notas + 1.0) / 2.0))
        norm_sec = max(0.0, min(1.0, (val_sec + 1.0) / 2.0))

        num_peldaños = len(self.motor.intervalos)
        idx = min(num_peldaños - 1, int(norm_notas * num_peldaños))

        velocidad_midi = 95
        desplazamiento_octava = 0
        if self.funcion_segundo_eje == "INTENSIDAD":
            velocidad_midi = int(35 + norm_sec * 92)
            if velocidad_midi != self._ultima_intensidad_cc:
                self._ultima_intensidad_cc = velocidad_midi
                self.motor.actualizar_expresion_continua(velocidad_midi)
        elif self.funcion_segundo_eje == "OCTAVA":
            desplazamiento_octava = -12 if norm_sec < 0.33 else (12 if norm_sec > 0.66 else 0)

        self.txt_detalle_ejes.value = (
            f"Intensidad MIDI ({self.motor.tipo_cc_intensidad}): {velocidad_midi}  |  Octava: {desplazamiento_octava // 12:+d}"
        )

        if self.motor.modo_sonido in ("ARPA", "LEGATO"):
            if idx != self.indice_peldaño_actual:
                self.indice_peldaño_actual = idx
                self._disparar_y_pintar_peldano(idx, velocidad_midi, desplazamiento_octava)
        else:
            ahora = time.monotonic()
            if idx != self.indice_peldaño_candidato:
                self.indice_peldaño_candidato = idx
                self.inicio_permanencia = ahora
                self.nota_disparada_sostenido = False
                self._pintar_peldaño_activo(idx, solo_preview=True)
            elif not self.nota_disparada_sostenido and (ahora - self.inicio_permanencia) >= self.tiempo_sostenido_s:
                self.nota_disparada_sostenido = True
                self.indice_peldaño_actual = idx
                self._disparar_y_pintar_peldano(idx, velocidad_midi, desplazamiento_octava)
    def _disparar_y_pintar_peldano(self, idx: int, velocidad_midi: int, desplazamiento_octava: int):
        """
        Ejecuta el disparo MIDI síncrono, actualiza al instante los indicadores y peldaños
        en pantalla, y envía el feedback háptico/LED por BLE de forma asíncrona.

        Args:
            idx (int): Índice del peldaño musical alcanzado.
            velocidad_midi (int): Intensidad dinámica MIDI (1-127).
            desplazamiento_octava (int): Transposición en semitonos (-12, 0 o +12).
        """
        nota_midi, diana_acertada = self.motor.tocar_peldano(idx, velocidad_midi, desplazamiento_octava)
        color_hex, _ = PALETA_PELDAÑOS[idx % len(PALETA_PELDAÑOS)]
        self.txt_nota_actual.value = self.motor.nota_a_texto(nota_midi)
        self.txt_nota_actual.color = color_hex
        self.txt_notas_totales.value = str(self.motor.notas_tocadas)
        self.txt_dianas_totales.value = str(self.motor.objetivos_alcanzados)
        self._pintar_peldaño_activo(idx, solo_preview=False)
        self.page.run_task(self._enviar_feedback_ble_peldano, idx, diana_acertada)

    async def _enviar_feedback_ble_peldano(self, idx: int, diana_acertada: bool):
        """
        Envía por Bluetooth Low Energy el pulso háptico y el color LED del peldaño alcanzado.

        Args:
            idx (int): Índice del peldaño musical.
            diana_acertada (bool): True si se acertó la diana (fuerza pulso de recompensa).
        """
        if not (self.conectado and self.ble):
            return
        _, (r, g, b) = PALETA_PELDAÑOS[idx % len(PALETA_PELDAÑOS)]
        efecto = 1 if diana_acertada else int(self.dd_efecto_haptico.value or 0)
        if efecto > 0:
            r_led, g_led, b_led = (52, 211, 153) if diana_acertada else (
                (r, g, b) if self.chk_led_nota.value else (52, 211, 153)
            )
            await self.ble.enviar_comando_control(cmd=0x01, efecto=efecto, bpm=0, r=r_led, g=g_led, b=b_led)
        elif self.chk_led_nota.value:
            await self.ble.enviar_comando_control(cmd=0x03, efecto=0, bpm=0, r=r, g=g, b=b)

    def _pintar_peldaño_activo(self, idx_activo: int, solo_preview: bool = False):
        """
        Ilumina el peldaño activo en pantalla y resalta con borde ámbar el objetivo Diana.

        Args:
            idx_activo (int): Índice del peldaño a resaltar (-1 para apagar todos).
            solo_preview (bool): True durante el tiempo de espera del modo 'SOSTENIDO'.
        """
        for i, caja in enumerate(self.controles_peldaños):
            color_hex, _ = PALETA_PELDAÑOS[i % len(PALETA_PELDAÑOS)]
            txt = self.textos_peldaños[i]
            badge = self.badges_peldaños[i]
            es_objetivo = (self.motor.modo_diana_activo and i == self.motor.indice_objetivo_diana)

            badge.value = "🎯 OBJETIVO" if es_objetivo else f"Peldaño {i + 1}"
            badge.color = ACCENT_AMBER if es_objetivo else TEXT_MUTED

            if i == idx_activo and not solo_preview:
                caja.bgcolor = color_hex
                caja.border = ft.Border.all(2, "#FFFFFF")
                txt.color = "#0D1117"
                badge.color = "#0D1117"
            elif i == idx_activo and solo_preview:
                caja.bgcolor = BG_SUBCARD
                caja.border = ft.Border.all(2, color_hex)
                txt.color = color_hex
            elif es_objetivo:
                caja.bgcolor = BG_SUBCARD
                caja.border = ft.Border.all(2, ACCENT_AMBER)
                txt.color = ACCENT_AMBER
            else:
                caja.bgcolor = BG_SUBCARD
                caja.border = ft.Border.all(1, BORDER_SUBTLE)
                txt.color = TEXT_MUTED if not self.conectado else "#E6EDF3"

    async def _on_toggle_instrumento(self, e):
        """Enciende o silencia el instrumento espacial y gestiona Legato, Drone y volumen CC."""
        if not self.conectado:
            return
        self.instrumento_activo = not self.instrumento_activo
        self.indice_peldaño_actual = -1
        self.indice_peldaño_candidato = -1
        self._ultima_intensidad_cc = -1
        self.motor.apagar_legato()
        self.motor.actualizar_drone(self.instrumento_activo and bool(self.chk_drone.value))
        if not self.instrumento_activo:
            self.motor.actualizar_expresion_continua(110)
        self._actualizar_botones_principales()
        self._pintar_peldaño_activo(-1)
        if not self.instrumento_activo and self.ble:
            await self.ble.enviar_comando_control(cmd=0x03, efecto=0, bpm=0, r=52, g=211, b=153)
        self.page.update()

    def _on_toggle_diana(self, e):
        """Activa o desactiva el reto por objetivos guiados en los peldaños."""
        self.motor.modo_diana_activo = not self.motor.modo_diana_activo
        if self.motor.modo_diana_activo:
            self.motor.elegir_nuevo_objetivo_diana(evitar_idx=self.indice_peldaño_actual)
        else:
            self.motor.indice_objetivo_diana = -1
        self._actualizar_botones_principales()
        self._pintar_peldaño_activo(self.indice_peldaño_actual)
        self.page.update()

    def _on_cambiar_objetivo_diana(self, e):
        """Fija una nota objetivo concreta o vuelve al modo aleatorio."""
        val = e.control.value or str(e.data or "")
        if val:
            self.motor.objetivo_diana_seleccionado = val
            if self.motor.modo_diana_activo:
                self.motor.elegir_nuevo_objetivo_diana(evitar_idx=self.indice_peldaño_actual)
                self._pintar_peldaño_activo(self.indice_peldaño_actual)
            self.page.update()

    def _on_toggle_drone(self, e):
        """Enciende o apaga el acompañamiento armónico grave."""
        self.motor.actualizar_drone(self.instrumento_activo and bool(self.chk_drone.value) and self.conectado)

    def _on_cambiar_escala(self, e):
        """Cambia la escala musical cuantizada y reconstruye los peldaños visuales."""
        val = e.control.value or str(e.data or "")
        if val in ESCALAS_TERAPEUTICAS:
            self.motor.apagar_legato()
            self.motor.escala_actual = val
            self.indice_peldaño_actual = -1
            self._reconstruir_peldaños_ui()
            if self.motor.modo_diana_activo:
                self.motor.elegir_nuevo_objetivo_diana()
            self._pintar_peldaño_activo(-1)
            self.page.update()

    def _on_cambiar_tonica(self, e):
        """Actualiza la nota raíz (tónica) y refresca peldaños y acompañamiento Drone."""
        val = e.control.value or str(e.data or "")
        if val.isdigit():
            self.motor.apagar_legato()
            self.motor.tonica_midi = int(val)
            self.indice_peldaño_actual = -1
            self._reconstruir_peldaños_ui()
            self.motor.actualizar_drone(self.instrumento_activo and bool(self.chk_drone.value) and self.conectado)
            if self.motor.modo_diana_activo:
                self.motor.elegir_nuevo_objetivo_diana()
            self._pintar_peldaño_activo(-1)
            self.page.update()

    def _on_cambiar_ejes(self, e):
        """Actualiza la asignación del eje principal de notas y del eje secundario."""
        if self.dd_eje_notas.value:
            self.eje_notas = self.dd_eje_notas.value
        if self.dd_segundo_eje.value:
            self.funcion_segundo_eje = self.dd_segundo_eje.value
        self.dd_cc_intensidad.disabled = (not self.conectado) or (self.funcion_segundo_eje != "INTENSIDAD")
        self._ultima_intensidad_cc = -1
        if self.funcion_segundo_eje != "INTENSIDAD":
            self.motor.actualizar_expresion_continua(110)
        self.motor.apagar_legato()
        self.indice_peldaño_actual = -1
        self.page.update()

    def _on_cambiar_cc_intensidad(self, e):
        """
        Actualiza el tipo de mensaje MIDI continuo (`CC11`, `CC7`, `CC1`, `AFTERTOUCH`
        o `VELOCITY`) empleado para modular la dinámica en tiempo real con el segundo eje.
        """
        val = (e.control.value or str(e.data or "")).upper()
        for clave in ("CC11", "CC7", "CC1", "AFTERTOUCH", "VELOCITY"):
            if clave in val:
                self.motor.tipo_cc_intensidad = clave
                break
        self._ultima_intensidad_cc = -1
        self.page.update()

    def _on_cambiar_modo_sonido(self, e):
        """Alterna entre 'ARPA', 'LEGATO' continuo o 'SOSTENIDO' al mantener posición."""
        val = (e.control.value or str(e.data or "")).upper()
        if "LEGATO" in val:
            self.motor.modo_sonido = "LEGATO"
        elif "SOSTENIDO" in val or "POSICI" in val:
            self.motor.modo_sonido = "SOSTENIDO"
        else:
            self.motor.modo_sonido = "ARPA"

        self.motor.apagar_legato()
        self.indice_peldaño_actual = -1
        self.indice_peldaño_candidato = -1
        self.slider_sostenido.active_color = ACCENT_CYAN if self.motor.modo_sonido == "SOSTENIDO" else TEXT_MUTED
        self.page.update()

    def _on_cambiar_tiempo_sostenido(self, e):
        """Actualiza el tiempo requerido de quietud para disparar nota en modo 'SOSTENIDO'."""
        self.tiempo_sostenido_s = round(self.slider_sostenido.value, 2)
        self.txt_tiempo_sostenido.value = f"Tiempo mantener posición: {self.tiempo_sostenido_s:.2f} s"
        self.page.update()
