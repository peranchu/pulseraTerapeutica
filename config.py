"""
config.py
---------
Archivo centralizado de configuración técnica, hardware Bluetooth Low Energy (BLE),
escalas de conversión de la Unidad de Medición Inercial (IMU) y rutas persistentes
de almacenamiento local para la aplicación 'Pulsera Musicoterapia'.

Nota sobre empaquetado (.exe):
    Cuando PyInstaller / `flet pack` ejecuta la aplicación en modo de un solo archivo,
    el directorio de trabajo temporal (`_MEIPASS`) se crea en cada arranque y se borra
    al cerrar. Por ello, `DIR_DATOS_USUARIO` apunta al directorio personal del usuario
    (`Path.home() / "PulseraMusicoterapiaData"`), garantizando que los perfiles e
    historiales clínicos persistan entre ejecuciones y tengan permisos de escritura.
"""

from pathlib import Path

# ==============================================================================
# IDENTIFICACIÓN Y PARÁMETROS BLUETOOTH LOW ENERGY (BLE)
# ==============================================================================

#: Nombre anunciado por el firmware de la pulsera durante el escaneo BLE.
NOMBRE_DISPOSITIVO: str = "PulseraMusicoterapia"

#: UUID del servicio GATT principal expuesto por la pulsera.
UUID_SERVICIO_PULSERA: str = "19B10000-E8F2-537E-4F6C-D104768A1214"

#: UUID de la característica de notificación (pulsera -> PC) con telemetría IMU y batería.
UUID_CHAR_TELEMETRIA: str = "19B10001-E8F2-537E-4F6C-D104768A1214"

#: UUID de la característica de escritura (PC -> pulsera) para comandos hápticos y LED RGB.
UUID_FEEDBACK: str = "19B10002-E8F2-537E-4F6C-D104768A1214"

# ==============================================================================
# FACTORES DE ESCALA DEL SENSOR INERCIAL (IMU 6-DOF)
# ==============================================================================

#: Factor de conversión por defecto para el acelerómetro lineal (LSB a unidades 'g', ±4g).
ESCALA_ACCEL_DEFECTO: float = 1.0 / 8192.0

#: Factor de conversión por defecto para el giroscopio (LSB a °/s, ±500 °/s).
ESCALA_GYRO_DEFECTO: float = 1.0 / 65.536

# ==============================================================================
# RUTAS PERSISTENTES PARA EL EJECUTABLE (.EXE)
# ==============================================================================

#: Carpeta raíz persistente en el perfil del usuario (`C:\Users\<usuario>\PulseraMusicoterapiaData`).
DIR_DATOS_USUARIO: Path = Path.home() / "PulseraMusicoterapiaData"
DIR_DATOS_USUARIO.mkdir(parents=True, exist_ok=True)
