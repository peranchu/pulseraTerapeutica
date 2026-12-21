"""
Motor Espacial Multi-Objetivo y Paisaje Sonoro (ui/actividades/radar_sonoro/radar_motor.py).

Gestiona hasta `MAX_OBJETIVOS` (6) puntos sonoros persistentes en el espacio calibrado:
- Cada objetivo puede contener un archivo de audio (`.wav`, `.mp3`, `.ogg`) con mezcla
  espacial (`fade-in` / `fade-out` por proximidad) o un preset MIDI configurable (nota o acorde).
- Control de volumen maestro (`volumen_maestro` de 0.0 a 1.0 y `silenciado`) que regula en
  tiempo real tanto los canales de audio grabados como la velocidad de las notas MIDI.
- Tres zonas concéntricas simétricas (ida y vuelta) para sincronizar LED y motor LRA:
    1. Exterior (`dist >= radio_audicion`): Verde puro `(0, 220, 40)`, cadencia lenta.
    2. Halo (`radio_captura < dist < radio_audicion`): Naranja `(255, 110, 0)`, aceleración progresiva.
    3. Diana (`dist <= radio_captura`): Verde puro `(0, 220, 40)`, cadencia máxima.
- Exportación e importación de paisajes sonoros completos en formato JSON.
"""

