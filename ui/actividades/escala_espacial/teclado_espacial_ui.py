"""
Componente Visual del Teclado Espacial en Vivo (ui/actividades/teclado_espacial_ui.py).

Encapsula la construcción y actualización cromática de los peldaños musicales,
el resaltado de objetivos del Modo Diana (`🎯 OBJETIVO`) y las tarjetas de KPIs
(Nota Activa, Notas Totales y Dianas Alcanzadas), manteniendo ligera la vista principal.
"""

import flet as ft
from ui.actividades.escala_espacial.escala_motor import MotorEscalaEspacial, PALETA_PELDAÑOS
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, TEXT_MUTED
)


class PanelTecladoEspacial:
    """
    Panel derecho de la actividad Escala Espacial con visualización de peldaños y métricas.

    Attributes:
        motor (MotorEscalaEspacial): Referencia al motor musical para consultar escalas y notas.
        conectado (bool): Estado actual de conexión BLE para atenuar o iluminar colores.
    """

    def __init__(self, motor: MotorEscalaEspacial):
        """
        Inicializa los contenedores visuales de peldaños y las tarjetas de métricas.

        Args:
            motor (MotorEscalaEspacial): Instancia del motor musical activo.
        """
        self.motor = motor
        self.conectado = False

        self.controles_peldaños: list[ft.Container] = []
        self.textos_peldaños: list[ft.Text] = []
        self.badges_peldaños: list[ft.Text] = []

        self.lbl_titulo = ft.Text(
            "TECLADO ESPACIAL EN VIVO", size=12, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
        )
        self.columna_peldaños = ft.Column(spacing=6, alignment=ft.MainAxisAlignment.CENTER)

        self.txt_nota_actual = ft.Text(
            "--", size=26, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_detalle_ejes = ft.Text(
            "Intensidad MIDI: -- | Octava: 0", size=11, color=TEXT_MUTED
        )
        self.txt_notas_totales = ft.Text(
            "0", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )
        self.txt_dianas_totales = ft.Text(
            "0", size=24, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, font_family="Consolas"
        )

    def reconstruir(self) -> list[ft.dropdown.Option]:
        """
        Reconstruye las filas visuales de los peldaños según la escala y tónica actuales.

        Returns:
            list[ft.dropdown.Option]: Lista actualizada de opciones para el selector de Diana.
        """
        self.controles_peldaños.clear()
        self.textos_peldaños.clear()
        self.badges_peldaños.clear()

        filas_visuales = []
        opciones_diana = [ft.dropdown.Option(key="AUTO", text="Aleatoria (Automática)")]

        for idx in range(len(self.motor.intervalos)):
            nota_midi = self.motor.calcular_nota_peldano(idx)
            nombre_nota = self.motor.nota_a_texto(nota_midi)
            txt = ft.Text(
                f"{nombre_nota}  (MIDI {nota_midi})", size=13, weight=ft.FontWeight.BOLD, color=TEXT_MUTED
            )
            badge = ft.Text(f"Peldaño {idx + 1}", size=11, color=TEXT_MUTED)
            caja = ft.Container(
                height=33, padding=ft.Padding.symmetric(horizontal=14), border_radius=8,
                bgcolor=BG_SUBCARD, border=ft.Border.all(1, BORDER_SUBTLE),
                alignment=ft.Alignment.CENTER_LEFT,
                content=ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[txt, badge])
            )
            self.controles_peldaños.append(caja)
            self.textos_peldaños.append(txt)
            self.badges_peldaños.append(badge)
            filas_visuales.append(caja)
            opciones_diana.append(
                ft.dropdown.Option(key=str(idx), text=f"Peldaño {idx + 1}: {nombre_nota}")
            )

        filas_visuales.reverse()
        self.columna_peldaños.controls = filas_visuales
        return opciones_diana
    def construir(self) -> ft.Container:
        """
        Ensambla y devuelve el contenedor completo del panel derecho.

        Returns:
            ft.Container: Tarjeta Flet con el teclado vertical y las tarjetas de KPIs.
        """
        return ft.Container(
            expand=1, padding=16, border_radius=16, bgcolor=BG_CARD, border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=12,
                controls=[
                    self.lbl_titulo,
                    self.columna_peldaños,
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Container(
                                expand=2, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2,
                                    controls=[
                                        ft.Text("NOTA ACTIVA", size=10, color=TEXT_MUTED),
                                        self.txt_nota_actual,
                                        self.txt_detalle_ejes,
                                    ]
                                )
                            ),
                            ft.Container(
                                expand=1, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6,
                                    controls=[ft.Text("NOTAS", size=10, color=TEXT_MUTED), self.txt_notas_totales]
                                )
                            ),
                            ft.Container(
                                expand=1, padding=10, border_radius=12, bgcolor=BG_SUBCARD,
                                border=ft.Border.all(1, BORDER_SUBTLE),
                                content=ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6,
                                    controls=[ft.Text("DIANAS", size=10, color=TEXT_MUTED), self.txt_dianas_totales]
                                )
                            ),
                        ]
                    )
                ]
            )
        )

    def set_conectado(self, estado: bool):
        """
        Actualiza el esquema cromático del panel según el estado de conexión BLE.

        Args:
            estado (bool): True si la pulsera está conectada; False si está desconectada.
        """
        self.conectado = estado
        self.lbl_titulo.color = ACCENT_CYAN if estado else TEXT_MUTED
        self.txt_nota_actual.color = ACCENT_GREEN if estado else TEXT_MUTED
        self.txt_notas_totales.color = ACCENT_AMBER if estado else TEXT_MUTED
        self.txt_dianas_totales.color = ACCENT_CYAN if estado else TEXT_MUTED
        self.pintar_activo(-1)

    def actualizar_nota_disparada(self, idx: int, nota_midi: int):
        """
        Refresca la nota activa, los contadores totales y pinta el peldaño disparado.

        Args:
            idx (int): Índice del peldaño musical disparado.
            nota_midi (int): Valor numérico de la nota MIDI emitida.
        """
        color_hex, _ = PALETA_PELDAÑOS[idx % len(PALETA_PELDAÑOS)]
        self.txt_nota_actual.value = self.motor.nota_a_texto(nota_midi)
        self.txt_nota_actual.color = color_hex
        self.txt_notas_totales.value = str(self.motor.notas_tocadas)
        self.txt_dianas_totales.value = str(self.motor.objetivos_alcanzados)
        self.pintar_activo(idx, solo_preview=False)

    def pintar_activo(self, idx_activo: int, solo_preview: bool = False):
        """
        Ilumina el peldaño activo y marca con borde ámbar el objetivo del Modo Diana.

        Args:
            idx_activo (int): Índice del peldaño a iluminar (-1 para apagar todos).
            solo_preview (bool): True durante la preselección del modo 'SOSTENIDO'.
        """
        for i, caja in enumerate(self.controles_peldaños):
            color_hex, _ = PALETA_PELDAÑOS[i % len(PALETA_PELDAÑOS)]
            txt = self.textos_peldaños[i]
            badge = self.badges_peldaños[i]
            es_objetivo = (self.motor.modo_diana_activo and i == self.motor.indice_objetivo_diana)

            badge.value = "🎯 OBJETIVO" if es_objetivo else f"Peldaño {i + 1}"
            badge.color = ACCENT_AMBER if es_objetivo else TEXT_MUTED

            if i == idx_activo and not solo_preview:
                caja.bgcolor = color_hex
                caja.border = ft.Border.all(2, "#FFFFFF")
                txt.color = "#0D1117"
                badge.color = "#0D1117"
            elif i == idx_activo and solo_preview:
                caja.bgcolor = BG_SUBCARD
                caja.border = ft.Border.all(2, color_hex)
                txt.color = color_hex
            elif es_objetivo:
                caja.bgcolor = BG_SUBCARD
                caja.border = ft.Border.all(2, ACCENT_AMBER)
                txt.color = ACCENT_AMBER
            else:
                caja.bgcolor = BG_SUBCARD
                caja.border = ft.Border.all(1, BORDER_SUBTLE)
                txt.color = TEXT_MUTED if not self.conectado else "#E6EDF3"
