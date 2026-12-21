"""
main.py
-------
Punto de entrada principal de la aplicación de escritorio 'Pulsera Musicoterapia'.
"""

import asyncio
import atexit
import flet as ft

from core.ble_manager import GestorBLE
from core.cinematica import ProcesadorCinematico
from core.motor_midi import GestorMIDI
from models.telemetria import DatosPulsera
from config import ESCALA_ACCEL_DEFECTO, ESCALA_GYRO_DEFECTO, NOMBRE_DISPOSITIVO
from ui.cabecera_global import CabeceraGlobal
from ui.monitor_view import VistaCalibracion

BG_APP        = "#0D1117"
BG_CARD       = "#161B22"
BORDER_SUBTLE = "#30363D"
ACCENT_CYAN   = "#38BDF8"
ACCENT_GREEN  = "#34D399"
ACCENT_RED    = "#F87171"

def main(page: ft.Page):
    page.title = "Pulsera Musicoterapia"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG_APP
    page.padding = 12
    page.scroll = ft.ScrollMode.ADAPTIVE

    page.window.width = 1320
    page.window.height = 880
    page.window.min_width = 1220
    page.window.min_height = 820

    cinematica = ProcesadorCinematico()
    midi = GestorMIDI()

    vista_actual = "calibracion"
    contenedor_cuerpo = ft.Container(expand=True)

    dd_ble = ft.Dropdown(
        label="Pulsera BLE",
        expand=True,
        border_color=BORDER_SUBTLE,
        text_size=13,
        options=[]
    )
    btn_scan = ft.OutlinedButton("Buscar Pulsera", icon=ft.Icons.BLUETOOTH_SEARCHING)
    btn_conn = ft.FilledButton("Conectar", icon=ft.Icons.LINK, disabled=True)

    def on_estado_ble(conectado: bool, msg: str):
        cabecera.actualizar_estado_ble(conectado)
        vista_calibracion.set_conectado(conectado)
        btn_conn.content = "Desconectar" if conectado else "Conectar"
        page.update()

    def on_datos_ble(d: DatosPulsera):
        try:
            cinematica.actualizar(d, ESCALA_ACCEL_DEFECTO, ESCALA_GYRO_DEFECTO)
            cabecera.actualizar_bateria(d.porcentaje_bateria(), d.cargando)
            if vista_actual == "calibracion":
                vista_calibracion.actualizar_cursor()
            page.update()
        except Exception as err:
            print(f"[ERROR TELEMETRÍA]: {err}")

    ble = GestorBLE(on_datos_ble, on_estado_ble)

    def limpieza_al_salir():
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
        vista_calibracion.sincronizar_desde_perfil(nombre)

    def al_cambiar_vista(nueva_vista: str):
        nonlocal vista_actual
        vista_actual = nueva_vista
        if nueva_vista == "calibracion":
            contenedor_cuerpo.content = vista_calibracion.construir()
        else:
            contenedor_cuerpo.content = ft.Container(
                padding=40,
                border_radius=16,
                bgcolor=BG_CARD,
                border=ft.Border.all(1, BORDER_SUBTLE),
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    controls=(
                        ft.Icon(ft.Icons.MUSIC_NOTE, size=48, color=ACCENT_CYAN),
                        ft.Text(
                            f"Actividades Musicales para: {cabecera.paciente_actual}",
                            size=18,
                            weight=ft.FontWeight.BOLD
                        ),
                        ft.Text(
                            f"Salida MIDI activa: {midi.nombre_puerto} (Canal {midi.canal + 1})"
                            if midi.conectado else "Configura tu puerto loopMIDI en la pestaña Calibración.",
                            size=13,
                            color=ACCENT_GREEN if midi.conectado else ACCENT_RED
                        )
                    ),
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=10
                )
            )
        page.update()

    cabecera = CabeceraGlobal(page, cinematica, al_cambiar_perfil, al_cambiar_vista)
    vista_calibracion = VistaCalibracion(page, cinematica, cabecera, ble, midi)

    def on_teclado(e: ft.KeyboardEvent):
        if e.key == " " and vista_actual == "calibracion":
            cinematica.tarar_postura()
            page.update()

    page.on_keyboard_event = on_teclado

    async def escanear(e):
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
        if ble.conectado:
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
        content=ft.Row(controls=[dd_ble, btn_scan, btn_conn], spacing=12)
    )

    midi.autoconectar_loopmidi()
    contenedor_cuerpo.content = vista_calibracion.construir()

    page.add(
        ft.Column(
            controls=[cabecera.construir(), barra_ble, contenedor_cuerpo],
            spacing=10
        )
    )
    page.update()
    

if __name__ == "__main__":
    ft.run(main)
