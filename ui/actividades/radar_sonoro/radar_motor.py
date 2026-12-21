"""
Motor Espacial Multi-Objetivo y Paisaje Sonoro (ui/actividades/radar_sonoro/radar_motor.py).

Gestiona hasta `MAX_OBJETIVOS` (6) puntos sonoros persistentes en el espacio calibrado:
- Cada objetivo tiene su propio archivo de audio (`.wav`, `.mp3`, `.ogg`) o nota MIDI.
- Silencio absoluto cuando no hay nodos sembrados o cuando el cursor está fuera del
  halo de audición (`radio_audicion`).
- Los objetivos permanecen fijos tras ser descubiertos y se pueden seleccionar para moverlos.
"""

import math
import os
import random

os.environ.setdefault("SDL_AUDIODRIVER", "directsound")

try:
    import pygame
    PYGAME_DISPONIBLE = True
except ImportError:
    PYGAME_DISPONIBLE = False


class MotorRadarSonoro:
    """Motor de cálculo espacial adaptativo multi-objetivo con mezcla de audio por proximidad."""

    MAX_OBJETIVOS = 6
    PALETA_NODOS = ("#38BDF8", "#FBBF24", "#A78BFA", "#F472B6", "#34D399", "#FB923C")
    PENTATONICA = (0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24)

    def __init__(self, midi=None):
        """Inicializa el motor multi-objetivo con un primer nodo sonoro por defecto."""
        self.midi = midi
        self.modo_espacio = "2D"
        self.limite_x = 0.85
        self.limite_y = 0.85
        self.factor_amplitud = 0.85
        self.radio_captura = 0.16

        self.objetivos: list[dict] = []
        self.id_seleccionado: int | None = None
        self.objetivos_encontrados = 0
        self._siguiente_id = 1
        self._mixer_listo = False

        self.agregar_objetivo(x=0.0, y=0.45)

    def _asegurar_mixer(self) -> bool:
        """Inicializa `pygame.mixer` con 16 canales simultáneos bajo demanda."""
        if not PYGAME_DISPONIBLE:
            return False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
                pygame.mixer.set_num_channels(16)
            self._mixer_listo = True
            return True
        except Exception:
            self._mixer_listo = False
            return False
    @property
    def radio_audicion(self) -> float:
        """Radio espacial alrededor de cada nodo donde el audio o MIDI empieza a sonar."""
        return max(0.28, min(0.65, self.radio_captura * 2.2))

    def adaptar_reticula_a_paciente(self, cinematica):
        """Escala los límites activos de la retícula según el rango calibrado del paciente."""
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

        for obj in self.objetivos:
            obj["x"] = max(-self.limite_x, min(self.limite_x, obj["x"]))
            obj["y"] = max(-self.limite_y, min(self.limite_y, obj["y"]))

    def agregar_objetivo(
        self, x: float | None = None, y: float | None = None, ruta_audio: str | None = None
    ) -> tuple[bool, str]:
        """Añade un nuevo punto sonoro fijo dentro del área accesible (máx. `MAX_OBJETIVOS`)."""
        if len(self.objetivos) >= self.MAX_OBJETIVOS:
            return False, f"Límite máximo alcanzado ({self.MAX_OBJETIVOS} puntos sonoros)."

        if x is None or y is None:
            x, y = self._coordenada_aleatoria_libre()
        else:
            x = max(-self.limite_x, min(self.limite_x, x))
            y = max(-self.limite_y, min(self.limite_y, y))

        sonido_pg = None
        nombre = f"Tono MIDI #{self._siguiente_id}"

        if ruta_audio:
            if not os.path.isfile(ruta_audio):
                return False, "Archivo no encontrado."
            if not self._asegurar_mixer():
                return False, "Instala 'pygame' para reproducir archivos de audio."
            try:
                sonido_pg = pygame.mixer.Sound(ruta_audio)
                nombre = os.path.basename(ruta_audio)
            except Exception as err:
                return False, f"Error al cargar audio: {err}"

        color_nodo = self.PALETA_NODOS[(self._siguiente_id - 1) % len(self.PALETA_NODOS)]
        nota_base = 60 + self.PENTATONICA[(self._siguiente_id - 1) % len(self.PENTATONICA)]

        nuevo_id = self._siguiente_id
        self.objetivos.append({
            "id": nuevo_id,
            "x": x,
            "y": y,
            "nombre": nombre,
            "ruta_audio": ruta_audio,
            "sonido": sonido_pg,
            "canal": None,
            "volumen_actual": 0.0,
            "descubierto": False,
            "capturas": 0,
            "color": color_nodo,
            "nota_midi": nota_base,
        })
        self.id_seleccionado = nuevo_id
        self._siguiente_id += 1
        return True, f"Añadido: {nombre}"

    def eliminar_objetivo(self, id_objetivo: int):
        """Detiene el audio de un nodo concreto y lo elimina del espacio."""
        restantes = []
        for obj in self.objetivos:
            if obj["id"] == id_objetivo:
                self._detener_canal_objetivo(obj)
            else:
                restantes.append(obj)
        self.objetivos = restantes
        if self.id_seleccionado == id_objetivo:
            self.id_seleccionado = self.objetivos[-1]["id"] if self.objetivos else None

    def limpiar_todos_objetivos(self):
        """Detiene todos los audios y vacía la retícula."""
        self.detener_todos_audios()
        self.objetivos.clear()
        self.id_seleccionado = None
        self._siguiente_id = 1

    def gestionar_clic_lienzo(self, x_norm: float, y_norm: float):
        """
        Gestiona el clic del musicoterapeuta en el radar sin crear nodos accidentales:
        - Si hace clic encima de un nodo existente, lo selecciona.
        - Si hace clic en cualquier otra zona, mueve allí el nodo seleccionado.
        """
        if not self.objetivos:
            return

        x = max(-self.limite_x, min(self.limite_x, x_norm))
        y = max(-self.limite_y, min(self.limite_y, y_norm))

        radio_sel = max(0.11, self.radio_captura * 0.85)
        for obj in self.objetivos:
            if math.hypot(obj["x"] - x, obj["y"] - y) <= radio_sel:
                self.id_seleccionado = obj["id"]
                return

        objetivo_mover = next(
            (o for o in self.objetivos if o["id"] == self.id_seleccionado),
            self.objetivos[-1],
        )
        self.id_seleccionado = objetivo_mover["id"]
        objetivo_mover["x"] = x
        objetivo_mover["y"] = y

    def _coordenada_aleatoria_libre(self) -> tuple[float, float]:
        """Busca una coordenada aleatoria separada al menos `0.32` de los nodos actuales."""
        for _ in range(15):
            nx = random.uniform(-self.limite_x, self.limite_x) if self.limite_x > 0 else 0.0
            ny = random.uniform(-self.limite_y, self.limite_y) if self.limite_y > 0 else 0.0
            if all(math.hypot(nx - o["x"], ny - o["y"]) >= 0.32 for o in self.objetivos):
                return nx, ny
        nx = random.uniform(-self.limite_x, self.limite_x) if self.limite_x > 0 else 0.0
        ny = random.uniform(-self.limite_y, self.limite_y) if self.limite_y > 0 else 0.0
        return nx, ny
    def evaluar_espacio(self, cursor_x: float, cursor_y: float, busqueda_activa: bool) -> dict:
        """
        Evalúa la posición de la muñeca frente a TODOS los objetivos sembrados:
        - Silencio absoluto si no hay objetivos o si `dist >= radio_audicion`.
        - Entrada suave al cruzar `radio_audicion` hasta volumen 1.0 dentro de `radio_captura`.
        """
        if not self.objetivos:
            return {
                "objetivo_cercano": None,
                "distancia": 999.0,
                "proximidad": 0.0,
                "en_diana": False,
                "en_zona_audicion": False,
                "intervalo_pulso_s": 1.1,
                "rgb": (56, 189, 248),
                "color_hex": "#38BDF8",
                "nota_midi": 60,
            }

        r_aud = self.radio_audicion
        r_cap = self.radio_captura
        dist_global = max(0.35, math.hypot(max(0.2, self.limite_x * 2), max(0.2, self.limite_y * 2)))

        mejor_obj = None
        mejor_dist = 999.0

        for obj in self.objetivos:
            dx = (cursor_x - obj["x"]) if self.modo_espacio != "1D_VERTICAL" else 0.0
            dy = (cursor_y - obj["y"]) if self.modo_espacio != "1D_HORIZONTAL" else 0.0
            dist = math.hypot(dx, dy)

            if dist >= r_aud:
                ganancia_local = 0.0
            elif dist <= r_cap:
                ganancia_local = 1.0
            else:
                tramo = (r_aud - dist) / max(0.05, r_aud - r_cap)
                ganancia_local = max(0.0, min(1.0, tramo ** 1.6))

            self._modular_audio_objetivo(obj, busqueda_activa, ganancia_local)

            if dist < mejor_dist:
                mejor_dist = dist
                mejor_obj = obj

        proximidad = max(0.0, min(1.0, 1.0 - (mejor_dist / dist_global)))
        en_diana = mejor_dist <= r_cap
        en_zona_audicion = mejor_dist < r_aud
        intervalo_pulso_s = max(0.14, 1.10 - (proximidad ** 1.3) * 0.96)

        if not en_zona_audicion:
            rgb = (56, 189, 248)
            color_hex = "#38BDF8"
        elif not en_diana:
            rgb = (251, 191, 36)
            color_hex = "#FBBF24"
        else:
            rgb = (52, 211, 153)
            color_hex = "#34D399"

        idx_nota = min(len(self.PENTATONICA) - 1, int(proximidad * len(self.PENTATONICA)))
        nota_midi = 60 + self.PENTATONICA[idx_nota]

        return {
            "objetivo_cercano": mejor_obj,
            "distancia": mejor_dist,
            "proximidad": proximidad,
            "en_diana": en_diana,
            "en_zona_audicion": en_zona_audicion,
            "intervalo_pulso_s": intervalo_pulso_s,
            "rgb": rgb,
            "color_hex": color_hex,
            "nota_midi": nota_midi,
        }

    def _modular_audio_objetivo(self, obj: dict, activo: bool, ganancia_objetivo: float):
        """Controla la aparición y el desvanecimiento (`fade-in` / `fade-out`) de un nodo de audio."""
        sonido = obj.get("sonido")
        if sonido is None or not PYGAME_DISPONIBLE:
            return

        if not activo or ganancia_objetivo <= 0.0:
            vol_prev = obj.get("volumen_actual", 0.0)
            if vol_prev > 0.03 and obj.get("canal") is not None:
                nuevo_vol = vol_prev * 0.65
                obj["volumen_actual"] = nuevo_vol
                obj["canal"].set_volume(nuevo_vol)
            else:
                self._detener_canal_objetivo(obj)
            return

        vol_suavizado = obj.get("volumen_actual", 0.0) * 0.55 + ganancia_objetivo * 0.45
        obj["volumen_actual"] = vol_suavizado

        canal = obj.get("canal")
        if canal is None or not canal.get_busy():
            canal = sonido.play(loops=-1)
            obj["canal"] = canal
        if canal is not None:
            canal.set_volume(vol_suavizado)

    def _detener_canal_objetivo(self, obj: dict):
        """Silencia y libera el canal de audio de un objetivo."""
        canal = obj.get("canal")
        if canal is not None:
            try:
                canal.stop()
            except Exception:
                pass
        obj["canal"] = None
        obj["volumen_actual"] = 0.0

    def detener_todos_audios(self):
        """Detiene inmediatamente la reproducción de todos los objetivos cargados."""
        for obj in self.objetivos:
            self._detener_canal_objetivo(obj)

    def registrar_descubrimiento(self, obj: dict):
        """Marca un objetivo como descubierto sin moverlo ni eliminarlo del espacio."""
        if obj is None:
            return
        if not obj["descubierto"]:
            obj["descubierto"] = True
            self.objetivos_encontrados += 1
        obj["capturas"] += 1

        if self.midi and self.midi.conectado:
            self.midi.tocar_notas((60, 64, 67, 72), velocidad=110, duracion=0.40)

    def emitir_pulso_detector(self, obj_cercano: dict | None, nota_midi: int, proximidad: float):
        """
        Emite un pulso MIDI breve ÚNICAMENTE cuando:
        1. Existe un nodo cercano (`obj_cercano is not None`) que es de tipo MIDI (`sonido is None`).
        2. El cursor está dentro de su halo de audición (`distancia < radio_audicion`).
        """
        if obj_cercano is None or obj_cercano.get("sonido") is not None:
            return
        if self.midi and self.midi.conectado:
            vel = int(45 + proximidad * 80)
            self.midi.tocar_notas((nota_midi,), velocidad=vel, duracion=0.09)
