"""
Clase base abstracta para ejercicios terapéuticos (ui/actividades/base.py).

Establece la interfaz estándar que todo ejercicio debe implementar para integrarse
en el contenedor `VistaActividades`, garantizando limpieza de recursos (tareas en
segundo plano, notas MIDI y LEDs) y cierre de sesiones clínicas al detener el
ejercicio, cambiar de actividad o desconectar la pulsera.
"""

import flet as ft


class ActividadBase:
    """
    Contrato base para cualquier módulo de actividad musical terapéutica.

    Attributes:
        id_actividad (str): Identificador único interno (ej. 'metronomo').
        titulo (str): Etiqueta visible en el botón selector superior.
        icono (str): Icono de Flet asociado al botón de la actividad.
        page (ft.Page): Página principal de Flet.
        cinematica (ProcesadorCinematico): Motor cinemático con ángulos y topes calibrados.
        ble (GestorBLE): Cliente Bluetooth Low Energy de la pulsera.
        midi (GestorMIDI | None): Controlador de salida MIDI hacia el DAW.
        conectado (bool): Estado actual de enlace BLE con la pulsera.
        activa (bool): Indica si esta actividad es la que está visible en pantalla.
        on_iniciar_registro (Callable | None): Callback invocado al pulsar Iniciar en el ejercicio.
        on_detener_registro (Callable | None): Callback invocado al detener o finalizar el ejercicio.
    """

    id_actividad: str = "base"
    titulo: str = "Actividad"
    icono: str = ft.Icons.MUSIC_NOTE

    def __init__(self, page: ft.Page, cinematica, ble, midi=None):
        """
        Inicializa las referencias compartidas del sistema para el ejercicio.

        Args:
            page (ft.Page): Página principal de Flet.
            cinematica (ProcesadorCinematico): Instancia compartida del motor cinemático.
            ble (GestorBLE): Instancia compartida del gestor Bluetooth.
            midi (GestorMIDI, opcional): Instancia compartida del gestor MIDI.
        """
        self.page = page
        self.cinematica = cinematica
        self.ble = ble
        self.midi = midi
        self.conectado = False
        self.activa = False
        self.on_iniciar_registro = None
        self.on_detener_registro = None

    def notificar_inicio_actividad(self):
        """Notifica al contenedor que el usuario ha pulsado el botón de inicio del ejercicio."""
        if callable(self.on_iniciar_registro):
            self.on_iniciar_registro(self)

    def notificar_fin_actividad(self):
        """Notifica al contenedor que el ejercicio se ha detenido y debe guardarse su sesión."""
        if callable(self.on_detener_registro):
            self.on_detener_registro(self)

    def construir(self) -> ft.Control:
        """
        Construye y devuelve el árbol de controles Flet propio de la actividad.

        Returns:
            ft.Control: Contenedor principal del ejercicio.
        """
        raise NotImplementedError("Cada actividad debe implementar construir().")

    def activar(self):
        """Se invoca cuando el terapeuta selecciona esta actividad en la interfaz."""
        self.activa = True

    async def detener(self):
        """
        Se invoca al cambiar a otra actividad, cambiar a la pestaña de Calibración
        o desconectar la pulsera, cerrando el registro clínico y silenciando estímulos.
        """
        self.notificar_fin_actividad()
        self.activa = False

    def set_conectado(self, estado: bool):
        """
        Habilita a todo color o atenúa en escala de grises los controles de la actividad.

        Args:
            estado (bool): True si existe conexión BLE activa; False en caso contrario.
        """
        self.conectado = estado

    def actualizar_cursor(self):
        """
        Recibe el flujo continuo de cinemática (~50 Hz) mientras la actividad está visible.
        """
        pass

    def on_tecla(self, tecla: str) -> bool:
        """
        Gestiona pulsaciones de teclado cuando esta actividad está visible.

        Args:
            tecla (str): Nombre de la tecla pulsada (ej. " " para barra espaciadora).

        Returns:
            bool: True si la actividad consumió la tecla (evitando la acción global de tarar);
                  False en caso contrario.
        """
        return False
