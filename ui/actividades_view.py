"""
Vista contenedor de Actividades Musicales Terapéuticas (ui/actividades_view.py).

Orquesta la pestaña 'Actividades' mediante una barra superior de botones píldora
que permite alternar entre los distintos ejercicios terapéuticos registrados en el
paquete `ui/actividades/`. Integra además el `RegistradorClinico` para grabar
automáticamente métricas objetivas (rango articular, fluidez motora y tiempo activo)
durante cada ejercicio y guardarlas en el historial del paciente al detener o cambiar.
"""

import flet as ft
from ui.theme import BG_CARD, BG_SUBCARD, BORDER_SUBTLE, ACCENT_CYAN, TEXT_MUTED
from ui.actividades.metronomo_haptico import MetronomoHaptico
from ui.actividades.eco_ritmico import EcoRitmico
from ui.actividades.escala_espacial.escala_espacial import EscalaEspacial
from ui.actividades.radar_sonoro import RadarSonoro


class VistaActividades:
    """
    Orquestador principal de la pestaña 'Actividades' con registro clínico automático.
    """

    def __init__(
        self,
        page: ft.Page,
        cinematica,
        ble,
        midi=None,
        registrador=None,
        obtener_paciente=None,
    ):
        """
        Inicializa el catálogo de ejercicios terapéuticos y el enlace con el registrador clínico.

        Args:
            page (ft.Page): Página principal de Flet.
            cinematica (ProcesadorCinematico): Motor cinemático con ángulos y topes calibrados.
            ble (GestorBLE): Gestor de comunicación Bluetooth con la pulsera.
            midi (GestorMIDI, opcional): Gestor de salida MIDI hacia el DAW.
            registrador (RegistradorClinico, opcional): Acumulador de métricas clínicas.
            obtener_paciente (Callable[[], str], opcional): Función que devuelve el paciente activo.
        """
        self.page = page
        self.cinematica = cinematica
        self.ble = ble
        self.midi = midi
        self.registrador = registrador
        self.obtener_paciente = obtener_paciente
        self.conectado = False

        self.actividades = [
            MetronomoHaptico(page, cinematica, ble, midi),
            EcoRitmico(page, cinematica, ble, midi),
            EscalaEspacial(page, cinematica, ble, midi),
            RadarSonoro(page, cinematica, ble, midi),
        ]
        self.actividad_actual = self.actividades[0]

        self.botones_selector: dict[str, ft.FilledButton] = {}
        for act in self.actividades:
            btn = ft.FilledButton(
                act.titulo,
                icon=act.icono,
                height=38,
                on_click=lambda e, target=act: self.page.run_task(self._seleccionar_actividad, target),
            )
            self.botones_selector[act.id_actividad] = btn

        self.contenedor_ejercicio = ft.Container(expand=True)
        self._actualizar_estilos_selector()

    def _iniciar_registro_si_procede(self):
        """Abre una sesión de registro clínico si hay pulsera conectada y actividad visible."""
        if self.registrador and self.conectado and self.actividad_actual and self.actividad_actual.activa:
            paciente = self.obtener_paciente() if self.obtener_paciente else "Sin perfil"
            self.registrador.iniciar_sesion(
                paciente=paciente,
                id_actividad=self.actividad_actual.id_actividad,
                titulo_actividad=self.actividad_actual.titulo,
                cinematica=self.cinematica,
            )

    def _cerrar_registro_si_procede(self):
        """Guarda en disco la sesión clínica acumulada si había una sesión en curso."""
        if self.registrador and self.registrador.sesion_activa:
            self.registrador.finalizar_y_guardar()

    def construir(self) -> ft.Column:
        """Ensambla la barra superior de selección de ejercicios y el área central dinámica."""
        self.set_conectado(self.conectado)
        self.actividad_actual.activar()
        self._iniciar_registro_si_procede()
        self.contenedor_ejercicio.content = self.actividad_actual.construir()

        barra_selector = ft.Container(
            padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            border_radius=14,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Row(
                controls=list(self.botones_selector.values()),
                spacing=10,
                wrap=True,
            ),
        )

        return ft.Column(
            spacing=12,
            expand=True,
            controls=[barra_selector, self.contenedor_ejercicio],
        )

    def _actualizar_estilos_selector(self):
        """Resalta en cian la actividad activa y atenúa el resto."""
        for act in self.actividades:
            btn = self.botones_selector[act.id_actividad]
            es_activa = (act.id_actividad == self.actividad_actual.id_actividad)
            if es_activa:
                btn.style = ft.ButtonStyle(
                    bgcolor=ACCENT_CYAN,
                    color="#0D1117",
                    shape=ft.RoundedRectangleBorder(radius=20),
                )
            else:
                btn.style = ft.ButtonStyle(
                    bgcolor=BG_SUBCARD,
                    color=TEXT_MUTED,
                    shape=ft.RoundedRectangleBorder(radius=20),
                )

    async def _seleccionar_actividad(self, nueva_actividad):
        """Cierra el registro de la actividad saliente y abre el de la nueva actividad."""
        if nueva_actividad.id_actividad == self.actividad_actual.id_actividad:
            return

        self._cerrar_registro_si_procede()
        await self.actividad_actual.detener()

        self.actividad_actual = nueva_actividad
        self.actividad_actual.set_conectado(self.conectado)
        self.actividad_actual.activar()
        self._iniciar_registro_si_procede()

        self._actualizar_estilos_selector()
        self.contenedor_ejercicio.content = self.actividad_actual.construir()
        self.page.update()

    async def detener_todo(self):
        """Guarda el registro clínico pendiente y detiene de forma segura el ejercicio activo."""
        self._cerrar_registro_si_procede()
        await self.actividad_actual.detener()

    def set_conectado(self, estado: bool):
        """Propaga el estado BLE y gestiona la apertura/cierre del registro clínico."""
        self.conectado = estado
        for act in self.actividades:
            act.set_conectado(estado)
        if estado:
            self._iniciar_registro_si_procede()
        else:
            self._cerrar_registro_si_procede()

    def actualizar_cursor(self):
        """Alimenta el registrador clínico y reenvía la telemetría a la actividad visible."""
        if self.conectado and self.actividad_actual:
            if self.registrador and self.registrador.sesion_activa:
                self.registrador.registrar_muestra(self.cinematica)
            self.actividad_actual.actualizar_cursor()

    def on_tecla(self, tecla: str) -> bool:
        """Reenvía el evento de teclado a la actividad visible en pantalla."""
        if self.conectado and self.actividad_actual:
            return self.actividad_actual.on_tecla(tecla)
        return False

