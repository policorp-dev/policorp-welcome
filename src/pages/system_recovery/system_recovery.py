from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from i18n import _

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk


_UI_FILE = str(Path(__file__).with_name("system_recovery.ui"))
_BURNRECOVER_DESKTOP = Path("/usr/share/applications/burnrecover.desktop")


def _burnrecover_is_running() -> bool:
    try:
        result = subprocess.run(
            ["pgrep", "-f", "burnrecover"],
            capture_output=True,
            check=False,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def _launch_burnrecover() -> None:
    if _burnrecover_is_running():
        return

    desktop_error: GLib.Error | None = None
    if _BURNRECOVER_DESKTOP.is_file():
        try:
            desktop_app = Gio.DesktopAppInfo.new_from_filename(
                str(_BURNRECOVER_DESKTOP)
            )
            if desktop_app is not None and desktop_app.launch([], None):
                return
        except GLib.Error as error:
            desktop_error = error

    executable = shutil.which("burnrecover")
    if executable is not None:
        subprocess.Popen([executable], start_new_session=True)
        return

    if desktop_error is not None:
        raise desktop_error
    raise FileNotFoundError(
        _("O aplicativo Burnrecover não está disponível neste sistema.")
    )


@Gtk.Template(filename=_UI_FILE)
class SystemRecoveryPage(Gtk.Box):
    __gtype_name__ = "SystemRecoveryPage"

    learn_more_button: Gtk.Button = Gtk.Template.Child()
    create_recovery_button: Gtk.Button = Gtk.Template.Child()

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.init_template()
        self.learn_more_button.connect("clicked", self.on_learn_more_clicked)
        self.create_recovery_button.connect(
            "clicked", self.on_create_recovery_clicked
        )

    def on_learn_more_clicked(self, *_args: object) -> None:
        body = "\n\n".join(
            (
                _(
                    "A mídia de recuperação é um Pen Drive USB que permite fazer uma "
                    "reinstalação de fábrica caso o sistema pare de funcionar corretamente."
                ),
                _(
                    "Antes de iniciar, use um Pen Drive USB vazio e mantenha o "
                    "computador conectado à energia durante o processo."
                ),
                _("Após a criação, mantenha essa mídia em um local seguro para futuras emergências."),
            )
        )
        root = self.get_root()
        parent = root if isinstance(root, Gtk.Window) else None
        dialog = Adw.MessageDialog.new(parent, _("Sobre a Mídia de Recuperação"), body)
        dialog.add_response("understood", _("Entendi"))
        dialog.set_default_response("understood")
        dialog.set_close_response("understood")
        dialog.present()

    def on_create_recovery_clicked(self, *_args: object) -> None:
        try:
            _launch_burnrecover()
        except (OSError, GLib.Error) as error:
            root = self.get_root()
            parent = root if isinstance(root, Gtk.Window) else None
            dialog = Adw.MessageDialog.new(
                parent, _("Não foi possível iniciar o Burnrecover."), str(error)
            )
            dialog.add_response("close", _("Fechar"))
            dialog.set_default_response("close")
            dialog.set_close_response("close")
            dialog.present()


def build() -> Gtk.Widget:
    return SystemRecoveryPage()