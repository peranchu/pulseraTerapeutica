"""
Motor de Registro Clínico y Seguimiento de Sesión (core/registro_clinico.py).

Registra de forma automática y no intrusiva la telemetría cinemática y los hitos
terapéuticos durante cualquier ejercicio de 'Pulsera Musicoterapia', calculando
métricas objetivas de evolución por paciente:
- Duración efectiva de la sesión y porcentaje de tiempo en movimiento activo.
- Amplitud articular máxima alcanzada en cada eje (grados reales arriba, abajo,
  izquierda y derecha respecto a la postura tarada).
- Velocidad angular media (°/s) e índice de fluidez / suavidad motora (0-100 %),
  derivado de la variación de aceleración angular (jerk) para evaluar control motor.
- Persistencia estructurada en JSON por paciente (`historial_clinico/<paciente>.json`)
  y exportación directa a CSV (compatible con Excel) o JSON.
"""

import csv
import json
import math
import os
import time
from datetime import datetime

CARPETA_HISTORIAL = "historial_clinico"


class RegistradorClinico:
    """
    Acumulador en tiempo real de métricas clínicas durante una sesión de actividad
    y gestor de persistencia / exportación del historial del paciente.
    """

    DURACION_MINIMA_GUARDADO_S = 3.0

    def __init__(self):
        """Inicializa el registrador en estado inactivo."""
        self.sesion_activa = False
        self.paciente = "Sin perfil"
        self.id_actividad = ""
        self.titulo_actividad = ""
        self.muneca = "DERECHA"
        self.modo_ejes = "2D"

        self._inicio_mono = 0.0
        self._inicio_iso = ""
        self._ultimo_t = 0.0

        self._muestras_totales = 0
        self._tiempo_activo_s = 0.0

        # Extremos articulares reales alcanzados en grados
        self._max_arriba = 0.0
        self._max_abajo = 0.0
        self._max_derecha = 0.0
        self._max_izquierda = 0.0

        # Variables para cálculo de velocidad angular e índice de fluidez
        self._prev_gv = 0.0
        self._prev_gh = 0.0
        self._prev_vel = 0.0
        self._suma_vel = 0.0
        self._suma_jerk = 0.0
        self._muestras_dinamicas = 0

        # Hitos registrados durante la sesión (ej. objetivos descubiertos)
        self.eventos: list[dict] = []

    def iniciar_sesion(self, paciente: str, id_actividad: str, titulo_actividad: str, cinematica):
        """
        Abre una nueva sesión de registro clínico para el paciente y actividad indicados.
        Si había una sesión previa abierta, la guarda antes de iniciar la nueva.
        """
        if self.sesion_activa:
            self.finalizar_y_guardar()

        self.paciente = (paciente or "").strip() or "Sin perfil"
        self.id_actividad = id_actividad
        self.titulo_actividad = titulo_actividad
        self.muneca = str(getattr(cinematica, "muneca", "DERECHA"))
        self.modo_ejes = str(getattr(cinematica, "modo_ejes", "2D"))

        ahora_mono = time.monotonic()
        self._inicio_mono = ahora_mono
        self._ultimo_t = ahora_mono
        self._inicio_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        self._muestras_totales = 0
        self._tiempo_activo_s = 0.0

        self._max_arriba = 0.0
        self._max_abajo = 0.0
        self._max_derecha = 0.0
        self._max_izquierda = 0.0

        self._prev_gv = float(getattr(cinematica, "grados_vertical", 0.0))
        self._prev_gh = float(getattr(cinematica, "grados_horizontal", 0.0))
        self._prev_vel = 0.0
        self._suma_vel = 0.0
        self._suma_jerk = 0.0
        self._muestras_dinamicas = 0

        self.eventos = []
        self.sesion_activa = True

    def registrar_muestra(self, cinematica):
        """
        Incorpora una muestra cinemática (~30-50 Hz) al cálculo acumulado de la sesión.
        """
        if not self.sesion_activa:
            return

        ahora = time.monotonic()
        dt = max(0.005, min(0.25, ahora - self._ultimo_t))
        self._ultimo_t = ahora

        gv = float(getattr(cinematica, "grados_vertical", 0.0))
        gh = float(getattr(cinematica, "grados_horizontal", 0.0))
        vn = float(getattr(cinematica, "vertical_norm", 0.0))
        hn = float(getattr(cinematica, "horizontal_norm", 0.0))

        self._muestras_totales += 1

        # Tiempo efectivo fuera de zona muerta (movimiento intencional)
        if abs(vn) > 0.01 or abs(hn) > 0.01:
            self._tiempo_activo_s += dt

        # Actualización de recorridos máximos alcanzados en grados
        if gv > self._max_arriba:
            self._max_arriba = gv
        if gv < self._max_abajo:
            self._max_abajo = gv
        if gh > self._max_derecha:
            self._max_derecha = gh
        if gh < self._max_izquierda:
            self._max_izquierda = gh

        # Velocidad angular combinada (°/s) y variación de velocidad (jerk) para fluidez motora
        vel_v = (gv - self._prev_gv) / dt
        vel_h = (gh - self._prev_gh) / dt
        vel_total = math.hypot(vel_v, vel_h)

        if self._muestras_totales > 1:
            jerk = abs(vel_total - self._prev_vel) / dt
            self._suma_vel += vel_total
            self._suma_jerk += jerk
            self._muestras_dinamicas += 1

        self._prev_gv = gv
        self._prev_gh = gh
        self._prev_vel = vel_total

    def registrar_evento(self, tipo: str, detalle: str = ""):
        """Registra un hito terapéutico con marca de tiempo relativa al inicio de la sesión."""
        if not self.sesion_activa:
            return
        t_rel = round(max(0.0, time.monotonic() - self._inicio_mono), 2)
        self.eventos.append({
            "t_s": t_rel,
            "tipo": tipo,
            "detalle": detalle,
        })
    def finalizar_y_guardar(self, notas_terapeuta: str = "") -> dict | None:
        """
        Cierra la sesión en curso, calcula el resumen clínico y lo guarda en el archivo JSON
        del paciente si supera la duración mínima (`DURACION_MINIMA_GUARDADO_S`).
        """
        if not self.sesion_activa:
            return None

        self.sesion_activa = False
        duracion_s = round(max(0.0, time.monotonic() - self._inicio_mono), 1)
        if duracion_s < self.DURACION_MINIMA_GUARDADO_S or self._muestras_totales < 10:
            return None

        pct_activo = round(min(100.0, (self._tiempo_activo_s / max(0.1, duracion_s)) * 100.0), 1)
        amplitud_v = round(max(0.0, self._max_arriba - self._max_abajo), 1)
        amplitud_h = round(max(0.0, self._max_derecha - self._max_izquierda), 1)

        vel_media = round(
            self._suma_vel / max(1, self._muestras_dinamicas), 1
        )
        jerk_medio = self._suma_jerk / max(1, self._muestras_dinamicas)
        # Índice de fluidez normalizado (100 % = trazo suave; decae ante sacudidas bruscas)
        fluidez_pct = round(max(0.0, min(100.0, 100.0 / (1.0 + (jerk_medio / 650.0)))), 1)

        registro = {
            "id_sesion": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "fecha_hora": self._inicio_iso,
            "paciente": self.paciente,
            "id_actividad": self.id_actividad,
            "actividad": self.titulo_actividad,
            "muneca": self.muneca,
            "modo_ejes": self.modo_ejes,
            "duracion_s": duracion_s,
            "tiempo_activo_s": round(self._tiempo_activo_s, 1),
            "pct_tiempo_activo": pct_activo,
            "max_arriba_deg": round(self._max_arriba, 1),
            "max_abajo_deg": round(self._max_abajo, 1),
            "max_derecha_deg": round(self._max_derecha, 1),
            "max_izquierda_deg": round(self._max_izquierda, 1),
            "amplitud_vertical_deg": amplitud_v,
            "amplitud_horizontal_deg": amplitud_h,
            "velocidad_media_deg_s": vel_media,
            "fluidez_pct": fluidez_pct,
            "total_eventos": len(self.eventos),
            "eventos": self.eventos,
            "notas": notas_terapeuta.strip(),
        }

        self._guardar_registro_disco(self.paciente, registro)
        return registro

    @staticmethod
    def _ruta_paciente(paciente: str) -> str:
        """Devuelve la ruta segura del archivo JSON de historial para un paciente."""
        os.makedirs(CARPETA_HISTORIAL, exist_ok=True)
        limpio = "".join(c for c in (paciente or "") if c.isalnum() or c in (" ", "_", "-")).strip()
        if not limpio:
            limpio = "Sin_perfil"
        return os.path.join(CARPETA_HISTORIAL, f"{limpio}.json")

    @classmethod
    def _guardar_registro_disco(cls, paciente: str, registro: dict):
        """Añade un registro al historial JSON del paciente."""
        ruta = cls._ruta_paciente(paciente)
        sesiones = cls.cargar_sesiones(paciente)
        sesiones.append(registro)
        with open(ruta, "w", encoding="utf-8") as archivo:
            json.dump({"paciente": paciente, "sesiones": sesiones}, archivo, indent=2, ensure_ascii=False)

    @classmethod
    def cargar_sesiones(cls, paciente: str) -> list[dict]:
        """Carga todas las sesiones registradas de un paciente ordenadas cronológicamente."""
        ruta = cls._ruta_paciente(paciente)
        if not os.path.exists(ruta):
            return []
        try:
            with open(ruta, "r", encoding="utf-8") as archivo:
                datos = json.load(archivo)
            return list(datos.get("sesiones", []))
        except Exception:
            return []

    @classmethod
    def listar_pacientes_con_historial(cls) -> list[str]:
        """Lista los nombres de pacientes que tienen al menos un archivo en `historial_clinico`."""
        if not os.path.exists(CARPETA_HISTORIAL):
            return []
        return sorted([f[:-5] for f in os.listdir(CARPETA_HISTORIAL) if f.endswith(".json")])

    @classmethod
    def actualizar_nota_sesion(cls, paciente: str, id_sesion: str, nueva_nota: str) -> bool:
        """Actualiza el campo `notas` de una sesión concreta ya guardada."""
        ruta = cls._ruta_paciente(paciente)
        sesiones = cls.cargar_sesiones(paciente)
        modificado = False
        for s in sesiones:
            if s.get("id_sesion") == id_sesion:
                s["notas"] = nueva_nota.strip()
                modificado = True
                break
        if modificado:
            with open(ruta, "w", encoding="utf-8") as archivo:
                json.dump({"paciente": paciente, "sesiones": sesiones}, archivo, indent=2, ensure_ascii=False)
        return modificado

    @classmethod
    def eliminar_sesion(cls, paciente: str, id_sesion: str) -> bool:
        """Elimina una sesión concreta del historial de un paciente."""
        ruta = cls._ruta_paciente(paciente)
        sesiones = cls.cargar_sesiones(paciente)
        filtradas = [s for s in sesiones if s.get("id_sesion") != id_sesion]
        if len(filtradas) == len(sesiones):
            return False
        with open(ruta, "w", encoding="utf-8") as archivo:
            json.dump({"paciente": paciente, "sesiones": filtradas}, archivo, indent=2, ensure_ascii=False)
        return True

    @classmethod
    def calcular_evolucion(cls, sesiones: list[dict]) -> dict:
        """
        Compara la última sesión con la anterior (o promedio previo) para resumir evolución.
        """
        if not sesiones:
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

        total_min = round(sum(float(s.get("duracion_s", 0.0)) for s in sesiones) / 60.0, 1)
        ultima = sesiones[-1]
        amp_ult = round(
            float(ultima.get("amplitud_vertical_deg", 0.0)) + float(ultima.get("amplitud_horizontal_deg", 0.0)), 1
        )
        flu_ult = float(ultima.get("fluidez_pct", 0.0))
        act_ult = float(ultima.get("pct_tiempo_activo", 0.0))

        if len(sesiones) >= 2:
            previa = sesiones[-2]
            amp_prev = (
                float(previa.get("amplitud_vertical_deg", 0.0)) + float(previa.get("amplitud_horizontal_deg", 0.0))
            )
            delta_amp = round(amp_ult - amp_prev, 1)
            delta_flu = round(flu_ult - float(previa.get("fluidez_pct", 0.0)), 1)
            delta_act = round(act_ult - float(previa.get("pct_tiempo_activo", 0.0)), 1)
        else:
            delta_amp = 0.0
            delta_flu = 0.0
            delta_act = 0.0

        return {
            "total_sesiones": len(sesiones),
            "tiempo_total_min": total_min,
            "ultima_amplitud_2d": amp_ult,
            "delta_amplitud_2d": delta_amp,
            "ultima_fluidez": flu_ult,
            "delta_fluidez": delta_flu,
            "ultimo_pct_activo": act_ult,
            "delta_pct_activo": delta_act,
        }

    @classmethod
    def exportar_csv(cls, sesiones: list[dict], ruta_csv: str) -> tuple[bool, str]:
        """Exporta una lista de sesiones a CSV con codificación UTF-8 BOM y separador `;`."""
        columnas = [
            "fecha_hora", "paciente", "actividad", "muneca", "modo_ejes",
            "duracion_s", "tiempo_activo_s", "pct_tiempo_activo",
            "max_arriba_deg", "max_abajo_deg", "amplitud_vertical_deg",
            "max_derecha_deg", "max_izquierda_deg", "amplitud_horizontal_deg",
            "velocidad_media_deg_s", "fluidez_pct", "total_eventos", "notas",
        ]
        try:
            with open(ruta_csv, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=columnas, delimiter=";", extrasaction="ignore")
                writer.writeheader()
                for s in sesiones:
                    writer.writerow(s)
            return True, f"Exportadas {len(sesiones)} sesiones a CSV."
        except Exception as err:
            return False, f"Error al exportar CSV: {err}"

    @classmethod
    def exportar_json(cls, paciente: str, sesiones: list[dict], ruta_json: str) -> tuple[bool, str]:
        """Exporta el informe clínico completo del paciente a un archivo JSON."""
        try:
            informe = {
                "exportado_en": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "paciente": paciente,
                "resumen_evolucion": cls.calcular_evolucion(sesiones),
                "sesiones": sesiones,
            }
            with open(ruta_json, "w", encoding="utf-8") as f:
                json.dump(informe, f, indent=2, ensure_ascii=False)
            return True, f"Exportadas {len(sesiones)} sesiones a JSON."
        except Exception as err:
            return False, f"Error al exportar JSON: {err}"
