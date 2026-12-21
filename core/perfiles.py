import json
import os

CARPETA_PERFILES = "perfiles_pacientes"

class GestorPerfiles:
    @staticmethod
    def guardar(nombre_paciente: str, cinematica) -> str:
        os.makedirs(CARPETA_PERFILES, exist_ok=True)
        nombre_limpio = "".join(c for c in nombre_paciente if c.isalnum() or c in (" ", "_", "-")).strip()
        if not nombre_limpio:
            nombre_limpio = "Paciente_Sin_Nombre"

        ruta = os.path.join(CARPETA_PERFILES, f"{nombre_limpio}.json")
        datos = {
            "paciente": nombre_limpio,
            "tope_arriba": round(cinematica.tope_arriba, 2),
            "tope_abajo": round(cinematica.tope_abajo, 2),
            "tope_derecha": round(cinematica.tope_derecha, 2),
            "tope_izquierda": round(cinematica.tope_izquierda, 2),
            "zona_muerta": round(cinematica.zona_muerta, 3),
            "suavizado": round(cinematica.suavizado, 3),
            "inv_vertical": cinematica.inv_vertical,
            "inv_horizontal": cinematica.inv_horizontal,
            "modo_ejes": cinematica.modo_ejes,
            "efecto_haptico": int(cinematica.efecto_haptico),
            "muneca": str(getattr(cinematica, "muneca", "DERECHA")),
        }
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f, indent=4, ensure_ascii=False)
        return nombre_limpio

    @staticmethod
    def cargar(nombre_paciente: str, cinematica) -> bool:
        ruta = os.path.join(CARPETA_PERFILES, f"{nombre_paciente}.json")
        if not os.path.exists(ruta):
            return False

        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)

        cinematica.tope_arriba    = float(datos.get("tope_arriba", 25.0))
        cinematica.tope_abajo     = float(datos.get("tope_abajo", -25.0))
        cinematica.tope_derecha   = float(datos.get("tope_derecha", 25.0))
        cinematica.tope_izquierda = float(datos.get("tope_izquierda", -25.0))
        cinematica.zona_muerta    = float(datos.get("zona_muerta", 0.08))
        cinematica.suavizado      = float(datos.get("suavizado", 0.40))
        cinematica.inv_vertical   = bool(datos.get("inv_vertical", False))
        cinematica.inv_horizontal = bool(datos.get("inv_horizontal", False))
        cinematica.modo_ejes      = str(datos.get("modo_ejes", "2D"))
        cinematica.efecto_haptico = int(datos.get("efecto_haptico", 1))
        cinematica.muneca = str(datos.get("muneca", "DERECHA"))
        return True

    @staticmethod
    def listar() -> list[str]:
        if not os.path.exists(CARPETA_PERFILES):
            return []
        return sorted([f[:-5] for f in os.listdir(CARPETA_PERFILES) if f.endswith(".json")])

    @staticmethod
    def eliminar(nombre_paciente: str) -> bool:
        if not nombre_paciente:
            return False
        ruta = os.path.join(CARPETA_PERFILES, f"{nombre_paciente}.json")
        if os.path.exists(ruta):
            os.remove(ruta)
            return True
        return False
