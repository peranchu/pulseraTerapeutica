"""
core/perfiles.py
----------------
Gestor de persistencia de perfiles clínicos individuales (`GestorPerfiles`).

Permite guardar, cargar, listar y eliminar la calibración cinemática personalizada
de cada paciente (muñeca activa, topes angulares en los cuatro sentidos, modo de
ejes 1D/2D, zona muerta, suavizado y patrón háptico) en archivos JSON dentro del
directorio persistente del usuario (`DIR_DATOS_USUARIO / "perfiles"`).
"""

import json
import os
import re
from config import DIR_DATOS_USUARIO

#: Subdirectorio persistente donde se almacenan los archivos JSON de calibración por paciente.
CARPETA_PERFILES: str = str(DIR_DATOS_USUARIO / "perfiles")


class GestorPerfiles:
    """Administra las operaciones CRUD de perfiles de calibración en disco."""

    @staticmethod
    def _asegurar_directorio():
        """Crea el subdirectorio `perfiles/` si todavía no existe."""
        os.makedirs(CARPETA_PERFILES, exist_ok=True)

    @staticmethod
    def _sanitizar_nombre(nombre: str) -> str:
        """
        Limpia el nombre del paciente para generar un nombre de archivo válido y seguro
        en cualquier sistema operativo, conservando letras, números, espacios, guiones y tildes.
        """
        limpio = re.sub(r'[\\/*?:"<>|]', "", nombre.strip())
        return limpio or "Paciente"

    @classmethod
    def _ruta_archivo(cls, nombre: str) -> str:
        """Construye la ruta absoluta al archivo `.json` correspondiente al paciente."""
        cls._asegurar_directorio()
        return os.path.join(CARPETA_PERFILES, f"{cls._sanitizar_nombre(nombre)}.json")

    @classmethod
    def listar(cls) -> list[str]:
        """
        Devuelve la lista ordenada alfabéticamente de los nombres de perfiles guardados.

        Returns:
            list[str]: Nombres de pacientes disponibles (sin la extensión `.json`).
        """
        cls._asegurar_directorio()
        perfiles = [
            os.path.splitext(f)[0]
            for f in os.listdir(CARPETA_PERFILES)
            if f.lower().endswith(".json")
        ]
        return sorted(perfiles, key=str.lower)

    @classmethod
    def guardar(cls, nombre: str, cinematica) -> bool:
        """
        Serializa a JSON los parámetros de calibración actuales de `cinematica` bajo `nombre`.

        Args:
            nombre (str): Identificador o nombre del paciente.
            cinematica (ProcesadorCinematico): Instancia con la configuración actual.

        Returns:
            bool: `True` si el perfil se guardó correctamente en disco.
        """
        if not nombre or not nombre.strip():
            return False

        datos = {
            "nombre": cls._sanitizar_nombre(nombre),
            "muneca": getattr(cinematica, "muneca", "DERECHA"),
            "modo_ejes": getattr(cinematica, "modo_ejes", "2D"),
            "max_arriba": getattr(cinematica, "max_arriba", 30.0),
            "max_abajo": getattr(cinematica, "max_abajo", 30.0),
            "max_izquierda": getattr(cinematica, "max_izquierda", 30.0),
            "max_derecha": getattr(cinematica, "max_derecha", 30.0),
            "zona_muerta": getattr(cinematica, "zona_muerta", 0.08),
            "suavizado": getattr(cinematica, "suavizado", 0.25),
            "efecto_haptico": getattr(cinematica, "efecto_haptico", 1),
        }

        try:
            ruta = cls._ruta_archivo(nombre)
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(datos, f, indent=2, ensure_ascii=False)
            return True
        except Exception as err:
            print(f"[ERROR PERFILES] No se pudo guardar '{nombre}': {err}")
            return False

    @classmethod
    def cargar(cls, nombre: str, cinematica) -> bool:
        """
        Lee el perfil JSON de `nombre` y aplica sus valores sobre `cinematica`.

        Args:
            nombre (str): Nombre del perfil a cargar.
            cinematica (ProcesadorCinematico): Instancia destino que recibirá los parámetros.

        Returns:
            bool: `True` si el archivo existía y se aplicó sin errores.
        """
        ruta = cls._ruta_archivo(nombre)
        if not os.path.exists(ruta):
            return False

        try:
            with open(ruta, "r", encoding="utf-8") as f:
                datos = json.load(f)

            if hasattr(cinematica, "muneca"):
                cinematica.muneca = datos.get("muneca", cinematica.muneca)
            if hasattr(cinematica, "modo_ejes"):
                cinematica.modo_ejes = datos.get("modo_ejes", cinematica.modo_ejes)
            if hasattr(cinematica, "max_arriba"):
                cinematica.max_arriba = float(datos.get("max_arriba", cinematica.max_arriba))
            if hasattr(cinematica, "max_abajo"):
                cinematica.max_abajo = float(datos.get("max_abajo", cinematica.max_abajo))
            if hasattr(cinematica, "max_izquierda"):
                cinematica.max_izquierda = float(datos.get("max_izquierda", cinematica.max_izquierda))
            if hasattr(cinematica, "max_derecha"):
                cinematica.max_derecha = float(datos.get("max_derecha", cinematica.max_derecha))
            if hasattr(cinematica, "zona_muerta"):
                cinematica.zona_muerta = float(datos.get("zona_muerta", cinematica.zona_muerta))
            if hasattr(cinematica, "suavizado"):
                cinematica.suavizado = float(datos.get("suavizado", cinematica.suavizado))
            if hasattr(cinematica, "efecto_haptico"):
                cinematica.efecto_haptico = int(datos.get("efecto_haptico", cinematica.efecto_haptico))
            return True
        except Exception as err:
            print(f"[ERROR PERFILES] No se pudo cargar '{nombre}': {err}")
            return False

    @classmethod
    def eliminar(cls, nombre: str) -> bool:
        """
        Elimina permanentemente el archivo JSON asociado al perfil `nombre`.

        Args:
            nombre (str): Nombre del perfil a borrar.

        Returns:
            bool: `True` si el archivo existía y fue eliminado.
        """
        ruta = cls._ruta_archivo(nombre)
        if os.path.exists(ruta):
            try:
                os.remove(ruta)
                return True
            except Exception as err:
                print(f"[ERROR PERFILES] No se pudo eliminar '{nombre}': {err}")
        return False
