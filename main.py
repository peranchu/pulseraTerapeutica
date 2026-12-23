"""
main.py
-------
Punto de entrada principal de la aplicación de escritorio 'Pulsera Musicoterapia'.

Inicializa la interfaz gráfica en Flet, los gestores de comunicación Bluetooth Low Energy
(BLE) y salida MIDI, el procesador cinemático de 6 grados de libertad, el registrador
clínico automático de sesiones y coordina la navegación entre las vistas principales
('Calibración', 'Actividades' e 'Historial').

Incluye resolución de recursos empaquetados (`sys._MEIPASS`) e identificador de proceso
de Windows (`AppUserModelID`) para mostrar el icono corporativo en la ventana y barra
de tareas tanto en desarrollo como en el ejecutable `.exe`.
"""

import asyncio
import atexit
import ctypes
import os
import sys
import flet as ft

from core.ble_manager import GestorBLE
from core.cinematica import ProcesadorCinematico
from core.motor_midi import GestorMIDI
from core.registro_clinico import RegistradorClinico
from models.telemetria import DatosPulsera
from config import ESCALA_ACCEL_DEFECTO, ESCALA_GYRO_DEFECTO, NOMBRE_DISPOSITIVO
from ui.theme import BG_APP, BG_CARD, BORDER_SUBTLE
from ui.cabecera_global import CabeceraGlobal
from ui.monitor_view import VistaCalibracion
from ui.actividades_view import VistaActividades
from ui.historial_view import VistaHistorial


def resolver_ruta_recurso(ruta_relativa: str) -> str:
    """
    Resuelve la ruta absoluta de un recurso adjunto (como `icon.ico`), siendo
    compatible tanto con la ejecución normal en Python como dentro del directorio
    temporal `sys._MEIPASS` creado por PyInstaller / `flet pack`.

    Args:
        ruta_relativa (str): Ruta relativa desde la raíz del proyecto.

    Returns:
        str: Ruta absoluta lista para ser consumida por Flet o el sistema operativo.
    """
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, ruta_relativa)


