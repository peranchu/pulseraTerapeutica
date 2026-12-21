"""
Actividad 2: Eco Rítmico Terapeuta -> Paciente (ui/actividades/eco_ritmico.py).

Implementa un ejercicio terapéutico interactivo de imitación y memoria auditivo-motora
(Call & Response) con filtro anti-rebote de 180 ms, notas MIDI configurables por el
terapeuta para ambos participantes y dos modos clínicos de evaluación:
- Modo CONTEO (Cantidad): Evalúa exclusivamente que el paciente ejecute el mismo
  número de golpes que envió el terapeuta, a su propio ritmo y sin penalizar pausas.
- Modo RITMO (Silencios / IOI): Evalúa la precisión temporal reproduciendo los intervalos
  exactos (silencios) entre los pulsos marcados por el terapeuta.
"""

import asyncio
import time
import flet as ft
from ui.actividades.base import ActividadBase
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, TEXT_MUTED,
    EFECTOS_HAPTICOS, COLORES_LED
)

# Catálogo de notas MIDI habituales en musicoterapia y percusión/melodía DAW
NOTAS_MIDI_ECO = [
    ("36", "C2 (36) - Bombo / Grave"),
    ("48", "C3 (48) - Do3"),
    ("55", "G3 (55) - Sol3"),
    ("60", "C4 (60) - Do4 Central"),
    ("62", "D4 (62) - Re4"),
    ("64", "E4 (64) - Mi4"),
    ("65", "F4 (65) - Fa4"),
    ("67", "G4 (67) - Sol4"),
    ("69", "A4 (69) - La4"),
    ("71", "B4 (71) - Si4"),
    ("72", "C5 (72) - Do5 Agudo"),
    ("76", "E5 (76) - Mi5 Campana"),
]

