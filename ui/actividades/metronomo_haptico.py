"""
Actividad 1: Metrónomo Háptico Interactivo (ui/actividades/metronomo_haptico.py).

Entrena la sincronización sensoriomotora y el ritmo del paciente combinando:
- Estímulo rítmico multimodal: pulsos vibratorios (DRV2605L), destellos RGB (WS2812B)
  con acentuación en el primer tiempo del compás y claqueta sonora MIDI opcional.
- Detección de movimiento con histéresis: registra cada golpe intencional cuando el
  paciente supera el umbral de rango calibrado en el eje seleccionado.
- Evaluación temporal en tiempo real: mide el desfase en milisegundos respecto al pulso
  más cercano y calcula el porcentaje de acierto rítmico de la sesión.
"""

import asyncio
import time
import flet as ft
from ui.actividades.base import ActividadBase
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, ACCENT_RED, TEXT_MUTED,
    EFECTOS_HAPTICOS, COLORES_LED
)


class MetronomoHaptico(ActividadBase):
    """
    Ejercicio terapéutico de sincronización rítmica mediante metrónomo háptico-visual.
    """

    id_actividad = "metronomo"
    titulo = "1. Metrónomo Háptico"
    icono = ft.Icons.AV_TIMER

    def __init__(self, page: ft.Page, cinematica, ble, midi=None):
        """
        Inicializa los parámetros clínicos, variables de tiempo y controles Flet del metrónomo.

        Args:
            page (ft.Page): Página principal de Flet.
            cinematica (ProcesadorCinematico): Motor cinemático con rangos calibrados.
            ble (GestorBLE): Cliente Bluetooth Low Energy de la pulsera.
            midi (GestorMIDI, opcional): Controlador de salida MIDI hacia el DAW.
        """
        super().__init__(page, cinematica, ble, midi)

        # Estado de ejecución del reloj rítmico
        self.en_marcha = False
        self.tarea_reloj: asyncio.Task | None = None
        self.bpm = 70
        self.compas = 4
        self.tiempo_actual = 0
        self.t_ultimo_pulso = 0.0
        self.intervalo_pulso = 60.0 / self.bpm

        # Configuración del gesto y ventana de evaluación
        self.eje_control = "VERTICAL"   # "VERTICAL" o "HORIZONTAL"
        self.umbral_disparo = 0.65      # 65% del rango calibrado
        self.tolerancia_ms = 150        # Margen de acierto en ±ms
        self.gesto_armado = True        # Histéresis para evitar disparos múltiples

        # Estadísticas de la sesión en curso
        self.golpes_totales = 0
        self.golpes_acertados = 0
        self.desviaciones_ms: list[float] = []

        # Encabezados de sección
        self.lbl_config = ft.Text("CONFIGURACIÓN RÍTMICA Y GESTUAL", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.lbl_visual = ft.Text("COMPÁS Y PRECISIÓN EN VIVO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)

        # Controles de parámetro rítmico (BPM y Compás)
        self.txt_bpm = ft.Text(f"Tempo: {self.bpm} BPM", size=13, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.slider_bpm = ft.Slider(
            min=40, max=160, divisions=120, value=self.bpm, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_bpm
        )
        self.dd_compas = ft.Dropdown(
            label="Compás", width=115, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value="4",
            options=[
                ft.dropdown.Option(key="2", text="2/4"),
                ft.dropdown.Option(key="3", text="3/4"),
                ft.dropdown.Option(key="4", text="4/4"),
            ],
            on_select=self._on_cambiar_compas
        )
        self.dd_eje = ft.Dropdown(
            label="Eje de movimiento", expand=True, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value=self.eje_control,
            options=[
                ft.dropdown.Option(key="VERTICAL", text="Vertical (Arriba / Abajo)"),
                ft.dropdown.Option(key="HORIZONTAL", text="Horizontal (Izq / Der)"),
            ],
            on_select=self._on_cambiar_eje
        )

        # Umbral de activación y margen de tolerancia
        self.txt_umbral = ft.Text(f"Umbral de golpe: {int(self.umbral_disparo * 100)}%", size=12, color=TEXT_MUTED)
        self.slider_umbral = ft.Slider(
            min=0.30, max=0.95, divisions=13, value=self.umbral_disparo, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_umbral
        )
        self.txt_tolerancia = ft.Text(f"Margen acierto: ±{self.tolerancia_ms} ms", size=12, color=TEXT_MUTED)
        self.slider_tolerancia = ft.Slider(
            min=60, max=300, divisions=24, value=self.tolerancia_ms, disabled=True,
            active_color=TEXT_MUTED, on_change=self._on_cambiar_tolerancia
        )

        # Estímulo háptico, LED y claqueta MIDI
        self.dd_efecto = ft.Dropdown(
            label="Vibración pulso", expand=True, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value="1",
            options=[ft.dropdown.Option(key=k, text=txt) for k, txt in EFECTOS_HAPTICOS]
        )
        self.dd_color = ft.Dropdown(
            label="Color LED", width=155, disabled=True, border_color=BORDER_SUBTLE, text_size=13,
            value="Cian Terapia",
            options=[ft.dropdown.Option(c) for c in COLORES_LED.keys()]
        )
        self.chk_midi = ft.Checkbox(label="Claqueta MIDI en DAW", value=True, disabled=True)

        # Botones de transporte (Iniciar / Detener y Reiniciar métricas)
        self.btn_iniciar = ft.FilledButton(
            "INICIAR METRÓNOMO", icon=ft.Icons.PLAY_ARROW, height=44, disabled=True,
            style=ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._on_toggle_marcha
        )
        self.btn_reiniciar_stats = ft.OutlinedButton(
            "Reiniciar métricas", icon=ft.Icons.REFRESH, height=44, disabled=True,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
            on_click=self._on_reiniciar_stats
        )
        # Indicadores visuales de los tiempos del compás (hasta 4 tiempos)
        self.circulos_compas = [
            ft.Container(
                width=46, height=46, border_radius=23,
                bgcolor=BG_SUBCARD, border=ft.Border.all(2, BORDER_SUBTLE),
                alignment=ft.Alignment.CENTER,
                content=ft.Text(str(i + 1), size=16, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
            )
            for i in range(4)
        ]

        # Barra de recorrido del paciente en tiempo real respecto al umbral
        self.barra_recorrido = ft.ProgressBar(value=0.0, height=12, color=TEXT_MUTED, bgcolor=BG_SUBCARD, border_radius=6)
        self.txt_recorrido = ft.Text("Recorrido: 0% (Meta: 65%)", size=12, color=TEXT_MUTED)

        # Tarjetas de feedback y métricas clínicas
        self.txt_feedback_golpe = ft.Text("Pulsa 'Iniciar Metrónomo' y mueve la muñeca al ritmo.", size=14, weight=ft.FontWeight.BOLD, color=TEXT_MUTED)
        self.txt_stat_acierto = ft.Text("-- %", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")
        self.txt_stat_desfase = ft.Text("-- ms", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")
        self.txt_stat_golpes = ft.Text("0 / 0", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas")

    def construir(self) -> ft.Row:
        """
        Ensambla y devuelve la vista de dos columnas del Metrónomo Háptico Interactivo.

        Returns:
            ft.Row: Fila principal con controles a la izquierda y visualizador/métricas a la derecha.
        """
        self._actualizar_visibilidad_compas()
        self.set_conectado(self.conectado)

        panel_izquierdo = ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=10,
                controls=[
                    self.lbl_config,
                    ft.Row(controls=[self.txt_bpm, self.dd_compas], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    self.slider_bpm,
                    self.dd_eje,
                    ft.Row(
                        spacing=12,
                        controls=[
                            ft.Column(controls=[self.txt_umbral, self.slider_umbral], expand=1, spacing=2),
                            ft.Column(controls=[self.txt_tolerancia, self.slider_tolerancia], expand=1, spacing=2),
                        ]
                    ),
                    ft.Divider(color=BORDER_SUBTLE, height=6),
                    ft.Row(controls=[self.dd_efecto, self.dd_color], spacing=8),
                    self.chk_midi,
                    ft.Row(controls=[self.btn_iniciar, self.btn_reiniciar_stats], spacing=10),
                ]
            )
        )

        def tarjeta_kpi(titulo: str, control_valor: ft.Text) -> ft.Container:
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
                    self.lbl_visual,
                    ft.Container(
                        padding=16, border_radius=12, bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE),
                        content=ft.Row(controls=self.circulos_compas, alignment=ft.MainAxisAlignment.CENTER, spacing=18)
                    ),
                    ft.Column(
                        spacing=4,
                        controls=[self.txt_recorrido, self.barra_recorrido]
                    ),
                    ft.Container(
                        padding=12, border_radius=10, bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE),
                        alignment=ft.Alignment.CENTER,
                        content=self.txt_feedback_golpe
                    ),
                    ft.Row(
                        spacing=10,
                        controls=[
                            tarjeta_kpi("PRECISIÓN RÍTMICA", self.txt_stat_acierto),
                            tarjeta_kpi("DESFASE MEDIO", self.txt_stat_desfase),
                            tarjeta_kpi("ACIERTOS / GOLPES", self.txt_stat_golpes),
                        ]
                    )
                ]
            )
        )

        return ft.Row(controls=[panel_izquierdo, panel_derecho], spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)
    def set_conectado(self, estado: bool):
        """
        Activa a todo color o atenúa en escala de grises los controles del metrónomo.

        Args:
            estado (bool): True si existe conexión BLE activa; False en caso contrario.
        """
        super().set_conectado(estado)
        deshabilitado = not estado

        for ctrl in (
            self.slider_bpm, self.dd_compas, self.dd_eje,
            self.slider_umbral, self.slider_tolerancia,
            self.dd_efecto, self.dd_color, self.chk_midi,
            self.btn_iniciar, self.btn_reiniciar_stats
        ):
            ctrl.disabled = deshabilitado

        if estado:
            self.lbl_config.color = ACCENT_CYAN
            self.lbl_visual.color = ACCENT_CYAN
            self.txt_bpm.color = ACCENT_CYAN
            self.slider_bpm.active_color = ACCENT_CYAN
            self.slider_umbral.active_color = ACCENT_AMBER
            self.slider_tolerancia.active_color = ACCENT_CYAN
            self.barra_recorrido.color = ACCENT_CYAN
            self.txt_stat_acierto.color = ACCENT_GREEN
            self.txt_stat_desfase.color = ACCENT_CYAN
            self.txt_stat_golpes.color = ACCENT_AMBER
            self._actualizar_boton_marcha()
        else:
            if self.en_marcha:
                self.page.run_task(self.detener)
            self.lbl_config.color = TEXT_MUTED
            self.lbl_visual.color = TEXT_MUTED
            self.txt_bpm.color = TEXT_MUTED
            self.slider_bpm.active_color = TEXT_MUTED
            self.slider_umbral.active_color = TEXT_MUTED
            self.slider_tolerancia.active_color = TEXT_MUTED
            self.barra_recorrido.color = TEXT_MUTED
            self.txt_stat_acierto.color = TEXT_MUTED
            self.txt_stat_desfase.color = TEXT_MUTED
            self.txt_stat_golpes.color = TEXT_MUTED
            self.btn_iniciar.style = ft.ButtonStyle(bgcolor=BG_SUBCARD, color=TEXT_MUTED, shape=ft.RoundedRectangleBorder(radius=8))

    async def detener(self):
        """Detiene el bucle del reloj rítmico y apaga el LED de la pulsera al salir."""
        self.en_marcha = False
        if self.tarea_reloj and not self.tarea_reloj.done():
            self.tarea_reloj.cancel()
        self.tarea_reloj = None
        self.tiempo_actual = 0
        self._pintar_pulso_compas(0)
        self._actualizar_boton_marcha()
        if self.conectado and self.ble:
            await self.ble.enviar_comando_control(cmd=0x03, efecto=0, bpm=0, r=52, g=211, b=153)
        await super().detener()

    def _on_toggle_marcha(self, e):
        """Arranca o detiene el reloj del metrónomo háptico y gestiona su registro clínico."""
        if not self.conectado:
            return
        if not self.en_marcha:
            self.en_marcha = True
            self.tiempo_actual = 0
            self.gesto_armado = True
            self.txt_feedback_golpe.value = "● Escuchando ritmo: mueve la muñeca en cada pulso..."
            self.txt_feedback_golpe.color = ACCENT_CYAN
            self.notificar_inicio_actividad()
            self.tarea_reloj = self.page.run_task(self._bucle_reloj)
        else:
            self.page.run_task(self.detener)
        self._actualizar_boton_marcha()
        self.page.update()
    

    async def _bucle_reloj(self):
        """Tarea asíncrona de alta precisión que dispara los pulsos hápticos, LED y MIDI."""
        try:
            while self.en_marcha and self.conectado:
                self.intervalo_pulso = 60.0 / self.bpm
                self.t_ultimo_pulso = time.monotonic()
                self.tiempo_actual = (self.tiempo_actual % self.compas) + 1
                es_acento = (self.tiempo_actual == 1)

                # Envío de pulso háptico + destello RGB a la pulsera
                efecto_base = int(self.dd_efecto.value or 1)
                r, g, b = (245, 158, 11) if es_acento else COLORES_LED.get(self.dd_color.value, (56, 189, 248))
                if self.ble:
                    await self.ble.enviar_comando_control(cmd=0x01, efecto=efecto_base, bpm=self.bpm, r=r, g=g, b=b)

                # Claqueta sonora opcional hacia el DAW (nota aguda en tiempo 1, grave en resto)
                if self.chk_midi.value and self.midi and self.midi.conectado:
                    nota = 76 if es_acento else 69
                    self.midi.tocar_notas((nota,), velocidad=110 if es_acento else 80, duracion=0.08)

                self._pintar_pulso_compas(self.tiempo_actual)
                self.page.update()

                await asyncio.sleep(self.intervalo_pulso)
        except asyncio.CancelledError:
            pass

    def actualizar_cursor(self):
        """Evalúa en tiempo real el recorrido de la muñeca y detecta golpes rítmicos."""
        valor = abs(self.cinematica.vertical_norm if self.eje_control == "VERTICAL" else self.cinematica.horizontal_norm)
        self.barra_recorrido.value = min(1.0, valor)
        self.txt_recorrido.value = f"Recorrido: {int(valor * 100)}% (Meta: {int(self.umbral_disparo * 100)}%)"

        if not self.en_marcha or self.t_ultimo_pulso <= 0:
            return

        # Disparo por cruce de umbral con histéresis de retorno al 50% del umbral
        if self.gesto_armado and valor >= self.umbral_disparo:
            self.gesto_armado = False
            self._evaluar_golpe()
        elif not self.gesto_armado and valor < (self.umbral_disparo * 0.5):
            self.gesto_armado = True

    def _evaluar_golpe(self):
        """Calcula el desfase en ms respecto al pulso más cercano y actualiza los KPIs."""
        ahora = time.monotonic()
        transcurrido = ahora - self.t_ultimo_pulso
        restante = self.intervalo_pulso - transcurrido

        # El error con signo indica si el paciente se adelantó (<0) o se atrasó (>0)
        desfase_s = transcurrido if transcurrido <= restante else -restante
        desfase_ms = desfase_s * 1000.0
        acierto = abs(desfase_ms) <= self.tolerancia_ms

        self.golpes_totales += 1
        if acierto:
            self.golpes_acertados += 1
        self.desviaciones_ms.append(abs(desfase_ms))

        pct = int((self.golpes_acertados / self.golpes_totales) * 100)
        media_ms = int(sum(self.desviaciones_ms) / len(self.desviaciones_ms))

        self.txt_stat_acierto.value = f"{pct} %"
        self.txt_stat_desfase.value = f"{media_ms} ms"
        self.txt_stat_golpes.value = f"{self.golpes_acertados} / {self.golpes_totales}"

        if acierto:
            self.txt_feedback_golpe.value = f"✔ ¡En ritmo! ({desfase_ms:+.0f} ms)"
            self.txt_feedback_golpe.color = ACCENT_GREEN
        else:
            etiqueta = "Adelantado" if desfase_ms < 0 else "Atrasado"
            self.txt_feedback_golpe.value = f"✖ {etiqueta} ({desfase_ms:+.0f} ms)"
            self.txt_feedback_golpe.color = ACCENT_RED

    def _pintar_pulso_compas(self, pulso_activo: int):
        """Ilumina el círculo correspondiente al tiempo actual del compás."""
        for idx, circulo in enumerate(self.circulos_compas):
            num = idx + 1
            if num == pulso_activo:
                color = ACCENT_AMBER if num == 1 else ACCENT_CYAN
                circulo.bgcolor = color
                circulo.border = ft.Border.all(2, "#FFFFFF")
                circulo.content.color = "#0D1117"
            else:
                circulo.bgcolor = BG_SUBCARD
                circulo.border = ft.Border.all(2, BORDER_SUBTLE)
                circulo.content.color = TEXT_MUTED

    def _actualizar_visibilidad_compas(self):
        """Muestra 2, 3 o 4 indicadores de tiempo según el compás elegido."""
        for idx, circulo in enumerate(self.circulos_compas):
            circulo.visible = (idx < self.compas)

    def _actualizar_boton_marcha(self):
        """Actualiza etiqueta, icono y color del botón principal Iniciar / Detener."""
        if not self.conectado:
            self.btn_iniciar.content = "INICIAR METRÓNOMO"
            self.btn_iniciar.icon = ft.Icons.PLAY_ARROW
            return
        if self.en_marcha:
            self.btn_iniciar.content = "DETENER METRÓNOMO"
            self.btn_iniciar.icon = ft.Icons.STOP
            self.btn_iniciar.style = ft.ButtonStyle(bgcolor=ACCENT_RED, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8))
        else:
            self.btn_iniciar.content = "INICIAR METRÓNOMO"
            self.btn_iniciar.icon = ft.Icons.PLAY_ARROW
            self.btn_iniciar.style = ft.ButtonStyle(bgcolor=ACCENT_GREEN, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=8))

    def _on_cambiar_bpm(self, e):
        self.bpm = int(self.slider_bpm.value)
        self.txt_bpm.value = f"Tempo: {self.bpm} BPM"
        self.page.update()

    def _on_cambiar_compas(self, e):
        if self.dd_compas.value:
            self.compas = int(self.dd_compas.value)
            self._actualizar_visibilidad_compas()
            self.page.update()

    def _on_cambiar_eje(self, e):
        if self.dd_eje.value:
            self.eje_control = self.dd_eje.value
            self.gesto_armado = True
            self.page.update()

    def _on_cambiar_umbral(self, e):
        self.umbral_disparo = round(self.slider_umbral.value, 2)
        self.txt_umbral.value = f"Umbral de golpe: {int(self.umbral_disparo * 100)}%"
        self.page.update()

    def _on_cambiar_tolerancia(self, e):
        self.tolerancia_ms = int(self.slider_tolerancia.value)
        self.txt_tolerancia.value = f"Margen acierto: ±{self.tolerancia_ms} ms"
        self.page.update()

    def _on_reiniciar_stats(self, e):
        self.golpes_totales = 0
        self.golpes_acertados = 0
        self.desviaciones_ms.clear()
        self.txt_stat_acierto.value = "-- %"
        self.txt_stat_desfase.value = "-- ms"
        self.txt_stat_golpes.value = "0 / 0"
        self.txt_feedback_golpe.value = "Métricas reiniciadas."
        self.txt_feedback_golpe.color = TEXT_MUTED
        self.page.update()
