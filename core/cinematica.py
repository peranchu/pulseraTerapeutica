import math
import time
from models.telemetria import DatosPulsera

class ProcesadorCinematico:
    def __init__(self):
        self.ang_vertical   = 0.0
        self.ang_horizontal = 0.0
        self.tara_vertical   = 0.0
        self.tara_horizontal = 0.0

        self.inicializado = False
        self.grabando_rango = False
        self.ultimo_t = time.monotonic()
        self.restaurar_defecto()

    def restaurar_defecto(self):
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
        self.tope_arriba    =  5.0
        self.tope_abajo     = -5.0
        self.tope_derecha   =  5.0
        self.tope_izquierda = -5.0
        self.grabando_rango = True

    def detener_grabacion_rango(self):
        self.grabando_rango = False

    def actualizar(self, d: DatosPulsera, escala_accel: float, escala_gyro: float):
        ahora = time.monotonic()
        dt = max(0.001, min(0.2, ahora - self.ultimo_t))
        self.ultimo_t = ahora

        ax = d.accel_x_raw * escala_accel
        ay = d.accel_y_raw * escala_accel
        az = d.accel_z_raw * escala_accel

        wx = d.gyro_x_raw * escala_gyro
        wy = d.gyro_y_raw * escala_gyro

        grav_vert  = math.degrees(math.atan2(ax, az))
        grav_horiz = math.degrees(math.atan2(ay, az))

        if not self.inicializado:
            self.ang_vertical   = grav_vert
            self.ang_horizontal = grav_horiz
            self.inicializado = True
            return

        crudo_vert  = 0.92 * (self.ang_vertical - wy * dt) + 0.08 * grav_vert
        crudo_horiz = 0.92 * (self.ang_horizontal + wx * dt) + 0.08 * grav_horiz

        alpha = max(0.05, 1.0 - (self.suavizado * 0.85))
        self.ang_vertical   = alpha * crudo_vert  + (1.0 - alpha) * self.ang_vertical
        self.ang_horizontal = alpha * crudo_horiz + (1.0 - alpha) * self.ang_horizontal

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
        self.tara_vertical   = self.ang_vertical
        self.tara_horizontal = self.ang_horizontal

    @property
    def grados_vertical(self) -> float:
        v = self.ang_vertical - self.tara_vertical
        return -v if self.inv_vertical else v

    @property
    def grados_horizontal(self) -> float:
        v = self.ang_horizontal - self.tara_horizontal
        return -v if self.inv_horizontal else v

    def capturar_tope(self, direccion: str):
        if direccion == "ARRIBA":
            self.tope_arriba = max(3.0, self.grados_vertical)
        elif direccion == "ABAJO":
            self.tope_abajo = min(-3.0, self.grados_vertical)
        elif direccion == "DERECHA":
            self.tope_derecha = max(3.0, self.grados_horizontal)
        elif direccion == "IZQUIERDA":
            self.tope_izquierda = min(-3.0, self.grados_horizontal)

    def _normalizar_asimetrico(self, val: float, tope_neg: float, tope_pos: float) -> float:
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
        if self.modo_ejes == "HORIZONTAL":
            return 0.0
        return self._normalizar_asimetrico(self.grados_vertical, self.tope_abajo, self.tope_arriba)

    @property
    def horizontal_norm(self) -> float:
        if self.modo_ejes == "VERTICAL":
            return 0.0
        return self._normalizar_asimetrico(self.grados_horizontal, self.tope_izquierda, self.tope_derecha)
