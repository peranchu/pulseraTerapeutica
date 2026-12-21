"""
Vista contenedor de Actividades Musicales Terapéuticas (ui/actividades_view.py).

Orquesta la pestaña 'Actividades Musicales' mediante una barra superior de botones
píldora que permite alternar entre los distintos ejercicios terapéuticos registrados
en el paquete `ui/actividades/`. Gestiona de forma centralizada el ciclo de vida de
cada ejercicio (`activar`, `detener`, `set_conectado` y `actualizar_cursor`) para
garantizar que nunca queden tareas en segundo plano, notas MIDI ni estímulos LED/hápticos
activos al cambiar de actividad o regresar a la pestaña de Calibración.
"""

import flet as ft
from ui.theme import BG_CARD, BG_SUBCARD, BORDER_SUBTLE, ACCENT_CYAN, TEXT_MUTED
from ui.actividades.metronomo_haptico import MetronomoHaptico
from ui.actividades.eco_ritmico import EcoRitmico
from ui.actividades.escala_espacial.escala_espacial import EscalaEspacial
from ui.actividades.radar_sonoro import RadarSonoro

class VistaActividades:
    """
    Orquestador principal de la pestaña 'Actividades Musicales'.

    Mantiene el registro de ejercicios disponibles, sincroniza el estado de enlace
    Bluetooth con todos ellos y redirige la telemetría cinemática a ~50 Hz únicamente
    hacia la actividad que se encuentra visible en pantalla.

    Attributes:
        page (ft.Page): Página principal de Flet para refrescos de interfaz y tareas asíncronas.
        cinematica (ProcesadorCinematico): Instancia compartida del motor cinemático.
        ble (GestorBLE): Cliente Bluetooth Low Energy de la pulsera.
        midi (GestorMIDI | None): Controlador de salida MIDI hacia el DAW.
        conectado (bool): Estado actual de conexión BLE con la pulsera.
        actividades (list[ActividadBase]): Lista ordenada de ejercicios terapéuticos instanciados.
        actividad_actual (ActividadBase): Ejercicio seleccionado y visible actualmente.
        botones_selector (dict[str, ft.FilledButton]): Mapa de botones píldora indexados por `id_actividad`.
        contenedor_ejercicio (ft.Container): Área dinámica donde se monta la UI de `actividad_actual`.
    """

    def __init__(self, page: ft.Page, cinematica, ble, midi=None):
        """
        Inicializa el catálogo de ejercicios terapéuticos y genera los botones de selección.

        Args:
            page (ft.Page): Página principal de Flet.
            cinematica (ProcesadorCinematico): Motor cinemático con ángulos y topes calibrados.
            ble (GestorBLE): Gestor de comunicación Bluetooth con la pulsera.
            midi (GestorMIDI, opcional): Gestor de salida MIDI hacia el DAW.
        """
        self.page = page
        self.cinematica = cinematica
        self.ble = ble
        self.midi = midi
        self.conectado = False

        # Registro modular de actividades terapéuticas (añadir aquí nuevos ejercicios)
        self.actividades = [
            MetronomoHaptico(page, cinematica, ble, midi),
            EcoRitmico(page, cinematica, ble, midi),
            EscalaEspacial(page, cinematica, ble, midi),
            RadarSonoro(page, cinematica, ble, midi),
        ]
        self.actividad_actual = self.actividades[0]

        # Generación dinámica de los botones píldora superiores según las actividades registradas
        self.botones_selector: dict[str, ft.FilledButton] = {}
        for act in self.actividades:
            btn = ft.FilledButton(
                act.titulo,
                icon=act.icono,
                height=38,
                on_click=lambda e, target=act: self.page.run_task(self._seleccionar_actividad, target)
            )
            self.botones_selector[act.id_actividad] = btn

        self.contenedor_ejercicio = ft.Container(expand=True)
        self._actualizar_estilos_selector()

    def construir(self) -> ft.Column:
        """
        Ensambla la barra superior de selección de ejercicios y el área central dinámica.

        Sincroniza el estado de conexión BLE, marca como activa la actividad actual
        y construye su árbol de controles Flet.

        Returns:
            ft.Column: Contenedor vertical completo de la pestaña 'Actividades Musicales'.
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
                wrap=True
            )
        )

        return ft.Column(
            spacing=12,
            expand=True,
            controls=[barra_selector, self.contenedor_ejercicio]
        )

    def _actualizar_estilos_selector(self):
        """
        Actualiza el estilo visual de los botones píldora superiores, resaltando en
        cian la actividad activa y atenuando el resto.
        """
        for act in self.actividades:
            btn = self.botones_selector[act.id_actividad]
            es_activa = (act.id_actividad == self.actividad_actual.id_actividad)
            if es_activa:
                btn.style = ft.ButtonStyle(
                    bgcolor=ACCENT_CYAN,
                    color="#0D1117",
                    shape=ft.RoundedRectangleBorder(radius=20)
                )
            else:
                btn.style = ft.ButtonStyle(
                    bgcolor=BG_SUBCARD,
                    color=TEXT_MUTED,
                    shape=ft.RoundedRectangleBorder(radius=20)
                )

    async def _seleccionar_actividad(self, nueva_actividad):
        """
        Realiza una transición segura hacia otro ejercicio terapéutico.

        Detiene el ejercicio anterior (cancelando bucles y apagando estímulos BLE/MIDI),
        sincroniza el estado de conexión con el nuevo ejercicio y reemplaza el contenido
        del área central.

        Args:
            nueva_actividad (ActividadBase): Instancia del ejercicio seleccionado por el usuario.
        """
        if nueva_actividad.id_actividad == self.actividad_actual.id_actividad:
            return

        await self.actividad_actual.detener()
        self.actividad_actual = nueva_actividad
        self.actividad_actual.set_conectado(self.conectado)
        self.actividad_actual.activar()

        self._actualizar_estilos_selector()
        self.contenedor_ejercicio.content = self.actividad_actual.construir()
        self.page.update()

    async def detener_todo(self):
        """
        Detiene de forma segura el ejercicio activo. Se invoca al abandonar la pestaña
        de Actividades Musicales o al desconectar la pulsera.
        """
        await self.actividad_actual.detener()

    def set_conectado(self, estado: bool):
        """
        Propaga el estado de enlace Bluetooth a todas las actividades registradas.

        Args:
            estado (bool): True si existe conexión BLE activa; False en caso contrario.
        """
        self.conectado = estado
        for act in self.actividades:
            act.set_conectado(estado)

    def actualizar_cursor(self):
        """
        Reenvía el flujo de telemetría cinemática a ~50 Hz exclusivamente hacia el
        ejercicio que se encuentra visible y conectado.
        """
        if self.conectado and self.actividad_actual:
            self.actividad_actual.actualizar_cursor()

    def on_tecla(self, tecla: str) -> bool:
        """
        Reenvía el evento de teclado a la actividad visible en pantalla.

        Args:
            tecla (str): Nombre de la tecla pulsada.

        Returns:
            bool: True si la actividad consumió el evento; False en caso contrario.
        """
        if self.conectado and self.actividad_actual:
            return self.actividad_actual.on_tecla(tecla)
        return False
