"""
core/perfiles.py
----------------
Gestor de persistencia de perfiles clínicos individuales (`GestorPerfiles`).

Guarda y restaura dinámicamente todos los parámetros de configuración de
`ProcesadorCinematico` (topes angulares, muñeca, modo de ejes, zona muerta,
suavizado y efecto háptico) en archivos JSON dentro del directorio persistente
del usuario (`DIR_DATOS_USUARIO / "perfiles"`).
"""

import json
import os
import re
from config import DIR_DATOS_USUARIO

#: Subdirectorio persistente donde se almacenan los archivos JSON de calibración por paciente.
CARPETA_PERFILES: str = str(DIR_DATOS_USUARIO / "perfiles")

#: Atributos de estado instantáneo en tiempo real que NO deben guardarse en el perfil.
_ATRIBUTOS_VOLATILES = {
    "pitch", "roll", "yaw",
    "pitch_rel", "roll_rel",
    "pitch_offset", "roll_offset",
    "norm_x", "norm_y",
    "vel_x", "vel_y",
    "ultimo_tiempo",
}

class GestorPerfiles:
    """Administra las operaciones CRUD de perfiles de calibración en disco."""

    @staticmethod
    def _asegurar_directorio():
        """Crea el subdirectorio `perfiles/` si todavía no existe."""
        os.makedirs(CARPETA_PERFILES, exist_ok=True)

    @staticmethod
    def _sanitizar_nombre(nombre: str) -> str:
        """Limpia el nombre del paciente para generar un nombre de archivo válido."""
        limpio = re.sub(r'[\\/*?:"<>|]', "", str(nombre or "").strip())
        return limpio or "Paciente"

    @classmethod
    def _ruta_archivo(cls, nombre: str) -> str:
        """Construye la ruta absoluta al archivo `.json` correspondiente al paciente."""
        cls._asegurar_directorio()
        return os.path.join(CARPETA_PERFILES, f"{cls._sanitizar_nombre(nombre)}.json")

    @classmethod
    def listar(cls) -> list[str]:
        """Devuelve la lista ordenada alfabéticamente de los perfiles guardados."""
        cls._asegurar_directorio()
        perfiles = [
            os.path.splitext(f)[0]
            for f in os.listdir(CARPETA_PERFILES)
            if f.lower().endswith(".json")
        ]
        return sorted(perfiles, key=str.lower)

    @classmethod
    def guardar(cls, nombre: str, cinematica) -> str | None:
        """
        Serializa a JSON todos los parámetros de configuración actuales de `cinematica`.

        Returns:
            str | None: Nombre sanitizado del perfil guardado, o `None` si hubo error.
        """
        if not nombre or not str(nombre).strip():
            return None

        nombre_limpio = cls._sanitizar_nombre(nombre)
        datos: dict = {"nombre": nombre_limpio}

        # Extraer dinámicamente todos los parámetros de configuración de `cinematica`
        for clave, valor in vars(cinematica).items():
            if clave.startswith("_") or clave in _ATRIBUTOS_VOLATILES:
                continue
            if isinstance(valor, (int, float, str, bool)):
                datos[clave] = valor

        try:
            ruta = cls._ruta_archivo(nombre_limpio)
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(datos, f, indent=2, ensure_ascii=False)
            return nombre_limpio
        except Exception as err:
            print(f"[ERROR PERFILES] No se pudo guardar '{nombre}': {err}")
            return None

    @classmethod
    def cargar(cls, nombre: str, cinematica) -> bool:
        """
        Lee el perfil JSON de `nombre` y restaura todos sus parámetros en `cinematica`.

        Returns:
            bool: `True` si el perfil se cargó correctamente.
        """
        ruta = cls._ruta_archivo(nombre)
        if not os.path.exists(ruta):
            return False

        try:
            with open(ruta, "r", encoding="utf-8") as f:
                datos = json.load(f)

            for clave, valor in datos.items():
                if clave == "nombre" or clave in _ATRIBUTOS_VOLATILES:
                    continue
                if hasattr(cinematica, clave):
                    attr_actual = getattr(cinematica, clave)
                    if isinstance(attr_actual, bool):
                        setattr(cinematica, clave, bool(valor))
                    elif isinstance(attr_actual, int):
                        setattr(cinematica, clave, int(round(float(valor))))
                    elif isinstance(attr_actual, float):
                        setattr(cinematica, clave, float(valor))
                    else:
                        setattr(cinematica, clave, valor)
            return True
        except Exception as err:
            print(f"[ERROR PERFILES] No se pudo cargar '{nombre}': {err}")
            return False

    @classmethod
    def eliminar(cls, nombre: str) -> bool:
        """Elimina permanentemente el archivo JSON del perfil `nombre` y su historial clínico."""
        from core.registro_clinico import RegistradorClinico

        ruta = cls._ruta_archivo(nombre)
        eliminado = False
        if os.path.exists(ruta):
            try:
                os.remove(ruta)
                eliminado = True
            except Exception as err:
                print(f"[ERROR PERFILES] No se pudo eliminar '{nombre}': {err}")

        RegistradorClinico.eliminar_historial_paciente(nombre)
        return eliminado