class EcoRitmico(ActividadBase):
    """
    Ejercicio terapéutico de imitación de patrones rítmicos por turnos (Call & Response).

    Attributes:
        id_actividad (str): Identificador único interno ('eco_ritmico').
        titulo (str): Etiqueta visible en el selector superior de actividades.
        icono (str): Icono de Flet asociado a la actividad.
        fase (str): Estado actual ('ESPERA', 'TERAPEUTA', 'PACIENTE', 'RESULTADO').
        tarea_timeout (asyncio.Task | None): Tarea asíncrona para cambio automático de turno.
        tiempos_terapeuta (list[float]): Marcas monotónicas (s) de pulsos del terapeuta.
        tiempos_paciente (list[float]): Marcas monotónicas (s) de golpes del paciente.
        ultimo_pulso_terapeuta (float): Instante del último pulso válido (filtro anti-rebote).
        debounce_s (float): Tiempo mínimo entre pulsaciones válidas (0.18 s) para evitar rebotes.
        modo_evaluacion (str): Criterio activo ('CONTEO' o 'RITMO').
        nota_terapeuta (int): Número de nota MIDI enviada cuando pulsa el terapeuta (defecto: 60).
        nota_paciente (int): Número de nota MIDI enviada cuando responde el paciente (defecto: 67).
        pausa_cambio_turno (float): Silencio requerido (s) para ceder el turno al paciente.
        eje_control (str): Eje articular evaluado ('VERTICAL' o 'HORIZONTAL').
        umbral_disparo (float): Fracción del rango calibrado para registrar golpe (0.30 a 0.95).
        tolerancia_ms (int): Margen temporal de referencia en ms para modo 'RITMO'.
        gesto_armado (bool): Bandera de histéresis para evitar disparos múltiples del sensor.
        secuencias_completadas (int): Contador acumulado de secuencias finalizadas.
        precisiones_sesion (list[float]): Historial porcentual de precisión en la sesión.
    """

    id_actividad = "eco_ritmico"
    titulo = "2. Eco Rítmico"
    icono = ft.Icons.RECORD_VOICE_OVER

    def __init__(self, page: ft.Page, cinematica, ble, midi=None):
        """
        Inicializa estados, filtros anti-rebote, parámetros clínicos y controles Flet.

        Args:
            page (ft.Page): Página principal de Flet.
            cinematica (ProcesadorCinematico): Motor cinemático con rangos calibrados.
            ble (GestorBLE): Cliente Bluetooth Low Energy de la pulsera.
            midi (GestorMIDI, opcional): Controlador de salida MIDI hacia el DAW.
        """
        super().__init__(page, cinematica, ble, midi)

        self.fase = "ESPERA"
        self.tarea_timeout: asyncio.Task | None = None

        self.tiempos_terapeuta: list[float] = []
        self.tiempos_paciente: list[float] = []
        self.ultimo_pulso_terapeuta = 0.0
        self.debounce_s = 0.18

        # Configuración clínica y musical del ejercicio
        self.modo_evaluacion = "CONTEO"
        self.nota_terapeuta = 60  # Do4 por defecto
        self.nota_paciente = 67   # Sol4 por defecto
        self.pausa_cambio_turno = 1.5
        self.eje_control = "VERTICAL"
        self.umbral_disparo = 0.65
        self.tolerancia_ms = 220
        self.gesto_armado = True

        self.secuencias_completadas = 0
        self.precisiones_sesion: list[float] = []

        # Encabezados
        self.lbl_config = ft.Text("CONFIGURACIÓN DEL ECO RÍTMICO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.lbl_turno = ft.Text("TURNO Y SECUENCIA EN VIVO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)

        # Botones principales
        self.btn_enviar_pulso = ft.FilledButton(
            "ENVIAR PULSO (O BARRA ESPACIADORA)",
            icon=ft.Icons.TOUCH_APP,
            height=50,
            disabled=True,
            style=ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_pulsar_terapeuta
        )
        self.btn_cancelar_secuencia = ft.OutlinedButton(
            "Cancelar / Limpiar",
            icon=ft.Icons.CLEAR,
            height=38,
            disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._on_cancelar_secuencia
        )

        # Selector del modo de evaluación y Eje
        self.dd_modo_eval = ft.Dropdown(
            label="Modo de evaluación", expand=True, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value=self.modo_evaluacion,
            options=[
                ft.dropdown.Option(key="CONTEO", text="Conteo de golpes (Sin pausas)"),
                ft.dropdown.Option(key="RITMO", text="Ritmo exacto (Con silencios)"),
            ],
            on_select=self._on_cambiar_modo_eval
        )
        self.dd_eje = ft.Dropdown(
            label="Eje de respuesta", expand=True, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value=self.eje_control,
            options=[
                ft.dropdown.Option(key="VERTICAL", text="Vertical (Arriba / Abajo)"),
                ft.dropdown.Option(key="HORIZONTAL", text="Horizontal (Izq / Der)"),
            ],
            on_select=self._on_cambiar_eje
        )

        # Deslizadores de pausa y umbral
        self.txt_pausa = ft.Text(f"Pausa cambio turno: {self.pausa_cambio_turno:.1f} s", size=12, color=TEXT_MUTED)
        self.slider_pausa = ft.Slider(
            min=0.8, max=3.0, divisions=22, value=self.pausa_cambio_turno, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_pausa
        )
        self.txt_umbral = ft.Text(f"Umbral golpe: {int(self.umbral_disparo * 100)}%", size=12, color=TEXT_MUTED)
        self.slider_umbral = ft.Slider(
            min=0.30, max=0.95, divisions=13, value=self.umbral_disparo, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_umbral
        )

        # Configuración de estímulos hápticos, LED y notas MIDI seleccionables
        self.dd_efecto_terapeuta = ft.Dropdown(
            label="Vibración terapeuta", expand=True, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value="1",
            options=[ft.dropdown.Option(key=k, text=txt) for k, txt in EFECTOS_HAPTICOS]
        )
        self.dd_color_terapeuta = ft.Dropdown(
            label="Color pulso", width=155, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value="Ámbar Pulso",
            options=[ft.dropdown.Option(c) for c in COLORES_LED.keys()]
        )
        self.chk_midi = ft.Checkbox(label="Activar sonido MIDI en DAW", value=True, disabled=True)
        self.dd_nota_terapeuta = ft.Dropdown(
            label="Nota MIDI Terapeuta", expand=True, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value=str(self.nota_terapeuta),
            options=[ft.dropdown.Option(key=k, text=txt) for k, txt in NOTAS_MIDI_ECO],
            on_select=self._on_cambiar_notas_midi
        )
        self.dd_nota_paciente = ft.Dropdown(
            label="Nota MIDI Paciente", expand=True, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value=str(self.nota_paciente),
            options=[ft.dropdown.Option(key=k, text=txt) for k, txt in NOTAS_MIDI_ECO],
            on_select=self._on_cambiar_notas_midi
        )
        # Banner informativo de fase activa
        self.txt_estado_turno = ft.Text(
            "ESPERANDO PATRÓN DEL TERAPEUTA",
            size=16, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )
        self.txt_subestado_turno = ft.Text(
            "Pulsa el botón o la barra espaciadora para enviar pulsos.",
            size=12, color=TEXT_MUTED
        )
        self.banner_turno = ft.Container(
            padding=14, border_radius=12, bgcolor=BG_SUBCARD, border=ft.Border.all(2, BORDER_SUBTLE),
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
                controls=[self.txt_estado_turno, self.txt_subestado_turno]
            )
        )

        # Contenedor dinámico para los nodos visuales de la secuencia
        self.fila_nodos_golpes = ft.Row(
            controls=[ft.Text("Sin secuencia activa", size=12, color=TEXT_MUTED)],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
            wrap=True
        )

        # Barra de recorrido articular en tiempo real
        self.barra_recorrido = ft.ProgressBar(value=0.0, height=12, color=TEXT_MUTED, bgcolor=BG_SUBCARD, border_radius=6)
        self.txt_recorrido = ft.Text("Recorrido paciente: 0% (Meta: 65%)", size=12, color=TEXT_MUTED)

        # KPIs de rendimiento
        self.txt_stat_ultima = ft.Text("-- %", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")
        self.txt_stat_media = ft.Text("-- %", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")
        self.txt_stat_secuencias = ft.Text("0", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")

    def construir(self) -> ft.Row:
        """
        Ensambla y devuelve la interfaz de dos columnas del Eco Rítmico.

        Returns:
            ft.Row: Fila principal con controles a la izquierda y visualizador a la derecha.
        """
        self.set_conectado(self.conectado)

        panel_izquierdo = ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=10,
                controls=[
                    self.lbl_config,
                    self.btn_enviar_pulso,
                    self.btn_cancelar_secuencia,
                    ft.Divider(color=BORDER_SUBTLE, height=6),
                    ft.Row(controls=[self.dd_modo_eval, self.dd_eje], spacing=8),
                    ft.Row(
                        spacing=12,
                        controls=[
                            ft.Column(controls=[self.txt_pausa, self.slider_pausa], expand=1, spacing=2),
                            ft.Column(controls=[self.txt_umbral, self.slider_umbral], expand=1, spacing=2),
                        ]
                    ),
                    ft.Row(controls=[self.dd_efecto_terapeuta, self.dd_color_terapeuta], spacing=8),
                    self.chk_midi,
                    ft.Row(controls=[self.dd_nota_terapeuta, self.dd_nota_paciente], spacing=8),
                ]
            )
        )

        def tarjeta_kpi(titulo: str, control_valor: ft.Text) -> ft.Container:
            """Crea una tarjeta visual uniforme para mostrar un KPI numérico."""
            return ft.Container(
                expand=1, padding=12, border_radius=12, bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE),
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
                    controls=[ft.Text(titulo, size=11, color=TEXT_MUTED), control_valor]
                )
            )

        panel_derecho = ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=14,
                controls=[
                    self.lbl_turno,
                    self.banner_turno,
                    ft.Container(
                        padding=14, border_radius=12, bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE),
                        alignment=ft.Alignment.CENTER,
                        content=self.fila_nodos_golpes
                    ),
                    ft.Column(spacing=4, controls=[self.txt_recorrido, self.barra_recorrido]),
                    ft.Row(
                        spacing=10,
                        controls=[
                            tarjeta_kpi("ÚLTIMA SECUENCIA", self.txt_stat_ultima),
                            tarjeta_kpi("MEDIA DE SESIÓN", self.txt_stat_media),
                            tarjeta_kpi("SECUENCIAS COMPLETADAS", self.txt_stat_secuencias),
                        ]
                    )
                ]
            )
        )

        return ft.Row(controls=[panel_izquierdo, panel_derecho], spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)
    def set_conectado(self, estado: bool):
        """
        Habilita a todo color o atenúa en escala de grises los controles según el enlace BLE.

        Args:
            estado (bool): True si existe conexión BLE activa; False en caso contrario.
        """
        super().set_conectado(estado)
        deshabilitado = not estado

        for ctrl in (
            self.btn_enviar_pulso, self.btn_cancelar_secuencia,
            self.dd_modo_eval, self.dd_eje, self.slider_pausa, self.slider_umbral,
            self.dd_efecto_terapeuta, self.dd_color_terapeuta, self.chk_midi,
            self.dd_nota_terapeuta, self.dd_nota_paciente
        ):
            ctrl.disabled = deshabilitado

        if estado:
            self.lbl_config.color = ACCENT_CYAN
            self.lbl_turno.color = ACCENT_CYAN
            self.btn_enviar_pulso.style = ft.ButtonStyle(
                bgcolor=ACCENT_AMBER, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=10)
            )
            self.slider_pausa.active_color = ACCENT_CYAN
            self.slider_umbral.active_color = ACCENT_AMBER
            self.barra_recorrido.color = ACCENT_GREEN
            self.txt_stat_ultima.color = ACCENT_GREEN
            self.txt_stat_media.color = ACCENT_CYAN
            self.txt_stat_secuencias.color = ACCENT_AMBER
            if self.fase == "ESPERA":
                self._pintar_banner("ESPERA")
        else:
            self.page.run_task(self.detener)
            self.lbl_config.color = TEXT_MUTED
            self.lbl_turno.color = TEXT_MUTED
            self.btn_enviar_pulso.style = ft.ButtonStyle(
                bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=10)
            )
            self.slider_pausa.active_color = TEXT_MUTED
            self.slider_umbral.active_color = TEXT_MUTED
            self.barra_recorrido.color = TEXT_MUTED
            self.txt_stat_ultima.color = TEXT_MUTED
            self.txt_stat_media.color = TEXT_MUTED
            self.txt_stat_secuencias.color = TEXT_MUTED
            self.banner_turno.border = ft.Border.all(2, BORDER_SUBTLE)
            self.txt_estado_turno.color = TEXT_MUTED

    async def detener(self):
        """
        Cancela temporizadores pendientes, limpia buffers temporales y devuelve el LED
        de la pulsera a verde fijo indicando que permanece conectada.
        """
        if self.tarea_timeout and not self.tarea_timeout.done():
            self.tarea_timeout.cancel()
        self.tarea_timeout = None
        self.fase = "ESPERA"
        self.tiempos_terapeuta.clear()
        self.tiempos_paciente.clear()
        if self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x03, efecto=0, bpm=0, r=52, g=211, b=153)
        await super().detener()

    def on_tecla(self, tecla: str) -> bool:
        """
        Captura la barra espaciadora para marcar pulsos del terapeuta sin disparar clics dobles.

        Args:
            tecla (str): Tecla recibida desde el evento global de teclado.

        Returns:
            bool: True si se consumió la barra espaciadora.
        """
        es_espacio = (tecla == " " or str(tecla).lower() == "space")
        if es_espacio and self.conectado and self.fase in ("ESPERA", "TERAPEUTA", "RESULTADO"):
            self.page.run_task(self._on_pulsar_terapeuta, None)
            return True
        return False

    async def _on_pulsar_terapeuta(self, e):
        """
        Registra un pulso enviado por el musicoterapeuta aplicando filtro anti-rebote (180 ms)
        y reinicia el temporizador silencioso para ceder el turno al paciente.

        Args:
            e (ft.ControlEvent | None): Evento de clic o None si proviene de barra espaciadora.
        """
        if not self.conectado:
            return

        ahora = time.monotonic()
        if (ahora - self.ultimo_pulso_terapeuta) < self.debounce_s:
            return

        if self.fase in ("ESPERA", "RESULTADO"):
            self.tiempos_terapeuta.clear()
            self.tiempos_paciente.clear()
            self.fase = "TERAPEUTA"

        if self.fase != "TERAPEUTA":
            return

        self.tiempos_terapeuta.append(ahora)
        self.ultimo_pulso_terapeuta = ahora

        # Estímulo háptico + destello RGB en la pulsera del paciente
        efecto = int(self.dd_efecto_terapeuta.value or 1)
        r, g, b = COLORES_LED.get(self.dd_color_terapeuta.value, (245, 158, 11))
        if self.ble:
            await self.ble.enviar_comando_control(cmd=0x01, efecto=efecto, bpm=0, r=r, g=g, b=b)

        # Nota MIDI seleccionada para el terapeuta
        if self.chk_midi.value and self.midi and self.midi.conectado:
            self.midi.tocar_notas((self.nota_terapeuta,), velocidad=105, duracion=0.14)

        self._pintar_banner("TERAPEUTA")
        self._refrescar_nodos()
        self.page.update()

        if self.tarea_timeout and not self.tarea_timeout.done():
            self.tarea_timeout.cancel()
        self.tarea_timeout = self.page.run_task(self._esperar_cambio_turno)

    async def _esperar_cambio_turno(self):
        """
        Espera `pausa_cambio_turno` segundos de silencio tras el último toque del terapeuta
        y cede automáticamente el turno al paciente (LED verde).
        """
        try:
            await asyncio.sleep(self.pausa_cambio_turno)
            if self.fase == "TERAPEUTA" and len(self.tiempos_terapeuta) > 0:
                self.fase = "PACIENTE"
                self.tiempos_paciente.clear()
                self.gesto_armado = True
                self.btn_enviar_pulso.disabled = True

                if self.conectado and self.ble:
                    await self.ble.enviar_comando_control(cmd=0x03, efecto=0, bpm=0, r=52, g=211, b=153)

                self._pintar_banner("PACIENTE")
                self._refrescar_nodos()
                self.page.update()
        except asyncio.CancelledError:
            pass
    def actualizar_cursor(self):
        """
        Actualiza la barra de recorrido en vivo y detecta los golpes del paciente
        con histéresis durante la fase 'PACIENTE'.
        """
        valor = abs(self.cinematica.vertical_norm if self.eje_control == "VERTICAL" else self.cinematica.horizontal_norm)
        self.barra_recorrido.value = min(1.0, valor)
        self.txt_recorrido.value = f"Recorrido paciente: {int(valor * 100)}% (Meta: {int(self.umbral_disparo * 100)}%)"

        if self.fase != "PACIENTE":
            return

        if self.gesto_armado and valor >= self.umbral_disparo:
            self.gesto_armado = False
            self.page.run_task(self._registrar_golpe_paciente)
        elif not self.gesto_armado and valor < (self.umbral_disparo * 0.5):
            self.gesto_armado = True

    async def _registrar_golpe_paciente(self):
        """
        Registra un golpe ejecutado por el paciente con doble feedback (nota MIDI configurada
        + vibración suave) y dispara la evaluación final al igualar el número de pulsos.
        """
        if self.fase != "PACIENTE":
            return

        self.tiempos_paciente.append(time.monotonic())

        if self.chk_midi.value and self.midi and self.midi.conectado:
            self.midi.tocar_notas((self.nota_paciente,), velocidad=100, duracion=0.14)

        if self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x01, efecto=4, bpm=0, r=52, g=211, b=153)

        self._refrescar_nodos()

        if len(self.tiempos_paciente) >= len(self.tiempos_terapeuta):
            self._evaluar_secuencia()
        else:
            self._pintar_banner("PACIENTE")
        self.page.update()

    def _evaluar_secuencia(self):
        """
        Calcula la puntuación final según el modo seleccionado por el terapeuta:
        - 'CONTEO': 100% al completar los N golpes requeridos sin penalizar las pausas.
        - 'RITMO': Evalúa la similitud temporal (IOI) de los silencios entre golpes.
        """
        self.fase = "RESULTADO"
        self.btn_enviar_pulso.disabled = not self.conectado

        n = len(self.tiempos_terapeuta)
        if self.modo_evaluacion == "CONTEO" or n == 1:
            precision = 100
        else:
            puntuaciones_intervalo = []
            for i in range(1, n):
                dt_terapeuta = self.tiempos_terapeuta[i] - self.tiempos_terapeuta[i - 1]
                dt_paciente = self.tiempos_paciente[i] - self.tiempos_paciente[i - 1]
                error_ms = abs(dt_paciente - dt_terapeuta) * 1000.0
                score = max(0.0, 100.0 * (1.0 - (error_ms / (self.tolerancia_ms * 2.0))))
                puntuaciones_intervalo.append(score)
            precision = int(sum(puntuaciones_intervalo) / len(puntuaciones_intervalo))

        self.secuencias_completadas += 1
        self.precisiones_sesion.append(precision)
        media = int(sum(self.precisiones_sesion) / len(self.precisiones_sesion))

        self.txt_stat_ultima.value = f"{precision} %"
        self.txt_stat_media.value = f"{media} %"
        self.txt_stat_secuencias.value = str(self.secuencias_completadas)

        self._pintar_banner("RESULTADO", precision=precision)

    def _pintar_banner(self, fase: str, precision: int = 0):
        """
        Actualiza borde, título y subtítulo del banner superior según la fase activa.

        Args:
            fase (str): Identificador de fase ('ESPERA', 'TERAPEUTA', 'PACIENTE', 'RESULTADO').
            precision (int, opcional): Porcentaje de acierto obtenido al finalizar.
        """
        if fase == "ESPERA":
            self.banner_turno.border = ft.Border.all(2, BORDER_SUBTLE)
            self.txt_estado_turno.value = "LISTO — ESPERANDO PATRÓN DEL TERAPEUTA"
            self.txt_estado_turno.color = ACCENT_CYAN
            self.txt_subestado_turno.value = "Pulsa el botón o la barra espaciadora para enviar pulsos."
        elif fase == "TERAPEUTA":
            self.banner_turno.border = ft.Border.all(2, ACCENT_AMBER)
            self.txt_estado_turno.value = f"GRABANDO PATRÓN ({len(self.tiempos_terapeuta)} pulsos)"
            self.txt_estado_turno.color = ACCENT_AMBER
            self.txt_subestado_turno.value = f"El turno pasará al paciente tras {self.pausa_cambio_turno:.1f} s sin pulsar."
        elif fase == "PACIENTE":
            faltan = len(self.tiempos_terapeuta) - len(self.tiempos_paciente)
            self.banner_turno.border = ft.Border.all(2, ACCENT_GREEN)
            self.txt_estado_turno.value = "¡TURNO DEL PACIENTE!"
            self.txt_estado_turno.color = ACCENT_GREEN
            modo_txt = "a tu ritmo" if self.modo_evaluacion == "CONTEO" else "imitando los silencios"
            self.txt_subestado_turno.value = f"Haz {faltan} golpes más ({modo_txt})."
        elif fase == "RESULTADO":
            color_res = ACCENT_GREEN if precision >= 70 else ACCENT_AMBER
            self.banner_turno.border = ft.Border.all(2, color_res)
            if self.modo_evaluacion == "CONTEO":
                self.txt_estado_turno.value = f"¡CONTEO COMPLETADO! ({len(self.tiempos_paciente)}/{len(self.tiempos_terapeuta)} golpes)"
            else:
                self.txt_estado_turno.value = f"SECUENCIA COMPLETADA — PRECISIÓN RÍTMICA: {precision}%"
            self.txt_estado_turno.color = color_res
            self.txt_subestado_turno.value = "Pulsa el botón o la barra espaciadora para una nueva secuencia."

    def _refrescar_nodos(self):
        """
        Renderiza los círculos de cada golpe y, en modo 'RITMO', muestra también los
        tiempos de silencio (en segundos) entre pulsos consecutivos.
        """
        total = len(self.tiempos_terapeuta)
        hechos = len(self.tiempos_paciente)
        if total == 0:
            self.fila_nodos_golpes.controls = [ft.Text("Sin secuencia activa", size=12, color=TEXT_MUTED)]
            return

        nodos = []
        for i in range(total):
            if i > 0 and self.modo_evaluacion == "RITMO":
                dt_s = self.tiempos_terapeuta[i] - self.tiempos_terapeuta[i - 1]
                nodos.append(ft.Text(f"·{dt_s:.1f}s·", size=11, color=TEXT_MUTED, font_family="Consolas"))

            completado = (i < hechos)
            nodos.append(
                ft.Container(
                    width=36, height=36, border_radius=18,
                    bgcolor=ACCENT_GREEN if completado else ACCENT_AMBER,
                    border=ft.Border.all(2, "#FFFFFF" if completado else BORDER_SUBTLE),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(str(i + 1), size=14, weight=ft.FontWeight.BOLD, color="#0D1117")
                )
            )
        self.fila_nodos_golpes.controls = nodos

    async def _on_cancelar_secuencia(self, e):
        """Cancela la secuencia actual, limpia registros y devuelve el LED a verde."""
        if self.tarea_timeout and not self.tarea_timeout.done():
            self.tarea_timeout.cancel()
        self.fase = "ESPERA"
        self.tiempos_terapeuta.clear()
        self.tiempos_paciente.clear()
        self.btn_enviar_pulso.disabled = not self.conectado
        self._pintar_banner("ESPERA")
        self._refrescar_nodos()
        if self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x03, efecto=0, bpm=0, r=52, g=211, b=153)
        self.page.update()

    def _on_cambiar_modo_eval(self, e):
        """Alterna entre evaluación por cantidad de golpes ('CONTEO') o cadencia ('RITMO')."""
        if self.dd_modo_eval.value:
            self.modo_evaluacion = self.dd_modo_eval.value
            self._refrescar_nodos()
            self.page.update()

    def _on_cambiar_eje(self, e):
        """Actualiza el eje articular empleado para detectar los golpes del paciente."""
        if self.dd_eje.value:
            self.eje_control = self.dd_eje.value
            self.gesto_armado = True
            self.page.update()

    def _on_cambiar_pausa(self, e):
        """Actualiza el tiempo de silencio necesario para ceder el turno al paciente."""
        self.pausa_cambio_turno = round(self.slider_pausa.value, 1)
        self.txt_pausa.value = f"Pausa cambio turno: {self.pausa_cambio_turno:.1f} s"
        self.page.update()

    def _on_cambiar_umbral(self, e):
        """Actualiza el porcentaje de rango calibrado requerido para registrar un golpe."""
        self.umbral_disparo = round(self.slider_umbral.value, 2)
        self.txt_umbral.value = f"Umbral golpe: {int(self.umbral_disparo * 100)}%"
        self.page.update()

    def _on_cambiar_notas_midi(self, e):
        """Actualiza las notas MIDI asignadas al terapeuta y al paciente."""
        if self.dd_nota_terapeuta.value:
            self.nota_terapeuta = int(self.dd_nota_terapeuta.value)
        if self.dd_nota_paciente.value:
            self.nota_paciente = int(self.dd_nota_paciente.value)