def main(page: ft.Page):
    """
    Inicializa la ventana principal, los gestores de hardware, el registro clínico
    automático y el enrutamiento entre vistas de la aplicación.

    Args:
        page (ft.Page): Instancia de ventana principal proporcionada por Flet.
    """
    page.title = "Pulsera Musicoterapia"
    page.window.icon = resolver_ruta_recurso("icon.ico")
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG_APP
    page.padding = 12
    page.scroll = ft.ScrollMode.ADAPTIVE

    page.window.width = 1320
    page.window.height = 950
    page.window.min_width = 1220
    page.window.min_height = 820

    # Instanciación de motores centrales de procesamiento y persistencia
    cinematica = ProcesadorCinematico()
    midi = GestorMIDI()
    registrador = RegistradorClinico()

    vista_actual = "calibracion"
    contenedor_cuerpo = ft.Container(expand=True)

    # Controles de la barra de conexión Bluetooth Low Energy (BLE)
    dd_ble = ft.Dropdown(
        label="Pulsera BLE",
        expand=True,
        border_color=BORDER_SUBTLE,
        text_size=13,
        options=[],
    )
    btn_scan = ft.OutlinedButton("Buscar Pulsera", icon=ft.Icons.BLUETOOTH_SEARCHING)
    btn_conn = ft.FilledButton("Conectar", icon=ft.Icons.LINK, disabled=True)

    def on_estado_ble(conectado: bool, msg: str):
        """Propaga los cambios de conexión BLE a la cabecera, vistas y botón de enlace."""
        cabecera.actualizar_estado_ble(conectado)
        vista_calibracion.set_conectado(conectado)
        vista_actividades.set_conectado(conectado)
        btn_conn.content = "Desconectar" if conectado else "Conectar"
        page.update()

    def on_datos_ble(d: DatosPulsera):
        """Procesa cada paquete de telemetría (~50 Hz) y actualiza batería y vista activa."""
        try:
            cinematica.actualizar(d, ESCALA_ACCEL_DEFECTO, ESCALA_GYRO_DEFECTO)
            cabecera.actualizar_bateria(d.porcentaje_bateria(), d.cargando)
            if vista_actual == "calibracion":
                vista_calibracion.actualizar_cursor()
            elif vista_actual == "juegos":
                vista_actividades.actualizar_cursor()
            page.update()
        except Exception as err:
            print(f"[ERROR TELEMETRÍA]: {err}")

    ble = GestorBLE(on_datos_ble, on_estado_ble)

    def limpieza_al_salir():
        """Guarda cualquier sesión clínica abierta y libera puertos MIDI/BLE al cerrar."""
        if registrador.sesion_activa:
            registrador.finalizar_y_guardar()
        midi.desconectar()
        if ble.conectado and ble.cliente:
            try:
                loop = asyncio.new_event_loop()
                loop.run_until_complete(ble.desconectar())
                loop.close()
            except Exception:
                pass

    atexit.register(limpieza_al_salir)
    def al_cambiar_perfil(nombre: str):
        """Sincroniza calibración o historial cuando cambia el paciente seleccionado."""
        vista_calibracion.sincronizar_desde_perfil(nombre)
        if vista_actual == "historial":
            contenedor_cuerpo.content = vista_historial.construir(cabecera.paciente_actual)

    def al_cambiar_vista(nueva_vista: str):
        """
        Alterna entre 'calibracion', 'juegos' e 'historial'.
        Cierra síncronamente el registro clínico antes de leer el historial para
        garantizar que la sesión recién terminada aparezca reflejada al instante.
        """
        nonlocal vista_actual
        vista_actual = nueva_vista
        if nueva_vista == "calibracion":
            vista_actividades.cerrar_registro_actual()
            page.run_task(vista_actividades.detener_todo)
            contenedor_cuerpo.content = vista_calibracion.construir()
        elif nueva_vista == "juegos":
            contenedor_cuerpo.content = vista_actividades.construir()
        elif nueva_vista == "historial":
            vista_actividades.cerrar_registro_actual()
            page.run_task(vista_actividades.detener_todo)
            contenedor_cuerpo.content = vista_historial.construir(cabecera.paciente_actual)
        page.update()

    # Inicialización de cabecera global y vistas principales
    cabecera = CabeceraGlobal(page, cinematica, al_cambiar_perfil, al_cambiar_vista)
    vista_calibracion = VistaCalibracion(page, cinematica, cabecera, ble, midi)
    vista_actividades = VistaActividades(
        page,
        cinematica,
        ble,
        midi,
        registrador=registrador,
        obtener_paciente=lambda: cabecera.paciente_actual,
    )
    vista_historial = VistaHistorial(page, registrador)

    def on_teclado(e: ft.KeyboardEvent):
        """Atajo global de teclado: barra espaciadora tara postura (salvo que la actividad la use)."""
        es_espacio = (e.key == " " or str(e.key).lower() == "space")
        if vista_actual == "juegos" and vista_actividades.on_tecla(e.key):
            return
        if es_espacio:
            cinematica.tarar_postura()
            page.update()

    page.on_keyboard_event = on_teclado

    async def escanear(e):
        """Escanea dispositivos BLE cercanos y preselecciona la pulsera si está disponible."""
        print("[UI] Escaneando BLE...")
        btn_scan.disabled = True
        page.update()
        dispositivos = await ble.escanear_dispositivos()
        print("[UI] Encontrados:", dispositivos)
        dd_ble.options = [
            ft.dropdown.Option(key=d.address, text=f"{d.name} ({d.address})")
            for d in dispositivos
        ]
        if dispositivos:
            dd_ble.value = dispositivos[0].address
            for d in dispositivos:
                if NOMBRE_DISPOSITIVO in (d.name or "") or "Pulsera" in (d.name or ""):
                    dd_ble.value = d.address
        btn_scan.disabled = False
        btn_conn.disabled = len(dispositivos) == 0
        page.update()

    async def conectar(e):
        """Conecta o desconecta la pulsera BLE seleccionada, apagando estímulos al salir."""
        if ble.conectado:
            await vista_actividades.detener_todo()
            await ble.enviar_comando_control(cmd=0x00, efecto=0, bpm=0, r=0, g=0, b=0)
            await ble.desconectar()
        elif dd_ble.value:
            await ble.conectar(dd_ble.value)

    btn_scan.on_click = escanear
    btn_conn.on_click = conectar

    barra_ble = ft.Container(
        padding=10,
        border_radius=12,
        bgcolor=BG_CARD,
        border=ft.Border.all(1, BORDER_SUBTLE),
        content=ft.Row(controls=[dd_ble, btn_scan, btn_conn], spacing=12),
    )

    # Autoconexión inicial con puerto MIDI virtual y renderizado de vista por defecto
    midi.autoconectar_loopmidi()
    contenedor_cuerpo.content = vista_calibracion.construir()

    page.add(
        ft.Column(
            controls=[cabecera.construir(), barra_ble, contenedor_cuerpo],
            spacing=10,
        )
    )
    page.update()


if __name__ == "__main__":
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "pulsera.musicoterapia.app.1.0"
        )
    ft.run(main)
