"""
Vista contenedor de Actividades Musicales Terapéuticas (ui/actividades_view.py).

Orquesta la pestaña 'Actividades' mediante una barra superior de botones píldora
que permite alternar entre los distintos ejercicios terapéuticos registrados en el
paquete `ui/actividades/`. Integra además el `RegistradorClinico` para grabar
métricas objetivas (rango articular, fluidez motora y tiempo activo) únicamente
mientras el ejercicio está en marcha (desde que se pulsa su botón Iniciar hasta
que se pulsa Detener o se cambia de actividad/vista).
"""

import flet as ft
from ui.theme import BG_CARD, BG_SUBCARD, BORDER_SUBTLE, ACCENT_CYAN, TEXT_MUTED
from ui.actividades.metronomo_haptico import MetronomoHaptico
from ui.actividades.eco_ritmico import EcoRitmico
from ui.actividades.escala_espacial.escala_espacial import EscalaEspacial
from ui.actividades.radar_sonoro import RadarSonoro


class VistaActividades:
    """
    Orquestador principal de la pestaña 'Actividades' con registro clínico controlado
    por el inicio y detención real de cada ejercicio.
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
        Inicializa el catálogo de ejercicios terapéuticos y conecta sus hooks de registro.

        Args:
            page (ft.Page): Página principal de Flet para refrescos de interfaz.
            cinematica (ProcesadorCinematico): Motor cinemático con ángulos y topes calibrados.
            ble (GestorBLE): Gestor de comunicación Bluetooth Low Energy con la pulsera.
            midi (GestorMIDI, opcional): Gestor de salida MIDI hacia el DAW o sintetizador.
            registrador (RegistradorClinico, opcional): Acumulador de métricas clínicas por sesión.
            obtener_paciente (Callable[[], str], opcional): Callback que devuelve el paciente activo.
        """
        self.page = page
        self.cinematica = cinematica
        self.ble = ble
        self.midi = midi
        self.registrador = registrador
        self.obtener_paciente = obtener_paciente
        self.conectado = False

        # Registro ordenado de las actividades terapéuticas disponibles
        self.actividades = [
            MetronomoHaptico(page, cinematica, ble, midi),
            EcoRitmico(page, cinematica, ble, midi),
            EscalaEspacial(page, cinematica, ble, midi),
            RadarSonoro(page, cinematica, ble, midi),
        ]
        for act in self.actividades:
            act.on_iniciar_registro = self._on_actividad_iniciada
            act.on_detener_registro = self._on_actividad_detenida

        self.actividad_actual = self.actividades[0]

        # Botones píldora superiores para conmutar de ejercicio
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

    def _on_actividad_iniciada(self, actividad):
        """
        Inicia el registro clínico cuando el usuario pulsa el botón Iniciar del ejercicio.

        Args:
            actividad (ActividadBase): Ejercicio que acaba de ponerse en marcha.
        """
        if self.registrador and self.conectado:
            paciente = self.obtener_paciente() if self.obtener_paciente else "Sin perfil"
            self.registrador.iniciar_sesion(
                paciente=paciente,
                id_actividad=actividad.id_actividad,
                titulo_actividad=actividad.titulo,
                cinematica=self.cinematica,
            )

    def _on_actividad_detenida(self, actividad=None):
        """
        Finaliza y guarda en disco la sesión clínica en curso cuando el usuario pulsa
        Detener en el ejercicio o abandona la vista con el ejercicio activo.
        """
        if self.registrador and self.registrador.sesion_activa:
            self.registrador.finalizar_y_guardar()

    def cerrar_registro_actual(self):
        """
        Método público invocado por `main.py` antes de cambiar de pestaña para garantizar
        que los datos de la sesión queden escritos en disco antes de leer el historial.
        """
        self._on_actividad_detenida()

    def construir(self) -> ft.Column:
        """
        Ensambla la barra superior de selección de ejercicios y el área central dinámica.
        No inicia grabación pasiva al entrar; espera a que se pulse Iniciar en el ejercicio.

        Returns:
            ft.Column: Estructura principal de la pestaña 'Actividades'.
        """
        self.set_conectado(self.conectado)
        self.actividad_actual.activar()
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
        """Resalta en azul cian la píldora de la actividad activa y atenúa el resto."""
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
        """
        Detiene el ejercicio actual (cerrando su registro clínico si estaba activo)
        y muestra la nueva actividad seleccionada en espera de ser iniciada.

        Args:
            nueva_actividad (ActividadBase): Instancia del ejercicio elegido por el usuario.
        """
        if nueva_actividad.id_actividad == self.actividad_actual.id_actividad:
            return

        self._on_actividad_detenida()
        await self.actividad_actual.detener()

        self.actividad_actual = nueva_actividad
        self.actividad_actual.set_conectado(self.conectado)
        self.actividad_actual.activar()

        self._actualizar_estilos_selector()
        self.contenedor_ejercicio.content = self.actividad_actual.construir()
        self.page.update()

    async def detener_todo(self):
        """
        Guarda cualquier registro clínico pendiente y detiene de forma segura el ejercicio
        activo (usado al salir de la pestaña 'Actividades' o desconectar la pulsera BLE).
        """
        self._on_actividad_detenida()
        await self.actividad_actual.detener()

    def set_conectado(self, estado: bool):
        """
        Propaga el estado de conexión BLE a todos los ejercicios y cierra el registro
        clínico si se pierde la conexión Bluetooth.

        Args:
            estado (bool): `True` si la pulsera está conectada; `False` si se desconectó.
        """
        self.conectado = estado
        for act in self.actividades:
            act.set_conectado(estado)
        if not estado:
            self._on_actividad_detenida()

    def actualizar_cursor(self):
        """
        Alimenta el registrador clínico con la muestra inercial (~50 Hz) si hay un
        ejercicio en marcha y reenvía la telemetría a la actividad visible en pantalla.
        """
        if self.conectado and self.actividad_actual:
            if self.registrador and self.registrador.sesion_activa:
                self.registrador.registrar_muestra(self.cinematica)
            self.actividad_actual.actualizar_cursor()

    def on_tecla(self, tecla: str) -> bool:
        """
        Reenvía el evento de teclado a la actividad visible en pantalla.

        Args:
            tecla (str): Nombre de la tecla pulsada.

        Returns:
            bool: `True` si la actividad consumió la tecla; `False` si debe propagarse.
        """
        if self.conectado and self.actividad_actual:
            return self.actividad_actual.on_tecla(tecla)
        return False
