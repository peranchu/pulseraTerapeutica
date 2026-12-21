"""
models/telemetria.py
--------------------
Define la estructura de datos que representa una lectura instantánea de la pulsera.
Desacopla el formato binario que llega por Bluetooth de la interfaz gráfica,
ofreciendo métodos limpios para calcular el voltaje y porcentaje de batería.
"""

from dataclasses import dataclass

@dataclass
class DatosPulsera:
    """
    Contenedor inmutable/estructurado para los 16 bytes desempaquetados de cada trama BLE.
    Todos los valores de sensores se almacenan en crudo (raw) tal como salen del chip.
    """
    bateria_raw: int = 0      # Lectura cruda del ADC de 12 bits (rango 0 a 4095)
    accel_x_raw: int = 0      # Aceleración cruda en eje X (-32768 a +32767)
    accel_y_raw: int = 0      # Aceleración cruda en eje Y (-32768 a +32767)
    accel_z_raw: int = 0      # Aceleración cruda en eje Z (-32768 a +32767)
    gyro_x_raw: int  = 0      # Velocidad angular cruda en eje X (-32768 a +32767)
    gyro_y_raw: int  = 0      # Velocidad angular cruda en eje Y (-32768 a +32767)
    gyro_z_raw: int  = 0      # Velocidad angular cruda en eje Z (-32768 a +32767)
    cargando: bool   = False  # True si el pin P0_17 detecta carga activa por USB-C
    vibrando: bool   = False  # True si el motor LRA está ejecutando un pulso en ese instante
    contador: int    = 0      # Número de secuencia (0-255) para auditar pérdida de paquetes

    def voltaje_bateria(self) -> float:
        """
        Convierte la lectura cruda del conversor analógico-digital (0-4095) a Voltios reales:
          1. (bateria_raw / 4095.0): Normaliza el valor entre 0.0 y 1.0 (ADC de 12 bits).
          2. * 3.6: Voltaje de referencia interno configurado en el nRF52840 (3.6 V).
          3. * 2.961: Factor inverso del divisor resistivo interno de la placa Seeed XIAO
                      (formado por resistencias de 1 MΩ y 510 kΩ: (1000 + 510) / 510 = 2.9607).
        """
        return (self.bateria_raw / 4095.0) * 3.6 * 2.961

    def porcentaje_bateria(self) -> int:
        """
        Estima el porcentaje de carga de una celda LiPo estándar de 3.7 V nominales:
          - 4.20 V se considera 100 % cargada.
          - 3.30 V se considera 0 % (umbral seguro de corte antes de descargar la celda).
        Usa max(0, min(100, ...)) para acotar siempre el resultado entre 0 % y 100 %.
        """
        v = self.voltaje_bateria()
        pct = int(((v - 3.30) / (4.20 - 3.30)) * 100)
        return max(0, min(100, pct))
