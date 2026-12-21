"""
Motor Musical, MIDI y Diana para la Escala Espacial (ui/actividades/escala_motor.py).

Desacopla por completo la teoría musical, la gestión de notas sostenidas (`note_on`/`note_off`),
la modulación dinámica continua mediante mensajes MIDI Control Change (`CC 11 Expression` y
`CC 7 Volume`), el acompañamiento armónico grave (Drone) y la lógica del Modo Diana de la
capa de presentación Flet.
"""

import random
import mido

# Diccionario de escalas terapéuticas cuantizadas (intervalos en semitonos respecto a la tónica)
ESCALAS_TERAPEUTICAS = {
    "Pentatónica Mayor (Armónica)": (0, 2, 4, 7, 9, 12),
    "Pentatónica Menor (Introspectiva)": (0, 3, 5, 7, 10, 12),
    "Mayor Natural (Alegre)": (0, 2, 4, 5, 7, 9, 11, 12),
    "Lidia (Expansiva / Luminosa)": (0, 2, 4, 6, 7, 9, 11, 12),
    "Acorde Mayor Arpegiado": (0, 4, 7, 12, 16, 19),
}

# Catálogo de notas tónicas raíz (MIDI) disponibles para adaptar la tesitura al paciente
TONICAS_MIDI = (
    ("48", "C3 (Do Grave)"),
    ("53", "F3 (Fa Grave)"),
    ("55", "G3 (Sol Grave)"),
    ("60", "C4 (Do Central)"),
    ("62", "D4 (Re Central)"),
    ("65", "F4 (Fa Central)"),
    ("67", "G4 (Sol Central)"),
)

NOMBRES_NOTAS = ("Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si")

# Gradiente cromático (color HEX para interfaz, tupla RGB para LED WS2812B de la pulsera)
PALETA_PELDAÑOS = (
    ("#F87171", (248, 113, 113)),  # Rojo suave (Grave)
    ("#FB923C", (251, 146, 60)),   # Naranja
    ("#FBBF24", (251, 191, 36)),   # Ámbar
    ("#34D399", (52, 211, 153)),   # Verde esmeralda
    ("#2DD4BF", (45, 212, 191)),   # Turquesa
    ("#38BDF8", (56, 189, 248)),   # Cian
    ("#818CF8", (129, 140, 248)),  # Índigo
    ("#C084FC", (192, 132, 252)),  # Violeta (Agudo)
)