import json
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
    """Motor de cálculo espacial adaptativo multi-objetivo con mezcla de audio y presets MIDI."""

    MAX_OBJETIVOS = 6
    PALETA_NODOS = ("#38BDF8", "#FBBF24", "#A78BFA", "#F472B6", "#34D399", "#FB923C")
    PENTATONICA = (0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24)

    PRESETS_MIDI = {
        "C4": ("Do4 (261 Hz)", (60,)),
        "D4": ("Re4 (293 Hz)", (62,)),
        "E4": ("Mi4 (329 Hz)", (64,)),
        "G4": ("Sol4 (392 Hz)", (67,)),
        "A4": ("La4 (440 Hz)", (69,)),
        "C5": ("Do5 Agudo (523 Hz)", (72,)),
        "G3": ("Sol3 Grave (196 Hz)", (55,)),
        "MAJ_C": ("Acorde Do Mayor", (60, 64, 67)),
        "MIN_A": ("Acorde La Menor", (57, 60, 64)),
        "MAJ_F": ("Acorde Fa Mayor", (53, 57, 60)),
        "MAJ_G": ("Acorde Sol Mayor", (55, 59, 62)),
    }

    def __init__(self, midi=None):
        """Inicializa el motor multi-objetivo con un primer nodo sonoro por defecto."""
        self.midi = midi
        self.modo_espacio = "2D"
        self.limite_x = 0.85
        self.limite_y = 0.85
        self.factor_amplitud = 0.85
        self.radio_captura = 0.16

        self.volumen_maestro = 0.85
        self.silenciado = False

        self.objetivos: list[dict] = []
        self.id_seleccionado: int | None = None
        self.objetivos_encontrados = 0
        self._siguiente_id = 1
        self._mixer_listo = False

        self.agregar_objetivo(x=0.0, y=0.45, preset_midi="C4")

    @property
    def factor_volumen_efectivo(self) -> float:
        """Devuelve el multiplicador real de volumen (0.0 si está silenciado)."""
        if self.silenciado:
            return 0.0
        return max(0.0, min(1.0, self.volumen_maestro))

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
        """Radio espacial del halo exterior donde empieza la zona naranja y la aceleración."""
        return max(0.28, min(0.65, self.radio_captura * 2.2))

    def adaptar_reticula_a_paciente(self, cinematica):
        """Escala los límites activos de la retícula según el rango articular calibrado del paciente."""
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
        self,
        x: float | None = None,
        y: float | None = None,
        ruta_audio: str | None = None,
        preset_midi: str = "C4",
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
        etiqueta_midi, notas_midi = self.PRESETS_MIDI.get(preset_midi, ("Do4 (261 Hz)", (60,)))
        nombre = etiqueta_midi.split(" (")[0]

        if ruta_audio:
            if not os.path.isfile(ruta_audio):
                return False, f"Archivo no encontrado: {ruta_audio}"
            if not self._asegurar_mixer():
                return False, "Instala 'pygame' para reproducir archivos de audio."
            try:
                sonido_pg = pygame.mixer.Sound(ruta_audio)
                nombre = os.path.basename(ruta_audio)
            except Exception as err:
                return False, f"Error al cargar audio: {err}"

        color_nodo = self.PALETA_NODOS[(self._siguiente_id - 1) % len(self.PALETA_NODOS)]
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
            "preset_midi": preset_midi,
            "notas_midi": notas_midi,
        })
        self.id_seleccionado = nuevo_id
        self._siguiente_id += 1
        return True, f"Añadido: {nombre}"

    def actualizar_preset_midi_nodo(self, id_objetivo: int, preset_midi: str) -> bool:
        """Cambia la nota o acorde MIDI de un nodo existente si no es un archivo grabado."""
        if preset_midi not in self.PRESETS_MIDI:
            return False
        etiqueta_midi, notas_midi = self.PRESETS_MIDI[preset_midi]
        for obj in self.objetivos:
            if obj["id"] == id_objetivo and obj.get("sonido") is None:
                obj["preset_midi"] = preset_midi
                obj["notas_midi"] = notas_midi
                obj["nombre"] = etiqueta_midi.split(" (")[0]
                return True
        return False

    def reiniciar_descubiertos(self):
        """Pone a cero el estado `descubierto` de todos los nodos sin moverlos ni borrarlos."""
        for obj in self.objetivos:
            obj["descubierto"] = False
            obj["capturas"] = 0
        self.objetivos_encontrados = 0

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
        """Selecciona un nodo existente si se pulsa sobre él, o mueve el nodo seleccionado."""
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

    def guardar_escena_json(self, ruta_json: str, tiempo_captura_s: float = 0.65) -> tuple[bool, str]:
        """Guarda el paisaje sonoro actual (nodos, coordenadas, MIDI/audios y parámetros) en JSON."""
        datos = {
            "version": 1,
            "modo_espacio": self.modo_espacio,
            "factor_amplitud": self.factor_amplitud,
            "radio_captura": self.radio_captura,
            "tiempo_captura_s": tiempo_captura_s,
            "objetivos": [
                {
                    "x": round(obj["x"], 4),
                    "y": round(obj["y"], 4),
                    "ruta_audio": obj.get("ruta_audio"),
                    "preset_midi": obj.get("preset_midi", "C4"),
                }
                for obj in self.objetivos
            ],
        }
        try:
            with open(ruta_json, "w", encoding="utf-8") as archivo:
                json.dump(datos, archivo, indent=2, ensure_ascii=False)
            return True, f"Escena guardada ({len(self.objetivos)} nodos)."
        except Exception as err:
            return False, f"Error al guardar escena: {err}"

    def cargar_escena_json(self, ruta_json: str) -> tuple[bool, str, float]:
        """Carga un paisaje sonoro desde un archivo JSON y devuelve `(ok, mensaje, tiempo_captura_s)`."""
        try:
            with open(ruta_json, "r", encoding="utf-8") as archivo:
                datos = json.load(archivo)
        except Exception as err:
            return False, f"No se pudo leer el archivo JSON: {err}", 0.65

        self.limpiar_todos_objetivos()
        self.objetivos_encontrados = 0

        modo = datos.get("modo_espacio", "2D")
        if modo in ("2D", "1D_VERTICAL", "1D_HORIZONTAL"):
            self.modo_espacio = modo
        self.factor_amplitud = max(0.50, min(1.20, float(datos.get("factor_amplitud", 0.85))))
        self.radio_captura = max(0.08, min(0.32, float(datos.get("radio_captura", 0.16))))
        tiempo_cap = max(0.0, min(2.5, float(datos.get("tiempo_captura_s", 0.65))))

        avisos = []
        for item in datos.get("objetivos", [])[: self.MAX_OBJETIVOS]:
            ok, msg = self.agregar_objetivo(
                x=float(item.get("x", 0.0)),
                y=float(item.get("y", 0.0)),
                ruta_audio=item.get("ruta_audio"),
                preset_midi=item.get("preset_midi", "C4"),
            )
            if not ok:
                avisos.append(msg)

        resumen = f"Cargados {len(self.objetivos)} nodos."
        if avisos:
            resumen += " (" + "; ".join(avisos) + ")"
        return True, resumen, tiempo_cap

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
        Evalúa la posición de la muñeca frente a todos los objetivos sembrados.

        Zonas concéntricas simétricas (ida y vuelta) para parpadeo sincronizado motor + LED:
          - Zona 0 (fuera de ambos círculos): Verde `(0, 220, 40)`, cadencia lenta (`1.15 s -> 0.75 s`).
          - Zona 1 (entre círculo exterior e interior): Naranja `(255, 110, 0)`, aceleración (`0.65 s -> 0.22 s`).
          - Zona 2 (dentro del círculo interior / diana): Verde `(0, 220, 40)`, cadencia rápida (`0.18 s`).
        """
        if not self.objetivos:
            return {
                "objetivo_cercano": None,
                "distancia": 999.0,
                "proximidad": 0.0,
                "zona_idx": 0,
                "en_diana": False,
                "en_zona_audicion": False,
                "ganancia_cercana": 0.0,
                "intervalo_pulso_s": 1.15,
                "rgb": (0, 220, 40),
                "color_hex": "#34D399",
            }

        r_aud = self.radio_audicion
        r_cap = self.radio_captura
        vol_master = self.factor_volumen_efectivo
        dist_global = max(0.35, math.hypot(max(0.2, self.limite_x * 2), max(0.2, self.limite_y * 2)))

        mejor_obj = None
        mejor_dist = 999.0
        mejor_ganancia = 0.0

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

            self._modular_audio_objetivo(obj, busqueda_activa, ganancia_local * vol_master)

            if dist < mejor_dist:
                mejor_dist = dist
                mejor_obj = obj
                mejor_ganancia = ganancia_local

        proximidad = max(0.0, min(1.0, 1.0 - (mejor_dist / dist_global)))
        en_diana = mejor_dist <= r_cap
        en_zona_audicion = mejor_dist < r_aud

        if not en_zona_audicion:
            # Fuera de los dos círculos: VERDE, cadencia lenta (1.15 s -> 0.75 s)
            progreso_ext = max(
                0.0, min(1.0, 1.0 - ((mejor_dist - r_aud) / max(0.2, dist_global - r_aud)))
            )
            zona_idx = 0
            intervalo_pulso_s = 1.15 - (progreso_ext * 0.40)
            rgb = (0, 220, 40)
            color_hex = "#34D399"
        elif not en_diana:
            # Entre el círculo exterior y el interior: NARANJA, aceleración nítida (0.65 s -> 0.22 s)
            progreso_halo = max(0.0, min(1.0, (r_aud - mejor_dist) / max(0.05, r_aud - r_cap)))
            zona_idx = 1
            intervalo_pulso_s = 0.65 - (progreso_halo ** 1.1) * 0.43
            rgb = (255, 110, 0)
            color_hex = "#FB923C"
        else:
            # Dentro del círculo interior (diana): VERDE, cadencia rápida (0.18 s)
            zona_idx = 2
            intervalo_pulso_s = 0.18
            rgb = (0, 220, 40)
            color_hex = "#34D399"

        return {
            "objetivo_cercano": mejor_obj,
            "distancia": mejor_dist,
            "proximidad": proximidad,
            "zona_idx": zona_idx,
            "en_diana": en_diana,
            "en_zona_audicion": en_zona_audicion,
            "ganancia_cercana": mejor_ganancia,
            "intervalo_pulso_s": intervalo_pulso_s,
            "rgb": rgb,
            "color_hex": color_hex,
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
        """Marca un objetivo como descubierto incrementando el contador de capturas."""
        if obj is None:
            return
        if not obj["descubierto"]:
            obj["descubierto"] = True
            self.objetivos_encontrados += 1
        obj["capturas"] += 1

    def emitir_pulso_detector(self, obj_cercano: dict | None, ganancia_local: float):
        """Emite la nota o acorde MIDI configurado en el nodo cercano dentro del halo."""
        vol_master = self.factor_volumen_efectivo
        if vol_master <= 0.0 or obj_cercano is None or obj_cercano.get("sonido") is not None:
            return
        if self.midi and self.midi.conectado:
            notas = obj_cercano.get("notas_midi", (60,))
            vel_base = 35 + max(0.0, min(1.0, ganancia_local)) * 85
            vel = max(1, min(127, int(vel_base * vol_master)))
            dur = 0.14 if len(notas) > 1 else 0.10
            self.midi.tocar_notas(notas, velocidad=vel, duracion=dur)
