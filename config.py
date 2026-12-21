"""
config.py
---------
Archivo centralizado de configuración para la aplicación de escritorio (Flet).
Almacena los identificadores Bluetooth (UUIDs) que deben coincidir exactamente
con los definidos en 'include/config.h' del firmware de la pulsera, así como los
factores de conversión por defecto para traducir los datos crudos (raw) del sensor.
"""

# Nombre exacto con el que se anuncia la Seeed XIAO nRF52840 Sense por radio BLE
NOMBRE_DISPOSITIVO   = "PulseraHaptica"

# Identificadores Únicos Universales (UUIDs) de 128 bits del perfil GATT:
UUID_SERVICIO        = "19B10000-E8F2-537E-4F6C-D104768A1214"  # Servicio principal de la pulsera
UUID_CHAR_TELEMETRIA = "19B10001-E8F2-537E-4F6C-D104768A1214"  # Canal Notify (16 bytes: Pulsera -> PC)
UUID_CHAR_CONTROL    = "19B10002-E8F2-537E-4F6C-D104768A1214"  # Canal Write  (6 bytes:  PC -> Pulsera)
UUID_FEEDBACK        = "19B10002-E8F2-537E-4F6C-D104768A1214"

# ============================================================================
# FACTORES DE CONVERSIÓN POR DEFECTO (Hoja de datos del sensor LSM6DS3)
# ============================================================================
# La pulsera envía enteros crudos de 16 bits (-32768 a +32767) para ahorrar batería
# y permitir que el terapeuta modifique la sensibilidad desde la interfaz.

# Acelerómetro (configurado por defecto en rango de ±4 G):
# 4.0 G / 32768 cuentas = 0.000122 G por cada unidad cruda (LSB).
ESCALA_ACCEL_DEFECTO = 0.000122  

# Giroscopio (configurado por defecto en rango de ±2000 grados/segundo):
# Cada unidad cruda equivale a 0.070 °/s (70 mdps/LSB).
ESCALA_GYRO_DEFECTO  = 0.070     
