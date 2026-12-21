"""
Motor Espacial, Retícula Adaptativa y Audio del Radar Sonoro (ui/actividades/radar_sonoro/radar_motor.py).

Gestiona la lógica matemática y multisensorial de la Actividad 4 ("Buscador de Metales"):
- Adapta los límites espaciales de búsqueda al rango articular calibrado del paciente
  (`rango_h`, `rango_v`) y al factor de amplitud terapéutica (50 % - 120 %).
- Calcula la proximidad normalizada (`0.0` lejos -> `1.0` en el blanco) en modos 2D y 1D.
- Modula la frecuencia de pulsos tipo detector de metales (LED RGB + vibración háptica).
- Reproduce archivos de audio de la historia sonora del paciente (`.wav`, `.mp3`, `.ogg`)
  variando su volumen suavemente según la cercanía al punto objetivo, o sintetiza tonos MIDI.
"""

import math
import os
import random

try:
    import pygame
    PYGAME_DISPONIBLE = True
except ImportError:
    PYGAME_DISPONIBLE = False

class MotorRadarSonoro:
    """
    Motor de cálculo espacial adaptativo, guía multisensorial y audio personalizado.

    Attributes:
        midi (GestorMIDI | None): Controlador de salida MIDI para síntesis de respaldo.
        modo_espacio (str): Geometría de búsqueda ('2D', '1D_VERTICAL' o '1D_HORIZONTAL').
        limite_x (float): Semiancho accesible normalizado en X (0.15 a 1.0) según movilidad real.
        limite_y (float): Semialto accesible normalizado en Y (0.15 a 1.0) según movilidad real.
        factor_amplitud (float): Multiplicador terapéutico del área (0.50 a 1.20, defecto 0.85).
        radio_captura (float): Distancia normalizada máxima para considerar encontrado el objetivo.
        objetivo_x (float): Coordenada X actual del sonido oculto dentro de `[-limite_x, limite_x]`.
        objetivo_y (float): Coordenada Y actual del sonido oculto dentro de `[-limite_y, limite_y]`.
        objetivos_encontrados (int): Contador acumulado de sonidos descubiertos en la sesión.
        ruta_audio (str | None): Ruta al archivo de audio cargado (historia sonora del paciente).
        nombre_audio (str): Nombre legible del archivo cargado o modo MIDI activo.
        audio_cargado (bool): True si existe un archivo de audio listo para modular volumen.
    """

    def __init__(self, midi=None):
        """
        Inicializa el motor del radar sonoro y el mezclador de audio si está disponible.

        Args:
            midi (GestorMIDI | None): Instancia del gestor MIDI de la aplicación.
        """
        self.midi = midi
        self.modo_espacio = "2D"
        self.limite_x = 0.85
        self.limite_y = 0.85
        self.factor_amplitud = 0.85
        self.radio_captura = 0.16

        self.objetivo_x = 0.0
        self.objetivo_y = 0.45
        self.objetivos_encontrados = 0

        self.ruta_audio: str | None = None
        self.nombre_audio = "Síntesis MIDI (Sin archivo)"
        self.audio_cargado = False
        self._canal_audio = None
        self._sonido_pygame = None

        if PYGAME_DISPONIBLE:
            try:
                if not pygame.mixer.get_init():
                    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            except Exception as err:
                print(f"[RADAR AUDIO INIT] {err}")
    def adaptar_reticula_a_paciente(self, cinematica):
        """
        Ajusta los límites activos de la retícula (`limite_x`, `limite_y`) proporcionalmente
        al rango articular calibrado del paciente (`rango_h` y `rango_v` en grados).

        Si un paciente tiene movilidad asimétrica (ej. 60° verticales frente a 20° horizontales),
        el eje más limitado se escala proporcionalmente para que todos los puntos dentro de la
        retícula sean cómodamente alcanzables, modulados por `self.factor_amplitud`.

        Args:
            cinematica (ProcesadorCinematico): Procesador con los rangos calibrados en grados.
        """
        rango_h = max(5.0, float(getattr(cinematica, "rango_h", 40.0)))
        rango_v = max(5.0, float(getattr(cinematica, "rango_v", 40.0)))
        max_rango = max(rango_h, rango_v)

        prop_x = max(0.25, min(1.0, rango_h / max_rango))
        prop_y = max(0.25, min(1.0, rango_v / max_rango))

        self.limite_x = max(0.15, min(1.0, prop_x * self.factor_amplitud))
        self.limite_y = max(0.15, min(1.0, prop_y * self.factor_amplitud))

        if self.modo_espacio == "1D_VERTICAL":
            self.limite_x = 0.0
        elif self.modo_espacio == "1D_HORIZONTAL":
            self.limite_y = 0.0

        self.objetivo_x = max(-self.limite_x, min(self.limite_x, self.objetivo_x))
        self.objetivo_y = max(-self.limite_y, min(self.limite_y, self.objetivo_y))

    def cargar_archivo_audio(self, ruta: str) -> tuple[bool, str]:
        """
        Carga un archivo de sonido significativo del paciente (`.wav`, `.mp3`, `.ogg`)
        para reproducirlo en bucle modulando su volumen según la cercanía espacial.

        Args:
            ruta (str): Ruta completa en disco al archivo de audio seleccionado.

        Returns:
            tuple[bool, str]: Tupla `(exito, mensaje_estado)` para mostrar en la interfaz.
        """
        if not ruta or not os.path.isfile(ruta):
            return False, "Archivo no encontrado."

        if not PYGAME_DISPONIBLE:
            return False, "Instala 'pygame' (pip install pygame) para reproducir archivos de audio."

        try:
            self.detener_audio()
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._sonido_pygame = pygame.mixer.Sound(ruta)
            self.ruta_audio = ruta
            self.nombre_audio = os.path.basename(ruta)
            self.audio_cargado = True
            return True, f"Audio listo: {self.nombre_audio}"
        except Exception as err:
            self.audio_cargado = False
            self.nombre_audio = "Síntesis MIDI (Sin archivo)"
            return False, f"Error al cargar audio: {err}"

    def limpiar_archivo_audio(self):
        """Descarga el archivo de audio personalizado y vuelve al modo de síntesis MIDI."""
        self.detener_audio()
        self._sonido_pygame = None
        self.ruta_audio = None
        self.audio_cargado = False
        self.nombre_audio = "Síntesis MIDI (Sin archivo)"

    def actualizar_volumen_audio(self, activo: bool, proximidad: float):
        """
        Arranca, modula el volumen o detiene el archivo de audio cargado según la proximidad.

        Aplica una curva cuadrática suave (`proximidad ** 1.6`) para que el sonido emerja
        con claridad al acercarse al blanco, imitando la sintonización de una emisora.

        Args:
            activo (bool): True si la búsqueda está en marcha; False para silenciar.
            proximidad (float): Cercanía normalizada al objetivo (`0.0` lejos -> `1.0` centro).
        """
        if not (self.audio_cargado and self._sonido_pygame and PYGAME_DISPONIBLE):
            return

        if not activo:
            self.detener_audio()
            return

        volumen = max(0.02, min(1.0, proximidad ** 1.6))
        if self._canal_audio is None or not self._canal_audio.get_busy():
            self._canal_audio = self._sonido_pygame.play(loops=-1)
        if self._canal_audio is not None:
            self._canal_audio.set_volume(volumen)

    def detener_audio(self):
        """Detiene inmediatamente la reproducción del archivo de audio en curso."""
        if self._canal_audio is not None:
            try:
                self._canal_audio.stop()
            except Exception:
                pass
            self._canal_audio = None
    def colocar_objetivo_manual(self, x_norm: float, y_norm: float):
        """
        Coloca el sonido oculto en la posición elegida manualmente por el terapeuta en el radar,
        acotándola dentro de los límites accesibles del paciente (`[-limite_x, limite_x]`).

        Args:
            x_norm (float): Coordenada horizontal normalizada (`-1.0` a `1.0`).
            y_norm (float): Coordenada vertical normalizada (`-1.0` a `1.0`).
        """
        self.objetivo_x = max(-self.limite_x, min(self.limite_x, x_norm))
        self.objetivo_y = max(-self.limite_y, min(self.limite_y, y_norm))

    def generar_objetivo_aleatorio(self):
        """
        Genera una nueva posición objetivo aleatoria dentro de la retícula accesible del paciente,
        procurando que quede separada al menos `0.30` unidades del objetivo anterior.
        """
        for _ in range(12):
            nx = random.uniform(-self.limite_x, self.limite_x) if self.limite_x > 0 else 0.0
            ny = random.uniform(-self.limite_y, self.limite_y) if self.limite_y > 0 else 0.0
            if math.hypot(nx - self.objetivo_x, ny - self.objetivo_y) >= 0.30:
                self.objetivo_x = nx
                self.objetivo_y = ny
                return
        self.objetivo_x = random.uniform(-self.limite_x, self.limite_x) if self.limite_x > 0 else 0.0
        self.objetivo_y = random.uniform(-self.limite_y, self.limite_y) if self.limite_y > 0 else 0.0

    def evaluar_proximidad(self, cursor_x: float, cursor_y: float) -> dict:
        """
        Evalúa la posición actual de la muñeca frente al objetivo oculto y calcula los
        parámetros de guía multisensorial (proximidad, intervalo de pulso, color LED y nota).

        Args:
            cursor_x (float): Posición horizontal normalizada de la muñeca (`-1.0` a `1.0`).
            cursor_y (float): Posición vertical normalizada de la muñeca (`-1.0` a `1.0`).

        Returns:
            dict: Diccionario con distancia, proximidad, en_diana, intervalo_pulso_s, rgb, color_hex y nota_midi.
        """
        dx = (cursor_x - self.objetivo_x) if self.modo_espacio != "1D_VERTICAL" else 0.0
        dy = (cursor_y - self.objetivo_y) if self.modo_espacio != "1D_HORIZONTAL" else 0.0
        distancia = math.hypot(dx, dy)

        dist_max = max(0.35, math.hypot(max(0.2, self.limite_x * 2), max(0.2, self.limite_y * 2)))
        proximidad = max(0.0, min(1.0, 1.0 - (distancia / dist_max)))
        en_diana = distancia <= self.radio_captura

        intervalo_pulso_s = max(0.14, 1.10 - (proximidad ** 1.3) * 0.96)

        if proximidad < 0.45:
            rgb = (56, 189, 248)
            color_hex = "#38BDF8"
        elif proximidad < 0.80:
            rgb = (251, 191, 36)
            color_hex = "#FBBF24"
        else:
            rgb = (52, 211, 153)
            color_hex = "#34D399"

        pentatonica = (0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24)
        idx_nota = min(len(pentatonica) - 1, int(proximidad * len(pentatonica)))
        nota_midi = 60 + pentatonica[idx_nota]

        return {
            "distancia": distancia,
            "proximidad": proximidad,
            "en_diana": en_diana,
            "intervalo_pulso_s": intervalo_pulso_s,
            "rgb": rgb,
            "color_hex": color_hex,
            "nota_midi": nota_midi,
        }

    def emitir_pulso_detector(self, nota_midi: int, proximidad: float):
        """Emite un bip MIDI breve cuando no hay archivo de audio personalizado cargado."""
        if not self.audio_cargado and self.midi and self.midi.conectado:
            vel = int(45 + proximidad * 80)
            self.midi.tocar_notas((nota_midi,), velocidad=vel, duracion=0.09)

    def emitir_acorde_recompensa(self):
        """Dispara un acorde mayor luminoso al descubrir y capturar el objetivo sonoro."""
        self.objetivos_encontrados += 1
        if self.midi and self.midi.conectado:
            self.midi.tocar_notas((60, 64, 67, 72), velocidad=112, duracion=0.45)
