"""
Vista de Registro Clínico y Seguimiento de Evolución (ui/historial_view.py).

Permite al terapeuta consultar el historial objetivo de sesiones del paciente activo
(o cualquier paciente guardado), filtrar por actividad musical, analizar indicadores
comparativos de evolución (amplitud articular acumulada, fluidez motora y tiempo
activo), editar observaciones clínicas por sesión y exportar informes a CSV o JSON.
"""

import asyncio
from tkinter import Tk, filedialog
import flet as ft
from core.perfiles import GestorPerfiles
from core.registro_clinico import RegistradorClinico
from ui.theme import (
    BG_CARD, BG_SUBCARD, BORDER_SUBTLE,
    ACCENT_CYAN, ACCENT_AMBER, ACCENT_GREEN, ACCENT_RED, TEXT_MUTED
)


class VistaHistorial:
    """Pestaña de consulta, análisis de evolución y exportación del historial clínico."""

    def __init__(self, page: ft.Page, registrador: RegistradorClinico):
        """Inicializa controles, filtros y tarjetas de resumen de evolución."""
        self.page = page
        self.registrador = registrador
        self.paciente_seleccionado = "Sin perfil"
        self.filtro_actividad = "TODAS"

        self.dd_paciente = ft.Dropdown(
            label="Paciente a consultar",
            width=220,
            border_color=BORDER_SUBTLE,
            text_size=13,
            on_select=self._on_cambiar_paciente,
        )
        self.dd_actividad = ft.Dropdown(
            label="Filtrar por actividad",
            width=230,
            border_color=BORDER_SUBTLE,
            text_size=13,
            value="TODAS",
            options=[
                ft.dropdown.Option(key="TODAS", text="Todas las actividades"),
                ft.dropdown.Option(key="metronomo", text="1. Metrónomo Háptico"),
                ft.dropdown.Option(key="eco_ritmico", text="2. Eco Rítmico"),
                ft.dropdown.Option(key="escala_espacial", text="3. Escala Espacial"),
                ft.dropdown.Option(key="radar_sonoro", text="4. Radar Sonoro"),
            ],
            on_select=self._on_cambiar_filtro_actividad,
        )

        self.btn_refrescar = ft.OutlinedButton(
            "Actualizar", icon=ft.Icons.REFRESH, height=42, on_click=self._on_refrescar
        )
        self.btn_exportar_csv = ft.FilledButton(
            "Exportar CSV",
            icon=ft.Icons.TABLE_VIEW,
            height=42,
            style=ft.ButtonStyle(bgcolor=ACCENT_CYAN, color="#0D1117", shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_exportar_csv,
        )
        self.btn_exportar_json = ft.OutlinedButton(
            "Exportar JSON",
            icon=ft.Icons.DATA_OBJECT,
            height=42,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=self._on_exportar_json,
        )
        self.txt_estado_export = ft.Text("", size=12, color=ACCENT_GREEN)

        self.fila_kpis = ft.Row(spacing=12)
        self.lista_sesiones_ui = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, height=450)
    def construir(self, paciente_activo: str | None = None) -> ft.Column:
        """Sincroniza el desplegable de pacientes y construye la vista completa de Historial."""
        if paciente_activo:
            self.paciente_seleccionado = paciente_activo

        pacientes_perfiles = set(GestorPerfiles.listar())
        pacientes_hist = set(RegistradorClinico.listar_pacientes_con_historial())
        todos = sorted(pacientes_perfiles | pacientes_hist | {self.paciente_seleccionado})
        if not todos:
            todos = ["Sin perfil"]

        self.dd_paciente.options = [ft.dropdown.Option(p) for p in todos]
        if self.paciente_seleccionado not in todos:
            self.paciente_seleccionado = todos[0]
        self.dd_paciente.value = self.paciente_seleccionado

        self._refrescar_datos()

        barra_superior = ft.Container(
            padding=14,
            border_radius=14,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                wrap=True,
                run_spacing=10,
                controls=[
                    ft.Row(
                        spacing=10,
                        wrap=True,
                        controls=[
                            self.dd_paciente,
                            self.dd_actividad,
                            self.btn_refrescar,
                        ],
                    ),
                    ft.Row(
                        spacing=10,
                        wrap=True,
                        controls=[
                            self.txt_estado_export,
                            self.btn_exportar_csv,
                            self.btn_exportar_json,
                        ],
                    ),
                ],
            ),
        )

        panel_tabla = ft.Container(
            padding=16,
            border_radius=14,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=10,
                controls=[
                    ft.Text(
                        "REGISTRO CRONOLÓGICO DE SESIONES TERAPÉUTICAS",
                        size=12,
                        weight=ft.FontWeight.BOLD,
                        color=ACCENT_CYAN,
                    ),
                    self.lista_sesiones_ui,
                ],
            ),
        )

        return ft.Column(
            spacing=12,
            expand=True,
            controls=[barra_superior, self.fila_kpis, panel_tabla],
        )

    def _obtener_sesiones_filtradas(self) -> list[dict]:
        """Devuelve las sesiones del paciente seleccionado aplicando el filtro de actividad."""
        sesiones = RegistradorClinico.cargar_sesiones(self.paciente_seleccionado)
        if self.filtro_actividad != "TODAS":
            sesiones = [s for s in sesiones if s.get("id_actividad") == self.filtro_actividad]
        return sesiones

    @staticmethod
    def _formatear_delta(delta: float, sufijo: str) -> tuple[str, str]:
        """Devuelve texto con signo y color semántico para la variación respecto a la sesión previa."""
        if delta > 0.05:
            return f"+{delta}{sufijo} vs previa", ACCENT_GREEN
        if delta < -0.05:
            return f"{delta}{sufijo} vs previa", ACCENT_AMBER
        return f"Sin cambio ({delta}{sufijo})", TEXT_MUTED

    def _crear_tarjeta_kpi(self, titulo: str, valor: str, subtexto: str, color_sub: str, icono: str) -> ft.Container:
        """Crea una tarjeta métrica compacta de evolución clínica."""
        return ft.Container(
            expand=1,
            padding=14,
            border_radius=12,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(titulo, size=11, weight=ft.FontWeight.BOLD, color=TEXT_MUTED),
                            ft.Icon(icono, size=18, color=ACCENT_CYAN),
                        ],
                    ),
                    ft.Text(valor, size=22, weight=ft.FontWeight.BOLD, color="#F1F5F9"),
                    ft.Text(subtexto, size=11, weight=ft.FontWeight.W_600, color=color_sub),
                ],
            ),
        )
    def _refrescar_datos(self):
        """Recalcula las tarjetas KPI de evolución y reconstruye el listado de sesiones."""
        sesiones = self._obtener_sesiones_filtradas()
        evo = RegistradorClinico.calcular_evolucion(sesiones)

        txt_amp, col_amp = self._formatear_delta(evo["delta_amplitud_2d"], "°")
        txt_flu, col_flu = self._formatear_delta(evo["delta_fluidez"], " %")
        txt_act, col_act = self._formatear_delta(evo["delta_pct_activo"], " %")

        self.fila_kpis.controls = [
            self._crear_tarjeta_kpi(
                "SESIONES REGISTRADAS",
                f"{evo['total_sesiones']}",
                f"Tiempo acumulado: {evo['tiempo_total_min']} min",
                ACCENT_CYAN,
                ft.Icons.HISTORY,
            ),
            self._crear_tarjeta_kpi(
                "AMPLITUD ARTICULAR (V+H)",
                f"{evo['ultima_amplitud_2d']}°",
                txt_amp if evo["total_sesiones"] >= 2 else "Primera sesión registrada",
                col_amp if evo["total_sesiones"] >= 2 else TEXT_MUTED,
                ft.Icons.OPEN_IN_FULL,
            ),
            self._crear_tarjeta_kpi(
                "FLUIDEZ / CONTROL MOTOR",
                f"{evo['ultima_fluidez']} %",
                txt_flu if evo["total_sesiones"] >= 2 else "Suavidad de trayectoria",
                col_flu if evo["total_sesiones"] >= 2 else TEXT_MUTED,
                ft.Icons.SHOW_CHART,
            ),
            self._crear_tarjeta_kpi(
                "MOVIMIENTO ACTIVO",
                f"{evo['ultimo_pct_activo']} %",
                txt_act if evo["total_sesiones"] >= 2 else "Tiempo fuera de reposo",
                col_act if evo["total_sesiones"] >= 2 else TEXT_MUTED,
                ft.Icons.DIRECTIONS_RUN,
            ),
        ]

        filas = []
        if not sesiones:
            filas.append(
                ft.Container(
                    padding=24,
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text(
                        "Aún no hay sesiones registradas para este filtro. "
                        "Conecta la pulsera y realiza una actividad musical para registrar métricas automáticamente.",
                        size=13,
                        color=TEXT_MUTED,
                        italic=True,
                    ),
                )
            )
        else:
            for s in reversed(sesiones):
                id_ses = s.get("id_sesion", "")
                nota_actual = s.get("notas", "")
                rango_txt = (
                    f"Vertical: {s.get('amplitud_vertical_deg', 0)}° "
                    f"({s.get('max_abajo_deg', 0)}° a +{s.get('max_arriba_deg', 0)}°)  |  "
                    f"Horizontal: {s.get('amplitud_horizontal_deg', 0)}° "
                    f"({s.get('max_izquierda_deg', 0)}° a +{s.get('max_derecha_deg', 0)}°)"
                )
                metricas_txt = (
                    f"Duración: {s.get('duracion_s', 0)} s  •  "
                    f"Activo: {s.get('pct_tiempo_activo', 0)} %  •  "
                    f"Fluidez: {s.get('fluidez_pct', 0)} %  •  "
                    f"Vel. media: {s.get('velocidad_media_deg_s', 0)} °/s  •  "
                    f"Muñeca: {s.get('muneca', 'DERECHA')}"
                )

                filas.append(
                    ft.Container(
                        padding=12,
                        border_radius=10,
                        bgcolor=BG_SUBCARD,
                        border=ft.Border.all(1, BORDER_SUBTLE),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Column(
                                    spacing=3,
                                    expand=True,
                                    controls=[
                                        ft.Row(
                                            spacing=10,
                                            controls=[
                                                ft.Text(
                                                    s.get("actividad", "Actividad"),
                                                    size=13,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ACCENT_CYAN,
                                                ),
                                                ft.Text(
                                                    s.get("fecha_hora", ""),
                                                    size=12,
                                                    color=TEXT_MUTED,
                                                ),
                                            ],
                                        ),
                                        ft.Text(rango_txt, size=12, color="#F1F5F9"),
                                        ft.Text(metricas_txt, size=11, color=TEXT_MUTED),
                                        ft.Text(
                                            f"Nota clínica: {nota_actual}" if nota_actual else "Sin nota clínica",
                                            size=11,
                                            italic=not bool(nota_actual),
                                            color=ACCENT_AMBER if nota_actual else TEXT_MUTED,
                                        ),
                                    ],
                                ),
                                ft.Row(
                                    spacing=2,
                                    controls=[
                                        ft.IconButton(
                                            icon=ft.Icons.EDIT_NOTE,
                                            tooltip="Añadir / editar nota clínica",
                                            icon_color=ACCENT_CYAN,
                                            on_click=lambda e, sid=id_ses, nt=nota_actual: self._abrir_dialogo_nota(
                                                sid, nt
                                            ),
                                        ),
                                        ft.IconButton(
                                            icon=ft.Icons.DELETE_OUTLINE,
                                            tooltip="Eliminar sesión",
                                            icon_color=ACCENT_RED,
                                            on_click=lambda e, sid=id_ses: self._on_eliminar_sesion(sid),
                                        ),
                                    ],
                                ),
                            ],
                        ),
                    )
                )

        self.lista_sesiones_ui.controls = filas
    def _abrir_dialogo_nota(self, id_sesion: str, nota_actual: str):
        """Abre un diálogo modal para editar las observaciones clínicas de una sesión."""
        campo_nota = ft.TextField(
            label="Observaciones del terapeuta",
            value=nota_actual,
            multiline=True,
            min_lines=3,
            max_lines=5,
            autofocus=True,
        )

        def cerrar(e):
            dlg.open = False
            self.page.update()

        def guardar(e):
            RegistradorClinico.actualizar_nota_sesion(
                self.paciente_seleccionado, id_sesion, campo_nota.value or ""
            )
            dlg.open = False
            self._refrescar_datos()
            self.page.update()

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Nota clínica de la sesión"),
            content=campo_nota,
            actions=[
                ft.TextButton("Cancelar", on_click=cerrar),
                ft.FilledButton(
                    "Guardar nota",
                    style=ft.ButtonStyle(bgcolor=ACCENT_CYAN, color="#0D1117"),
                    on_click=guardar,
                ),
            ],
        )
        self.page.overlay.append(dlg)
        dlg.open = True
        self.page.update()

    def _on_eliminar_sesion(self, id_sesion: str):
        """Elimina una sesión del historial y actualiza la tabla."""
        if RegistradorClinico.eliminar_sesion(self.paciente_seleccionado, id_sesion):
            self._refrescar_datos()
            self.page.update()

    def _on_cambiar_paciente(self, e):
        """Cambia el paciente consultado."""
        self.paciente_seleccionado = self.dd_paciente.value or "Sin perfil"
        self.txt_estado_export.value = ""
        self._refrescar_datos()
        self.page.update()

    def _on_cambiar_filtro_actividad(self, e):
        """Filtra el historial por actividad."""
        self.filtro_actividad = self.dd_actividad.value or "TODAS"
        self._refrescar_datos()
        self.page.update()

    def _on_refrescar(self, e):
        """Recarga los datos desde disco."""
        self._refrescar_datos()
        self.page.update()

    async def _on_exportar_csv(self, e):
        """Exporta las sesiones visibles a un archivo CSV."""
        sesiones = self._obtener_sesiones_filtradas()
        if not sesiones:
            self.txt_estado_export.value = "No hay sesiones para exportar."
            self.txt_estado_export.color = ACCENT_AMBER
            self.page.update()
            return

        def _dialogo() -> str:
            raiz = Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            ruta = filedialog.asksaveasfilename(
                title="Exportar historial clínico a CSV",
                defaultextension=".csv",
                initialfile=f"Historial_{self.paciente_seleccionado}.csv",
                filetypes=[("Archivo CSV (Excel)", "*.csv")],
            )
            raiz.destroy()
            return ruta

        ruta_csv = await asyncio.to_thread(_dialogo)
        if ruta_csv:
            ok, msg = RegistradorClinico.exportar_csv(sesiones, ruta_csv)
            self.txt_estado_export.value = msg
            self.txt_estado_export.color = ACCENT_GREEN if ok else ACCENT_RED
            self.page.update()

    async def _on_exportar_json(self, e):
        """Exporta las sesiones visibles y el resumen evolutivo a JSON."""
        sesiones = self._obtener_sesiones_filtradas()
        if not sesiones:
            self.txt_estado_export.value = "No hay sesiones para exportar."
            self.txt_estado_export.color = ACCENT_AMBER
            self.page.update()
            return

        def _dialogo() -> str:
            raiz = Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            ruta = filedialog.asksaveasfilename(
                title="Exportar informe clínico a JSON",
                defaultextension=".json",
                initialfile=f"Informe_{self.paciente_seleccionado}.json",
                filetypes=[("Informe JSON", "*.json")],
            )
            raiz.destroy()
            return ruta

        ruta_json = await asyncio.to_thread(_dialogo)
        if ruta_json:
            ok, msg = RegistradorClinico.exportar_json(self.paciente_seleccionado, sesiones, ruta_json)
            self.txt_estado_export.value = msg
            self.txt_estado_export.color = ACCENT_GREEN if ok else ACCENT_RED
            self.page.update()