class MotorEscalaEspacial:
    """
    Motor de estado armónico, disparo MIDI (Arpa/Legato/Drone) y Modo Diana configurable.

    Attributes:
        midi (GestorMIDI | None): Controlador de salida MIDI conectado al DAW o sintetizador.
        escala_actual (str): Nombre de la escala cuantizada seleccionada.
        tonica_midi (int): Nota MIDI raíz de la escala (defecto: 60 = Do4).
        modo_sonido (str): Comportamiento de emisión ('ARPA', 'LEGATO' o 'SOSTENIDO').
        nota_legato_sonando (int | None): Nota MIDI encendida actualmente en modo 'LEGATO'.
        notas_drone_sonando (list[int]): Lista de notas MIDI graves encendidas del Drone.
        modo_diana_activo (bool): Indica si está encendido el reto por objetivos guiados.
        objetivo_diana_seleccionado (str): 'AUTO' para aleatorio o índice en texto ('0', '1', ...).
        indice_objetivo_diana (int): Índice del peldaño objetivo actual (-1 si está inactivo).
        objetivos_alcanzados (int): Contador acumulado de dianas acertadas en la sesión.
        notas_tocadas (int): Contador acumulado de notas disparadas en la sesión.
    """

    def __init__(self, midi=None):
        """
        Inicializa el motor musical con los parámetros terapéuticos por defecto.

        Args:
            midi (GestorMIDI | None): Instancia del gestor MIDI de la aplicación.
        """
        self.midi = midi
        self.escala_actual = "Pentatónica Mayor (Armónica)"
        self.tonica_midi = 60
        self.modo_sonido = "ARPA"
        self.tipo_cc_intensidad = "CC11"

        self.nota_legato_sonando = None
        self.notas_drone_sonando = list()

        self.modo_diana_activo = False
        self.objetivo_diana_seleccionado = "AUTO"
        self.indice_objetivo_diana = -1
        self.objetivos_alcanzados = 0
        self.notas_tocadas = 0
    @property
    def intervalos(self) -> tuple[int, ...]:
        """
        Devuelve la tupla de intervalos en semitonos de la escala activa.

        Returns:
            tuple[int, ...]: Intervalos respecto a la tónica (ej. (0, 2, 4, 7, 9, 12)).
        """
        return ESCALAS_TERAPEUTICAS.get(self.escala_actual, (0, 2, 4, 7, 9, 12))

    @staticmethod
    def nota_a_texto(nota_midi: int) -> str:
        """
        Convierte un número de nota MIDI (0-127) en su cifrado latino legible.

        Args:
            nota_midi (int): Valor numérico MIDI entre 0 y 127.

        Returns:
            str: Nombre de la nota con su octava (ej. 'Do4', 'Sol#5').
        """
        return f"{NOMBRES_NOTAS[nota_midi % 12]}{(nota_midi // 12) - 1}"

    def calcular_nota_peldano(self, idx: int, desplazamiento_octava: int = 0) -> int:
        """
        Calcula el número de nota MIDI acotado al rango válido [0, 127] para un peldaño.

        Args:
            idx (int): Índice del peldaño dentro de `self.intervalos`.
            desplazamiento_octava (int): Desplazamiento en semitonos (-12, 0 o +12).

        Returns:
            int: Número de nota MIDI resultante.
        """
        semitono = self.intervalos[idx]
        return max(0, min(127, self.tonica_midi + semitono + desplazamiento_octava))

    def _obtener_puerto_midi(self):
        """
        Localiza de forma segura el puerto de salida abierto dentro de `self.midi`.

        Returns:
            mido.ports.BaseOutput | None: Objeto de puerto MIDI activo o None si no existe.
        """
        if not (self.midi and self.midi.conectado):
            return None
        return (
            getattr(self.midi, "puerto_salida", None)
            or getattr(self.midi, "puerto", None)
            or getattr(self.midi, "outport", None)
            or getattr(self.midi, "port", None)
        )

    def _enviar_midi_raw(self, tipo: str, nota: int, velocidad: int = 90):
        """
        Envía un mensaje MIDI `note_on` o `note_off` directo al puerto abierto en `GestorMIDI`.

        Args:
            tipo (str): Tipo de mensaje MIDI ('note_on' o 'note_off').
            nota (int): Número de nota MIDI (0-127).
            velocidad (int): Intensidad de ataque o liberación (0-127).
        """
        puerto = self._obtener_puerto_midi()
        if puerto is not None:
            try:
                puerto.send(mido.Message(tipo, note=nota, velocity=velocidad))
            except Exception as err:
                print(f"[MIDI RAW ERROR] {err}")
    
    def actualizar_expresion_continua(self, intensidad_midi: int):
        """
        Modula dinámicamente el parámetro expresivo en tiempo real enviando únicamente
        el tipo de mensaje MIDI seleccionado por el musicoterapeuta en `self.tipo_cc_intensidad`.

        Evita saturar el bus MIDI y previene conflictos al usar funciones de asignación
        rápida ('MIDI Learn') en sintetizadores virtuales o estaciones DAW.

        Comportamiento según `self.tipo_cc_intensidad`:
        - `'CC11'` (Expression): Estándar orquestal para cuerdas, vientos y pads sostenidos.
        - `'CC7'` (Channel Volume): Volumen principal del canal MIDI en mezcladores GM/DAW.
        - `'CC1'` (Modulation Wheel): Rueda de modulación, ideal para filtros/vibrato y MIDI Learn.
        - `'AFTERTOUCH'` (Channel Pressure): Presión continua de canal para sintetizadores expresivos.
        - `'VELOCITY'`: No envía mensajes continuos; la dinámica solo aplica al iniciar la nota.

        Args:
            intensidad_midi (int): Nivel de intensidad calculado desde el eje secundario (0-127).
        """
        if self.tipo_cc_intensidad == "VELOCITY":
            return

        puerto = self._obtener_puerto_midi()
        if puerto is not None:
            valor = max(0, min(127, int(intensidad_midi)))
            try:
                if self.tipo_cc_intensidad == "CC11":
                    puerto.send(mido.Message("control_change", control=11, value=valor))
                elif self.tipo_cc_intensidad == "CC7":
                    puerto.send(mido.Message("control_change", control=7, value=valor))
                elif self.tipo_cc_intensidad == "CC1":
                    puerto.send(mido.Message("control_change", control=1, value=valor))
                elif self.tipo_cc_intensidad == "AFTERTOUCH":
                    puerto.send(mido.Message("aftertouch", value=valor))
            except Exception as err:
                print(f"[MIDI CC ERROR] {err}")

    def apagar_legato(self):
        """Apaga limpiamente cualquier nota continua que estuviera sonando en modo 'LEGATO'."""
        if self.nota_legato_sonando is not None:
            self._enviar_midi_raw("note_off", self.nota_legato_sonando, 0)
            self.nota_legato_sonando = None

    def actualizar_drone(self, activo: bool):
        """
        Enciende o apaga el colchón armónico grave (tónica + quinta justa una octava abajo).

        Args:
            activo (bool): True para encender el acompañamiento; False para silenciarlo.
        """
        for n in self.notas_drone_sonando:
            self._enviar_midi_raw("note_off", n, 0)
        self.notas_drone_sonando.clear()

        if activo:
            for n in (max(24, self.tonica_midi - 12), max(24, self.tonica_midi - 5)):
                self._enviar_midi_raw("note_on", n, 46)
                self.notas_drone_sonando.append(n)
    def elegir_nuevo_objetivo_diana(self, evitar_idx: int = -1):
        """
        Establece el peldaño objetivo del Modo Diana:
        - Si el musicoterapeuta fijó una nota concreta en `objetivo_diana_seleccionado`,
          mantiene fijo ese peldaño para entrenar ese rango articular específico.
        - Si está en 'AUTO', selecciona aleatoriamente otro peldaño distinto al recién tocado.

        Args:
            evitar_idx (int): Índice del peldaño a excluir cuando se elige de forma aleatoria.
        """
        total = len(self.intervalos)
        if total == 0:
            self.indice_objetivo_diana = -1
            return

        if self.objetivo_diana_seleccionado != "AUTO":
            self.indice_objetivo_diana = min(total - 1, int(self.objetivo_diana_seleccionado))
            return

        if total == 1:
            self.indice_objetivo_diana = 0
            return
        candidatos = [i for i in range(total) if i != evitar_idx]
        self.indice_objetivo_diana = random.choice(candidatos)

    def tocar_peldano(self, idx: int, velocidad_midi: int, desplazamiento_octava: int) -> tuple[int, bool]:
        """
        Ejecuta la emisión MIDI del peldaño alcanzado y comprueba si se ha completado la diana.

        - En modo 'LEGATO': apaga la nota anterior (`note_off`) y enciende la nueva (`note_on`)
          de forma continua hasta que la muñeca cambie de peldaño o se silencie el instrumento.
        - En modos 'ARPA' y 'SOSTENIDO': dispara un pulso MIDI breve mediante `midi.tocar_notas`.
        - Si el Modo Diana está activo y el peldaño coincide con `indice_objetivo_diana`,
          incrementa el contador, dispara un acorde de recompensa y actualiza el siguiente objetivo.

        Args:
            idx (int): Índice del peldaño musical alcanzado.
            velocidad_midi (int): Intensidad dinámica MIDI (1-127).
            desplazamiento_octava (int): Transposición en semitonos (-12, 0 o +12).

        Returns:
            tuple[int, bool]: Tupla con `(nota_midi_emitida, diana_acertada)`.
        """
        nota_midi = self.calcular_nota_peldano(idx, desplazamiento_octava)

        if self.modo_sonido == "LEGATO":
            self.apagar_legato()
            self._enviar_midi_raw("note_on", nota_midi, velocidad_midi)
            self.nota_legato_sonando = nota_midi
        elif self.midi and self.midi.conectado:
            self.midi.tocar_notas((nota_midi,), velocidad=velocidad_midi, duracion=0.25)

        diana_acertada = False
        if self.modo_diana_activo and idx == self.indice_objetivo_diana:
            diana_acertada = True
            self.objetivos_alcanzados += 1
            if self.midi and self.midi.conectado:
                self.midi.tocar_notas((self.tonica_midi + 4, self.tonica_midi + 7), velocidad=110, duracion=0.35)
            self.elegir_nuevo_objetivo_diana(evitar_idx=idx)

        self.notas_tocadas += 1
        return nota_midi, diana_acertada
