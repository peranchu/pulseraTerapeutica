"""
Motor de procesamiento cinemático y fusión sensorial (core/cinematica.py).

Convierte las lecturas crudas de acelerómetro y giroscopio (DatosPulsera) recibidas
desde la unidad inercial (IMU) de la pulsera en ángulos de inclinación vertical y
horizontal mediante un filtro complementario, aplica la tara postural, normaliza los
ángulos de forma asimétrica respecto a los límites articulares del paciente y filtra
la señal con zona muerta y suavizado exponencial.
"""

import math
import time
from models.telemetria import DatosPulsera


class ProcesadorCinematico:
    """
    Procesador cinemático de 6 grados de libertad (acelerómetro + giroscopio) para rehabilitación.

    Attributes:
        ang_vertical (float): Ángulo vertical absoluto fusionado en grados.
        ang_horizontal (float): Ángulo horizontal absoluto fusionado en grados.
        tara_vertical (float): Offset vertical de la postura neutra tarada en grados.
        tara_horizontal (float): Offset horizontal de la postura neutra tarada en grados.
        inicializado (bool): Indica si ya se recibió la primera muestra para alinear con gravedad.
        grabando_rango (bool): Indica si está activo el barrido continuo de límites máximos.
        ultimo_t (float): Marca de tiempo monotónica (s) de la última muestra procesada.
        tope_arriba (float): Límite articular máximo superior en grados (> 0).
        tope_abajo (float): Límite articular máximo inferior en grados (< 0).
        tope_derecha (float): Límite articular máximo derecho en grados (> 0).
        tope_izquierda (float): Límite articular máximo izquierdo en grados (< 0).
        zona_muerta (float): Fracción central ignorada para filtrar temblor en reposo (0.0 a 0.35).
        suavizado (float): Factor de amortiguación exponencial (0.0 = directo, 0.9 = muy amortiguado).
        inv_vertical (bool): Invierte el signo del eje vertical si es True.
        inv_horizontal (bool): Invierte el signo del eje horizontal si es True.
        modo_ejes (str): Ejes habilitados para la actividad ('2D', 'VERTICAL' o 'HORIZONTAL').
        efecto_haptico (int): ID del efecto de vibración preferido en la ROM del DRV2605L.
        muneca (str): Lateralidad configurada para la pulsera ('DERECHA' o 'IZQUIERDA').
    """

    def __init__(self):
        """Inicializa el procesador cinemático, el reloj monotónico y los valores clínicos por defecto."""
        self.ang_vertical   = 0.0
        self.ang_horizontal = 0.0
        self.tara_vertical   = 0.0
        self.tara_horizontal = 0.0

        self.inicializado = False
        self.grabando_rango = False
        self.ultimo_t = time.monotonic()
        self.restaurar_defecto()

    def restaurar_defecto(self):
        """Restablece los topes articulares (±25°), filtros, modo de ejes y lateralidad por defecto."""
        self.tope_arriba    =  25.0
        self.tope_abajo     = -25.0
        self.tope_derecha   =  25.0
        self.tope_izquierda = -25.0

        self.zona_muerta    = 0.08
        self.suavizado      = 0.40
        self.inv_vertical   = False
        self.inv_horizontal = False
        self.modo_ejes      = "2D"       # "2D", "VERTICAL", "HORIZONTAL"
        self.efecto_haptico = 1          # 1: Golpe firme (DRV2605L)
        self.muneca         = "DERECHA"  # "DERECHA" o "IZQUIERDA"

    def iniciar_grabacion_rango(self):
        """
        Inicia el barrido continuo de rango articular, reiniciando los topes a un umbral
        mínimo de seguridad (±5°) para registrar los extremos alcanzados por el paciente.
        """
        self.tope_arriba    =  5.0
        self.tope_abajo     = -5.0
        self.tope_derecha   =  5.0
        self.tope_izquierda = -5.0
        self.grabando_rango = True

    def detener_grabacion_rango(self):
        """Finaliza el barrido continuo de límites articulares máximos."""
        self.grabando_rango = False

    def actualizar(self, d: DatosPulsera, escala_accel: float, escala_gyro: float):
        """
        Procesa un paquete de telemetría cruda de la IMU aplicando filtro complementario
        y suavizado paso bajo.

        Args:
            d (DatosPulsera): Muestra cruda con lecturas enteras de acelerómetro y giroscopio.
            escala_accel (float): Factor de conversión de cuentas crudas del acelerómetro a g.
            escala_gyro (float): Factor de conversión de cuentas crudas del giroscopio a °/s.
        """
        # Cálculo del intervalo de muestreo acotado entre 1 ms y 200 ms para estabilidad
        ahora = time.monotonic()
        dt = max(0.001, min(0.2, ahora - self.ultimo_t))
        self.ultimo_t = ahora

        # Conversión de unidades crudas a magnitudes físicas (g y °/s)
        ax = d.accel_x_raw * escala_accel
        ay = d.accel_y_raw * escala_accel
        az = d.accel_z_raw * escala_accel

        wx = d.gyro_x_raw * escala_gyro
        wy = d.gyro_y_raw * escala_gyro

        # Estimación estática de inclinación mediante el vector gravedad
        grav_vert  = math.degrees(math.atan2(ax, az))
        grav_horiz = math.degrees(math.atan2(ay, az))

        # Primera muestra: alinea directamente con la gravedad sin transitorio inicial
        if not self.inicializado:
            self.ang_vertical   = grav_vert
            self.ang_horizontal = grav_horiz
            self.inicializado = True
            return

        # Filtro complementario (92% integración de giroscopio + 8% referencia gravitacional)
        crudo_vert  = 0.92 * (self.ang_vertical - wy * dt) + 0.08 * grav_vert
        crudo_horiz = 0.92 * (self.ang_horizontal + wx * dt) + 0.08 * grav_horiz

        # Filtro paso bajo exponencial configurable por el terapeuta
        alpha = max(0.05, 1.0 - (self.suavizado * 0.85))
        self.ang_vertical   = alpha * crudo_vert  + (1.0 - alpha) * self.ang_vertical
        self.ang_horizontal = alpha * crudo_horiz + (1.0 - alpha) * self.ang_horizontal

        # Expansión dinámica de topes mientras está activa la grabación de rango
        if self.grabando_rango:
            gv = self.grados_vertical
            gh = self.grados_horizontal
            if gv > self.tope_arriba:
                self.tope_arriba = gv
            elif gv < self.tope_abajo:
                self.tope_abajo = gv
            if gh > self.tope_derecha:
                self.tope_derecha = gh
            elif gh < self.tope_izquierda:
                self.tope_izquierda = gh

    def tarar_postura(self):
        """Fija la inclinación vertical y horizontal actual como postura neutra de referencia (0°, 0°)."""
        self.tara_vertical   = self.ang_vertical
        self.tara_horizontal = self.ang_horizontal

    @property
    def grados_vertical(self) -> float:
        """float: Inclinación vertical relativa a la tara (en grados), aplicando inversión si está activa."""
        v = self.ang_vertical - self.tara_vertical
        return -v if self.inv_vertical else v

    @property
    def grados_horizontal(self) -> float:
        """float: Inclinación horizontal relativa a la tara (en grados), aplicando inversión si está activa."""
        v = self.ang_horizontal - self.tara_horizontal
        return -v if self.inv_horizontal else v

    def capturar_tope(self, direccion: str):
        """
        Fija un límite cardinal individual usando la inclinación actual de la muñeca,
        garantizando un margen mínimo de ±3° para evitar divisiones por cero.

        Args:
            direccion (str): Punto cardinal a fijar ('ARRIBA', 'ABAJO', 'DERECHA' o 'IZQUIERDA').
        """
        if direccion == "ARRIBA":
            self.tope_arriba = max(3.0, self.grados_vertical)
        elif direccion == "ABAJO":
            self.tope_abajo = min(-3.0, self.grados_vertical)
        elif direccion == "DERECHA":
            self.tope_derecha = max(3.0, self.grados_horizontal)
        elif direccion == "IZQUIERDA":
            self.tope_izquierda = min(-3.0, self.grados_horizontal)

    def _normalizar_asimetrico(self, val: float, tope_neg: float, tope_pos: float) -> float:
        """
        Normaliza un ángulo en grados al rango [-1.0, +1.0] respetando topes asimétricos
        y reescala linealmente el recorrido fuera de la zona muerta para evitar saltos.

        Args:
            val (float): Ángulo relativo actual en grados.
            tope_neg (float): Límite articular negativo en grados (< 0).
            tope_pos (float): Límite articular positivo en grados (> 0).

        Returns:
            float: Coordenada normalizada y filtrada en el intervalo [-1.0, +1.0].
        """
        if val >= 0:
            bruto = min(1.0, val / max(3.0, tope_pos))
        else:
            bruto = max(-1.0, -(val / min(-3.0, tope_neg)))

        if abs(bruto) <= self.zona_muerta:
            return 0.0

        signo = 1.0 if bruto > 0 else -1.0
        return signo * ((abs(bruto) - self.zona_muerta) / max(0.01, 1.0 - self.zona_muerta))

    @property
    def vertical_norm(self) -> float:
        """float: Salida vertical normalizada en [-1.0, +1.0] (devuelve 0.0 en modo 'HORIZONTAL')."""
        if self.modo_ejes == "HORIZONTAL":
            return 0.0
        return self._normalizar_asimetrico(self.grados_vertical, self.tope_abajo, self.tope_arriba)

    @property
    def horizontal_norm(self) -> float:
        """float: Salida horizontal normalizada en [-1.0, +1.0] (devuelve 0.0 en modo 'VERTICAL')."""
        if self.modo_ejes == "VERTICAL":
            return 0.0
        return self._normalizar_asimetrico(self.grados_horizontal, self.tope_izquierda, self.tope_derecha)
