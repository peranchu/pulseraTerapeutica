"""
core/motor_midi.py
------------------
Gestor limpio de salida MIDI en tiempo real usando 'mido' + 'python-rtmidi'.
Permite listar puertos virtuales (loopMIDI), conectarse y enviar notas o
mensajes Control Change (CC) directamente hacia un DAW.
"""

import threading
import time
import mido


class GestorMIDI:
    def __init__(self):
        self.puerto = None
        self.conectado: bool = False
        self.puerto_id: int | None = None
        self.nombre_puerto: str = "Desconectado"
        self.canal: int = 0  # Canal MIDI 0..15 (equivale a Ch 1..16 en tu DAW)

    def listar_puertos(self) -> list[tuple[int, str]]:
        """Devuelve [(0, 'Microsoft GS Wavetable Synth 0'), (1, 'loopMIDI Port 1'), ...]"""
        return list(enumerate(mido.get_output_names()))

    def conectar_puerto(self, dev_id: int) -> bool:
        """Abre el puerto MIDI indicado por su índice."""
        self.desconectar()
        puertos = self.listar_puertos()
        if not (0 <= dev_id < len(puertos)):
            return False

        nombre = puertos[dev_id][1]
        self.puerto = mido.open_output(nombre)
        self.conectado = True
        self.puerto_id = dev_id
        self.nombre_puerto = nombre
        return True

    def autoconectar_loopmidi(self) -> bool:
        """Busca y conecta automáticamente el primer puerto que contenga 'loopmidi'."""
        for dev_id, nombre in self.listar_puertos():
            if "loopmidi" in nombre.lower():
                return self.conectar_puerto(dev_id)
        return False

    def desconectar(self):
        """Silencia notas activas y cierra el puerto MIDI."""
        if self.conectado and self.puerto:
            self.puerto.panic()
            self.puerto.close()
        self.puerto = None
        self.conectado = False
        self.puerto_id = None
        self.nombre_puerto = "Desconectado"

    def nota_on(self, nota: int, velocidad: int = 100):
        """Envía Note On en el canal activo."""
        if self.conectado and self.puerto:
            self.puerto.send(mido.Message("note_on", channel=self.canal, note=nota, velocity=velocidad))

    def nota_off(self, nota: int):
        """Envía Note Off en el canal activo."""
        if self.conectado and self.puerto:
            self.puerto.send(mido.Message("note_off", channel=self.canal, note=nota, velocity=0))

    def enviar_cc(self, controlador: int, valor: int):
        """Envía Control Change (CC) con valor 0..127."""
        if self.conectado and self.puerto:
            self.puerto.send(mido.Message("control_change", channel=self.canal, control=controlador, value=valor))

    def tocar_notas(self, notas: list[int], velocidad: int = 100, duracion: float = 0.5):
        """Dispara una nota o acorde durante 'duracion' segundos sin bloquear la interfaz."""
        if not self.conectado or not notas:
            return

        def _hilo():
            for n in notas:
                self.nota_on(n, velocidad)
            time.sleep(duracion)
            for n in notas:
                self.nota_off(n)

        threading.Thread(target=_hilo, daemon=True).start()
