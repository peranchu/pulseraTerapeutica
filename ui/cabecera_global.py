"""
Cabecera global de la aplicación (ui/cabecera_global.py).

Gestiona la navegación entre las pestañas principales ('Calibración', 'Actividades'
e 'Historial'), la selección y borrado de perfiles de pacientes, el indicador de
batería filtrada de la pulsera y el distintivo de estado de conexión BLE alineados
en una única barra superior.
"""

import flet as ft
from core.perfiles import GestorPerfiles

BG_CARD       = "#161B22"
BG_SUBCARD    = "#0D1117"
BORDER_SUBTLE = "#30363D"
ACCENT_CYAN   = "#38BDF8"
ACCENT_AMBER  = "#FBBF24"
ACCENT_GREEN  = "#34D399"
ACCENT_RED    = "#F87171"
TEXT_MUTED    = "#8B949E"


class CabeceraGlobal:
    """Barra superior persistente con navegación a la izquierda y estado a la derecha."""

    def __init__(self, page: ft.Page, cinematica, al_cambiar_perfil=None, al_cambiar_vista=None):
        """Inicializa controles de navegación, selector de perfiles y estado BLE."""
        self.page = page
        self.cinematica = cinematica
        self.al_cambiar_perfil = al_cambiar_perfil
        self.al_cambiar_vista = al_cambiar_vista
        self.paciente_actual = "Sin perfil"
        self._historial_bateria = []
        self._ultimo_pct_mostrado = None

        self.dd_perfiles = ft.Dropdown(
            label="Paciente activo",
            width=185,
            height=42,
            border_color=BORDER_SUBTLE,
            text_size=13,
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=4),
            options=[ft.dropdown.Option(p) for p in GestorPerfiles.listar()],
            on_select=self._on_perfil_seleccionado,
        )

        self.btn_borrar_perfil = ft.IconButton(
            icon=ft.Icons.DELETE_OUTLINE,
            icon_color=ACCENT_RED,
            icon_size=20,
            tooltip="Eliminar perfil seleccionado",
            disabled=True,
            on_click=self._confirmar_borrado,
        )

        self.tabs_navegacion = ft.SegmentedButton(
            selected=["calibracion"],
            on_change=self._on_vista_cambiada,
            segments=[
                ft.Segment(
                    value="calibracion",
                    label=ft.Text("Calibración"),
                    icon=ft.Icon(ft.Icons.TUNE, size=16),
                ),
                ft.Segment(
                    value="juegos",
                    label=ft.Text("Actividades"),
                    icon=ft.Icon(ft.Icons.MUSIC_NOTE, size=16),
                ),
                ft.Segment(
                    value="historial",
                    label=ft.Text("Historial"),
                    icon=ft.Icon(ft.Icons.ASSESSMENT, size=16),
                ),
            ],
        )

        self.txt_bateria = ft.Text("--%", size=13, weight=ft.FontWeight.BOLD, font_family="Consolas")
        self.icono_bat = ft.Icon(ft.Icons.BATTERY_UNKNOWN, color=TEXT_MUTED, size=18)

        self.barras_bat = [
            ft.Container(width=4, height=10, border_radius=1, bgcolor=BORDER_SUBTLE)
            for _ in range(4)
        ]
        self.medidor_pila = ft.Row(
            visible=False,
            spacing=2,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    padding=2,
                    border_radius=3,
                    border=ft.Border.all(1.5, TEXT_MUTED),
                    content=ft.Row(controls=self.barras_bat, spacing=2, tight=True),
                ),
                ft.Container(width=2, height=6, border_radius=1, bgcolor=TEXT_MUTED),
            ],
        )

        self.badge_estado = ft.Container(
            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            border_radius=20,
            bgcolor="#21262D",
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.CIRCLE, size=10, color=TEXT_MUTED),
                    ft.Text("Desconectado", size=12, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ],
                spacing=6,
                tight=True,
            ),
        )
    def construir(self) -> ft.Container:
        """Ensambla y devuelve la cabecera global en una única fila horizontal."""
        grupo_izquierdo = ft.Row(
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.WATCH, color=ACCENT_CYAN, size=24),
                ft.Text("PULSERA MUSICOTERAPIA", size=14, weight=ft.FontWeight.BOLD),
                self.tabs_navegacion,
            ],
        )

        grupo_derecho = ft.Row(
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row([self.dd_perfiles, self.btn_borrar_perfil], spacing=2, tight=True),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                    border_radius=8,
                    bgcolor=BG_SUBCARD,
                    border=ft.Border.all(1, BORDER_SUBTLE),
                    content=ft.Row([self.icono_bat, self.medidor_pila, self.txt_bateria], spacing=6, tight=True),
                ),
                self.badge_estado,
            ],
        )

        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=14, vertical=8),
            border_radius=12,
            bgcolor=BG_CARD,
            border=ft.Border.all(1, BORDER_SUBTLE),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[grupo_izquierdo, grupo_derecho],
            ),
        )

    def refrescar_lista_perfiles(self, seleccionar: str = None):
        """Actualiza el desplegable de pacientes activos tras guardar o borrar un perfil."""
        self.dd_perfiles.options = [ft.dropdown.Option(p) for p in GestorPerfiles.listar()]
        if seleccionar:
            self.dd_perfiles.value = seleccionar
            self.paciente_actual = seleccionar
            self.btn_borrar_perfil.disabled = False
        else:
            self.dd_perfiles.value = None
            self.paciente_actual = "Sin perfil"
            self.btn_borrar_perfil.disabled = True

    def _on_perfil_seleccionado(self, e):
        """Carga los parámetros cinemáticos del paciente seleccionado."""
        nombre = self.dd_perfiles.value
        if nombre and GestorPerfiles.cargar(nombre, self.cinematica):
            self.paciente_actual = nombre
            self.btn_borrar_perfil.disabled = False
            if self.al_cambiar_perfil:
                self.al_cambiar_perfil(nombre)
            self.page.update()

    def _confirmar_borrado(self, e):
        """Muestra confirmación modal antes de eliminar el perfil de paciente seleccionado."""
        nombre = self.dd_perfiles.value
        if not nombre:
            return

        def cerrar_dialogo(e):
            dialogo.open = False
            self.page.update()

        def ejecutar_borrado(e):
            if GestorPerfiles.eliminar(nombre):
                self.refrescar_lista_perfiles(seleccionar=None)
                if self.al_cambiar_perfil:
                    self.al_cambiar_perfil("")
            dialogo.open = False
            self.page.update()

        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Eliminar perfil"),
            content=ft.Text(f"¿Seguro que quieres borrar permanentemente el perfil de «{nombre}»?"),
            actions=[
                ft.TextButton("Cancelar", on_click=cerrar_dialogo),
                ft.FilledButton(
                    "Eliminar",
                    style=ft.ButtonStyle(bgcolor=ACCENT_RED, color="#0D1117"),
                    on_click=ejecutar_borrado,
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        self.page.overlay.append(dialogo)
        dialogo.open = True
        self.page.update()

    def _on_vista_cambiada(self, e):
        """Notifica a `main.py` el cambio de pestaña superior."""
        if self.al_cambiar_vista and e.control.selected:
            vista = list(e.control.selected)[0]
            self.al_cambiar_vista(vista)

    def actualizar_estado_ble(self, conectado: bool):
        """Actualiza el indicador visual de enlace Bluetooth."""
        if conectado:
            self.badge_estado.bgcolor = "#0F291E"
            self.badge_estado.content.controls[0].color = ACCENT_GREEN
            self.badge_estado.content.controls[1].value = "Conectado"
            self.badge_estado.content.controls[1].color = ACCENT_GREEN
        else:
            self._historial_bateria.clear()
            self._ultimo_pct_mostrado = None
            self.badge_estado.bgcolor = "#21262D"
            self.badge_estado.content.controls[0].color = TEXT_MUTED
            self.badge_estado.content.controls[1].value = "Desconectado"
            self.badge_estado.content.controls[1].color = TEXT_MUTED
            self.icono_bat.visible = True
            self.medidor_pila.visible = False
            self.txt_bateria.value = "--%"

    def actualizar_bateria(self, porcentaje: int, cargando: bool):
        """Suaviza la lectura de batería y actualiza la pila gráfica."""
        self._historial_bateria.append(porcentaje)
        if len(self._historial_bateria) > 100:
            self._historial_bateria.pop(0)

        promedio = sum(self._historial_bateria) / len(self._historial_bateria)

        if self._ultimo_pct_mostrado is None:
            self._ultimo_pct_mostrado = round(promedio)
        elif abs(promedio - self._ultimo_pct_mostrado) >= 1.2:
            self._ultimo_pct_mostrado = round(promedio)

        pct_estable = self._ultimo_pct_mostrado

        self.icono_bat.visible = False
        self.medidor_pila.visible = True

        if cargando:
            color = ACCENT_CYAN
            activas = 4
            self.txt_bateria.value = f"{pct_estable}% ⚡"
        else:
            if pct_estable <= 20:
                color = ACCENT_RED
            elif pct_estable <= 45:
                color = ACCENT_AMBER
            else:
                color = ACCENT_GREEN

            if pct_estable >= 80:
                activas = 4
            elif pct_estable >= 55:
                activas = 3
            elif pct_estable >= 30:
                activas = 2
            elif pct_estable > 8:
                activas = 1
            else:
                activas = 0

            self.txt_bateria.value = f"{pct_estable}%"

        self.medidor_pila.controls[0].border = ft.Border.all(1.5, color)
        self.medidor_pila.controls[1].bgcolor = color
        for i, barra in enumerate(self.barras_bat):
            barra.bgcolor = color if i < activas else "#21262D"
