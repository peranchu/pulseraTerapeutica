"""
core/ble_manager.py
-------------------
Capa de comunicación inalámbrica basada en la librería asíncrona 'bleak'.
Gestiona el ciclo de vida de la conexión Bluetooth Low Energy (BLE) sin bloquear
el hilo principal de la interfaz gráfica de Flet, y traduce las tramas binarias
de 16 bytes (entrada) y 6 bytes (salida) con serialización de escrituras GATT.
"""

import asyncio
import struct
from typing import Callable, Optional
from bleak import BleakScanner, BleakClient
from config import UUID_CHAR_TELEMETRIA, UUID_FEEDBACK
from models.telemetria import DatosPulsera


class GestorBLE:
    def __init__(
        self,
        on_datos_recibidos: Callable[[DatosPulsera], None],
        on_estado_cambiado: Callable[[bool, str], None]
    ):
        """
        Inicializa el gestor guardando las funciones 'callback' de la interfaz gráfica
        a las que avisará cada vez que lleguen datos nuevos o cambie el estado del enlace.
        """
        self.cliente: Optional[BleakClient] = None
        self.on_datos_recibidos = on_datos_recibidos
        self.on_estado_cambiado = on_estado_cambiado
        self.conectado = False
        # Cerrojo asíncrono para evitar escrituras GATT concurrentes en Windows/BlueZ
        self._lock_tx = asyncio.Lock()

    async def escanear_dispositivos(self):
        """
        Escanea el espectro BLE durante 4 segundos de forma asíncrona.
        Filtra y devuelve únicamente los dispositivos que emiten un nombre legible.
        """
        dispositivos = await BleakScanner.discover(timeout=4.0)
        return [d for d in dispositivos if d.name]

    async def conectar(self, direccion: str):
        """
        Establece conexión GATT con la dirección MAC/UUID seleccionada, registra el
        callback para desconexiones inesperadas y activa la suscripción (Notify)
        para recibir los paquetes de telemetría.
        """
        try:
            self.on_estado_cambiado(False, f"Conectando a {direccion}...")
            self.cliente = BleakClient(direccion, disconnected_callback=self._al_desconectar)
            await self.cliente.connect()
            self.conectado = True

            # Suscripción automática a la característica de telemetría IMU
            await self.cliente.start_notify(UUID_CHAR_TELEMETRIA, self._procesar_trama)
            self.on_estado_cambiado(True, f"Conectado ({direccion})")

        except Exception as e:
            self.conectado = False
            self.on_estado_cambiado(False, f"Error de conexión: {e}")

    async def desconectar(self):
        """Cierra ordenadamente la suscripción de notificaciones y libera el enlace BLE."""
        if self.cliente and self.cliente.is_connected:
            await self.cliente.stop_notify(UUID_CHAR_TELEMETRIA)
            await self.cliente.disconnect()
        self.conectado = False
        self.on_estado_cambiado(False, "Desconectado")

    def _al_desconectar(self, client):
        """Callback interno disparado por Bleak si la pulsera se apaga o sale de alcance."""
        self.conectado = False
        self.on_estado_cambiado(False, "Conexión perdida con la pulsera")

    def _procesar_trama(self, sender, data: bytearray):
        """
        Desempaqueta la trama binaria de 16 bytes enviada por el firmware C++:
          - '<'      : Orden de bytes Little-Endian.
          - 'H'      : uint16 (2 bytes) -> bateria_raw.
          - 'hhhhhh' : 6x int16 (12 bytes) -> accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z.
          - 'B'      : uint8 (1 byte) -> flags (máscara de bits).
          - 'B'      : uint8 (1 byte) -> contador de secuencia.
        """
        if len(data) != 16:
            return  # Descarta paquetes corruptos o incompletos

        bat, ax, ay, az, gx, gy, gz, flags, cnt = struct.unpack('<HhhhhhhBB', data)

        datos = DatosPulsera(
            bateria_raw=bat,
            accel_x_raw=ax, accel_y_raw=ay, accel_z_raw=az,
            gyro_x_raw=gx,  gyro_y_raw=gy,  gyro_z_raw=gz,
            cargando=bool(flags & 0x01),  # Bit 0: estado de carga
            vibrando=bool(flags & 0x02),  # Bit 1: motor háptico activo
            contador=cnt
        )
        self.on_datos_recibidos(datos)

    async def enviar_orden(self, cmd: int, efecto: int, bpm: int, r: int, g: int, b: int):
        """Alias compatible que delega en `enviar_comando_control`."""
        await self.enviar_comando_control(cmd=cmd, efecto=efecto, bpm=bpm, r=r, g=g, b=b)

    async def enviar_comando_control(
        self, cmd: int, efecto: int = 1, bpm: int = 0, r: int = 0, g: int = 0, b: int = 0
    ):
        """
        Envía la TramaControl de 6 bytes exacta definida en el firmware:
          cmd:    0x00=Detener, 0x01=Pulso único + LED, 0x02=Ritmo BPM, 0x03=Luz fija
          efecto: Efecto DRV2605L (1..123)
          bpm:    Pulsos por minuto (si cmd == 0x02)
          r,g,b:  Color WS2812B (0..255)
        """
        if not self.conectado or not self.cliente or not self.cliente.is_connected:
            return

        # Si es una actualización continua de color (0x03) y el canal BLE ya está
        # ocupado enviando un pulso háptico o parada, descartamos este frame intermedio
        # para no retrasar comandos críticos.
        if cmd == 0x03 and self._lock_tx.locked():
            return

        paquete = struct.pack(
            "<BBBBBB",
            max(0, min(255, int(cmd))),
            max(0, min(123, int(efecto))),
            max(0, min(255, int(bpm))),
            max(0, min(255, int(r))),
            max(0, min(255, int(g))),
            max(0, min(255, int(b))),
        )

        async with self._lock_tx:
            try:
                await self.cliente.write_gatt_char(UUID_FEEDBACK, paquete, response=False)
            except Exception as e:
                print(f"[BLE CONTROL ERROR]: {e}")
