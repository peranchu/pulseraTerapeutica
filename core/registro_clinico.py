"""
core/registro_clinico.py
------------------------
Módulo de registro clínico automático, cálculo de biomarcadores cinemáticos
y exportación de informes terapéuticos (`RegistradorClinico`).

Almacena los historiales de sesiones por paciente en archivos JSON dentro del
directorio persistente del usuario (`DIR_DATOS_USUARIO / "historial_clinico"`),
garantizando compatibilidad total cuando la aplicación se distribuye como `.exe`.
"""

import csv
import json
import math
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from config import DIR_DATOS_USUARIO

#: Subdirectorio persistente donde se guardan los historiales clínicos por paciente.
CARPETA_HISTORIAL: Path = DIR_DATOS_USUARIO / "historial_clinico"


class RegistradorClinico:
    """
    Acumula telemetría angular durante cada actividad terapéutica y calcula
    indicadores objetivos de evolución motora al finalizar el ejercicio.
    """

    def __init__(self):
        """Inicializa el registrador en estado inactivo."""
        self.sesion_activa: bool = False
        self._datos_sesion: dict | None = None
        self._t_inicio: float = 0.0
        self._t_ultima_muestra: float = 0.0

        # Extremos articulares reales alcanzados (en grados respecto a postura tarada)
        self._max_arriba: float = 0.0
        self._max_abajo: float = 0.0
        self._max_derecha: float = 0.0
        self._max_izquierda: float = 0.0

        # Acumuladores para tiempo activo, velocidad angular y fluidez (jerk)
        self._muestras_totales: int = 0
        self._muestras_activas: int = 0
        self._suma_velocidades: float = 0.0
        self._suma_sacudidas: float = 0.0
        self._prev_pitch: float | None = None
        self._prev_roll: float | None = None
        self._prev_vel: float | None = None

    @staticmethod
    def _asegurar_directorio():
        """Crea la carpeta `historial_clinico/` si todavía no existe."""
        CARPETA_HISTORIAL.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _sanitizar_nombre(nombre: str) -> str:
        """Convierte el nombre del paciente en un identificador de archivo seguro."""
        limpio = re.sub(r'[\\/*?:"<>|]', "", (nombre or "").strip())
        return limpio or "Sin perfil"

    @classmethod
    def _ruta_historial(cls, paciente: str) -> Path:
        """Devuelve la ruta al archivo JSON de historial del paciente indicado."""
        cls._asegurar_directorio()
        return CARPETA_HISTORIAL / f"{cls._sanitizar_nombre(paciente)}.json"

    def iniciar_sesion(self, paciente: str, id_actividad: str, titulo_actividad: str, cinematica):
        """
        Comienza el registro de una nueva sesión terapéutica. Si había una sesión previa
        sin cerrar, la guarda antes de abrir la nueva.
        """
        if self.sesion_activa:
            self.finalizar_y_guardar()

        ahora = time.monotonic()
        self.sesion_activa = True
        self._t_inicio = ahora
        self._t_ultima_muestra = ahora

        self._max_arriba = 0.0
        self._max_abajo = 0.0
        self._max_derecha = 0.0
        self._max_izquierda = 0.0

        self._muestras_totales = 0
        self._muestras_activas = 0
        self._suma_velocidades = 0.0
        self._suma_sacudidas = 0.0
        self._prev_pitch = None
        self._prev_roll = None
        self._prev_vel = None

        self._datos_sesion = {
            "id_sesion": uuid.uuid4().hex[:10],
            "paciente": self._sanitizar_nombre(paciente),
            "fecha_hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "id_actividad": id_actividad,
            "actividad": titulo_actividad,
            "modo_ejes": getattr(cinematica, "modo_ejes", "2D"),
            "notas": "",
        }
        
    def registrar_muestra(self, cinematica):
        """
        Procesa una muestra instantánea (~50 Hz) de `cinematica` para actualizar
        los máximos articulares, la velocidad angular y el índice de fluidez motora.
        """
        if not self.sesion_activa or self._datos_sesion is None:
            return

        ahora = time.monotonic()
        dt = max(ahora - self._t_ultima_muestra, 1e-3)
        self._t_ultima_muestra = ahora

        pitch = float(getattr(cinematica, "grados_vertical", 0.0))
        roll = float(getattr(cinematica, "grados_horizontal", 0.0))
        norm_x = float(getattr(cinematica, "horizontal_norm", 0.0))
        norm_y = float(getattr(cinematica, "vertical_norm", 0.0))

        # Actualizar extremos articulares en grados
        if pitch > self._max_arriba:
            self._max_arriba = pitch
        if pitch < self._max_abajo:
            self._max_abajo = pitch
        if roll > self._max_derecha:
            self._max_derecha = roll
        if roll < self._max_izquierda:
            self._max_izquierda = roll

        self._muestras_totales += 1
        if math.hypot(norm_x, norm_y) > 0.02:
            self._muestras_activas += 1

        if self._prev_pitch is not None and self._prev_roll is not None:
            dist_deg = math.hypot(pitch - self._prev_pitch, roll - self._prev_roll)
            vel = dist_deg / dt
            self._suma_velocidades += vel
            if self._prev_vel is not None:
                acel = abs(vel - self._prev_vel) / dt
                self._suma_sacudidas += acel
            self._prev_vel = vel

        self._prev_pitch = pitch
        self._prev_roll = roll


    def finalizar_y_guardar(self) -> dict | None:
        """
        Cierra la sesión en curso, calcula los indicadores clínicos finales y los
        persiste en el JSON del paciente (descartando sesiones accidentales < 3 s).
        """
        if not self.sesion_activa or self._datos_sesion is None:
            return None

        duracion = round(time.monotonic() - self._t_inicio, 1)
        self.sesion_activa = False

        if duracion < 3.0 or self._muestras_totales < 10:
            self._datos_sesion = None
            return None

        amp_v = round(self._max_arriba - self._max_abajo, 1)
        amp_h = round(self._max_derecha - self._max_izquierda, 1)
        pct_activo = round((self._muestras_activas / max(self._muestras_totales, 1)) * 100.0, 1)

        n_vel = max(self._muestras_totales - 1, 1)
        vel_media = round(self._suma_velocidades / n_vel, 1)

        # Fluidez normalizada (0-100 %): penaliza cambios bruscos de aceleración angular
        sacudida_media = self._suma_sacudidas / max(self._muestras_totales - 2, 1)
        fluidez = round(max(0.0, min(100.0, 100.0 / (1.0 + sacudida_media / 450.0))), 1)

        registro = {
            **self._datos_sesion,
            "duracion_s": duracion,
            "max_arriba_deg": round(self._max_arriba, 1),
            "max_abajo_deg": round(self._max_abajo, 1),
            "amplitud_vertical_deg": amp_v,
            "max_izquierda_deg": round(self._max_izquierda, 1),
            "max_derecha_deg": round(self._max_derecha, 1),
            "amplitud_horizontal_deg": amp_h,
            "pct_tiempo_activo": pct_activo,
            "velocidad_media_deg_s": vel_media,
            "fluidez_pct": fluidez,
        }

        paciente = registro["paciente"]
        sesiones = self.cargar_sesiones(paciente)
        sesiones.append(registro)
        self._guardar_sesiones(paciente, sesiones)
        self._datos_sesion = None
        return registro

    @classmethod
    def listar_pacientes_con_historial(cls) -> list[str]:
        """Devuelve los nombres de pacientes que tienen al menos un archivo de historial."""
        cls._asegurar_directorio()
        return sorted(p.stem for p in CARPETA_HISTORIAL.glob("*.json"))

    @classmethod
    def cargar_sesiones(cls, paciente: str) -> list[dict]:
        """Carga y devuelve la lista cronológica de sesiones guardadas para `paciente`."""
        ruta = cls._ruta_historial(paciente)
        if not ruta.exists():
            return []
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                datos = json.load(f)
            return datos if isinstance(datos, list) else []
        except Exception:
            return []

    @classmethod
    def _guardar_sesiones(cls, paciente: str, sesiones: list[dict]):
        """Escribe la lista completa de sesiones en el archivo JSON del paciente."""
        ruta = cls._ruta_historial(paciente)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(sesiones, f, indent=2, ensure_ascii=False)

    @classmethod
    def actualizar_nota_sesion(cls, paciente: str, id_sesion: str, nueva_nota: str) -> bool:
        """Actualiza el campo `notas` de una sesión concreta identificada por `id_sesion`."""
        sesiones = cls.cargar_sesiones(paciente)
        for s in sesiones:
            if s.get("id_sesion") == id_sesion:
                s["notas"] = nueva_nota.strip()
                cls._guardar_sesiones(paciente, sesiones)
                return True
        return False

    @classmethod
    def eliminar_sesion(cls, paciente: str, id_sesion: str) -> bool:
        """Elimina una sesión del historial del paciente por su `id_sesion`."""
        sesiones = cls.cargar_sesiones(paciente)
        filtradas = [s for s in sesiones if s.get("id_sesion") != id_sesion]
        if len(filtradas) != len(sesiones):
            cls._guardar_sesiones(paciente, filtradas)
            return True
        return False

    @classmethod
    def eliminar_historial_paciente(cls, paciente: str) -> bool:
        """Elimina por completo el archivo JSON de historial clínico de un paciente."""
        ruta = cls._ruta_historial(paciente)
        if ruta.exists():
            try:
                ruta.unlink()
                return True
            except Exception:
                return False
        return False

    @staticmethod
    def calcular_evolucion(sesiones: list[dict]) -> dict:
        """
        Calcula métricas agregadas y variaciones (deltas) entre la última sesión
        y la inmediatamente anterior para alimentar las tarjetas KPI de la interfaz.
        """
        total = len(sesiones)
        if total == 0:
            return {
                "total_sesiones": 0,
                "tiempo_total_min": 0.0,
                "ultima_amplitud_2d": 0.0,
                "delta_amplitud_2d": 0.0,
                "ultima_fluidez": 0.0,
                "delta_fluidez": 0.0,
                "ultimo_pct_activo": 0.0,
                "delta_pct_activo": 0.0,
            }

        tiempo_min = round(sum(float(s.get("duracion_s", 0.0)) for s in sesiones) / 60.0, 1)
        ult = sesiones[-1]
        amp_ult = round(
            float(ult.get("amplitud_vertical_deg", 0.0)) + float(ult.get("amplitud_horizontal_deg", 0.0)),
            1,
        )
        flu_ult = round(float(ult.get("fluidez_pct", 0.0)), 1)
        act_ult = round(float(ult.get("pct_tiempo_activo", 0.0)), 1)

        if total >= 2:
            prev = sesiones[-2]
            amp_prev = float(prev.get("amplitud_vertical_deg", 0.0)) + float(prev.get("amplitud_horizontal_deg", 0.0))
            delta_amp = round(amp_ult - amp_prev, 1)
            delta_flu = round(flu_ult - float(prev.get("fluidez_pct", 0.0)), 1)
            delta_act = round(act_ult - float(prev.get("pct_tiempo_activo", 0.0)), 1)
        else:
            delta_amp = delta_flu = delta_act = 0.0

        return {
            "total_sesiones": total,
            "tiempo_total_min": tiempo_min,
            "ultima_amplitud_2d": amp_ult,
            "delta_amplitud_2d": delta_amp,
            "ultima_fluidez": flu_ult,
            "delta_fluidez": delta_flu,
            "ultimo_pct_activo": act_ult,
            "delta_pct_activo": delta_act,
        }

    @staticmethod
    def exportar_csv(sesiones: list[dict], ruta_destino: str) -> tuple[bool, str]:
        """Exporta la lista de sesiones a un archivo CSV con separador `;` y BOM UTF-8 para Excel."""
        if not sesiones:
            return False, "No hay sesiones para exportar."

        columnas = [
            "fecha_hora", "paciente", "actividad", "modo_ejes",
            "duracion_s", "amplitud_vertical_deg", "max_abajo_deg", "max_arriba_deg",
            "amplitud_horizontal_deg", "max_izquierda_deg", "max_derecha_deg",
            "pct_tiempo_activo", "velocidad_media_deg_s", "fluidez_pct", "notas",
        ]
        try:
            with open(ruta_destino, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=columnas, delimiter=";", extrasaction="ignore")
                writer.writeheader()
                writer.writerows(sesiones)
            return True, f"CSV exportado ({len(sesiones)} sesiones)."
        except Exception as err:
            return False, f"Error al exportar CSV: {err}"

    @classmethod
    def exportar_json(cls, paciente: str, sesiones: list[dict], ruta_destino: str) -> tuple[bool, str]:
        """Exporta el resumen evolutivo y el detalle completo de sesiones a un archivo JSON."""
        if not sesiones:
            return False, "No hay sesiones para exportar."

        informe = {
            "paciente": paciente,
            "fecha_exportacion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "resumen_evolucion": cls.calcular_evolucion(sesiones),
            "sesiones": sesiones,
        }
        try:
            with open(ruta_destino, "w", encoding="utf-8") as f:
                json.dump(informe, f, indent=2, ensure_ascii=False)
            return True, f"JSON exportado ({len(sesiones)} sesiones)."
        except Exception as err:
            return False, f"Error al exportar JSON: {err}"
