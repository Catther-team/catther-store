import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from . import APP_ID, __version__
from .janela import Janela


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("kloja")
    app.setApplicationDisplayName("KLoja")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(APP_ID)  # ícone correto na barra de tarefas (Wayland)
    app.setWindowIcon(QIcon.fromTheme(APP_ID))
    if QIcon.themeName() in ("", "hicolor"):
        QIcon.setThemeName("breeze")

    abrir_id, biblioteca = "", False
    for argumento in app.arguments()[1:]:
        if argumento == "--biblioteca":
            biblioteca = True
        elif argumento.startswith("appstream:"):  # links appstream://id
            abrir_id = argumento.removeprefix("appstream:").strip("/")

    janela = Janela(abrir_id, biblioteca)
    janela.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
