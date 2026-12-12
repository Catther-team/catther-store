"""Peças visuais: cartões, grade responsiva e banner de destaque."""

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                             QPushButton, QSizePolicy, QVBoxLayout, QWidget)

# palette(...) faz as cores acompanharem o esquema de cores do Plasma.
ESTILO = """
QFrame#cartao, QFrame#miniatura {
    background: palette(button); border: 1px solid palette(mid); border-radius: 8px;
}
QFrame#cartao:hover, QFrame#cartao:focus, QFrame#miniatura:hover,
QFrame#miniatura:focus, QFrame#miniatura[ativo="true"] {
    border: 2px solid palette(highlight);
}
QFrame#fonte {
    background: palette(button); border: 1px solid palette(mid); border-radius: 8px;
}
QFrame#destaque { background: palette(alternate-base); border-radius: 12px; }
QFrame#lateral { background: palette(alternate-base); }
QFrame#lateral QToolButton {
    border: none; border-radius: 6px; padding: 8px 2px;
}
QFrame#lateral QToolButton:hover { background: palette(button); }
QFrame#lateral QToolButton:checked {
    background: palette(button); border-left: 3px solid palette(highlight);
}
QLabel#titulo { font-size: 22pt; font-weight: 600; }
QLabel#secao { font-size: 14pt; font-weight: 600; }
QLabel#nome { font-weight: 600; }
"""


def rotulo(texto, nome="", quebra=False):
    """QLabel em texto puro (dados do catálogo nunca viram HTML aqui)."""
    r = QLabel()
    r.setTextFormat(Qt.TextFormat.PlainText)
    r.setText(texto)
    r.setWordWrap(quebra)
    if nome:
        r.setObjectName(nome)
    return r


class Clicavel(QFrame):
    clicado = pyqtSignal()

    def __init__(self, nome, parent=None):
        super().__init__(parent)
        self.setObjectName(nome)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def mouseReleaseEvent(self, evento):
        if (evento.button() == Qt.MouseButton.LeftButton
                and self.rect().contains(evento.position().toPoint())):
            self.clicado.emit()

    def keyPressEvent(self, evento):
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicado.emit()
        else:
            super().keyPressEvent(evento)


class Cartao(Clicavel):
    LARGURA = 176

    def __init__(self, app, imagens, estado):
        super().__init__("cartao")
        self.setFixedSize(self.LARGURA, 236)
        self.setToolTip(app.resumo)
        self.setAccessibleName(app.nome)
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(14, 18, 14, 12)
        icone = QLabel()
        imagens.icone(icone, app, 80)
        caixa.addWidget(icone, alignment=Qt.AlignmentFlag.AlignHCenter)
        caixa.addStretch()
        nome = rotulo("", "nome")
        nome.setText(nome.fontMetrics().elidedText(
            app.nome, Qt.TextElideMode.ElideRight, self.LARGURA - 44))
        caixa.addWidget(nome)
        resumo = rotulo(app.resumo, quebra=True)
        resumo.setFixedHeight(resumo.fontMetrics().lineSpacing() * 2)
        resumo.setAlignment(Qt.AlignmentFlag.AlignTop)
        resumo.setEnabled(False)
        caixa.addWidget(resumo)
        caixa.addSpacing(6)
        caixa.addWidget(rotulo(estado))


class Grade(QWidget):
    """Grade que muda o número de colunas conforme a largura da janela."""

    def __init__(self, linhas_max=0):
        super().__init__()
        self.linhas_max = linhas_max
        self.cartoes = []
        self.colunas = 0
        self.layout_grade = QGridLayout(self)
        self.layout_grade.setContentsMargins(0, 0, 0, 0)
        self.layout_grade.setSpacing(14)
        self.layout_grade.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def preencher(self, cartoes):
        for antigo in self.cartoes:
            self.layout_grade.removeWidget(antigo)
            antigo.hide()
            antigo.deleteLater()
        self.cartoes = cartoes
        self.colunas = 0
        self._organizar()

    def _organizar(self):
        colunas = max(1, (self.width() + 14) // (Cartao.LARGURA + 14))
        if colunas == self.colunas:
            return
        self.colunas = colunas
        limite = colunas * self.linhas_max if self.linhas_max else len(self.cartoes)
        for i, cartao in enumerate(self.cartoes):
            self.layout_grade.removeWidget(cartao)
            cartao.setParent(self)
            cartao.setVisible(i < limite)
            if i < limite:
                self.layout_grade.addWidget(cartao, i // colunas, i % colunas)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._organizar()


class Destaque(QWidget):
    """Banner rotativo com miniaturas, como na página inicial das lojas."""

    abrir = pyqtSignal(object)

    def __init__(self, imagens):
        super().__init__()
        self.imagens = imagens
        self.apps = []
        self.atual = 0
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(0, 0, 0, 0)

        banner = QFrame()
        banner.setObjectName("destaque")
        banner.setMinimumHeight(240)
        linha = QHBoxLayout(banner)
        linha.setContentsMargins(36, 24, 48, 24)
        textos = QVBoxLayout()
        textos.addStretch()
        self.titulo = rotulo("", "titulo", quebra=True)
        self.resumo = rotulo("", quebra=True)
        textos.addWidget(self.titulo)
        textos.addWidget(self.resumo)
        textos.addSpacing(12)
        botao = QPushButton("Ver detalhes")
        botao.clicked.connect(lambda: self.abrir.emit(self.apps[self.atual]))
        textos.addWidget(botao, alignment=Qt.AlignmentFlag.AlignLeft)
        textos.addStretch()
        linha.addLayout(textos, 1)
        self.icone = QLabel()
        linha.addWidget(self.icone)
        caixa.addWidget(banner)

        self.faixa = QHBoxLayout()
        self.faixa.setSpacing(10)
        caixa.addLayout(self.faixa)
        self.miniaturas = []

        self.relogio = QTimer(self)
        self.relogio.setInterval(6000)
        self.relogio.timeout.connect(
            lambda: self.mostrar((self.atual + 1) % len(self.apps)))

    def preencher(self, apps):
        self.relogio.stop()
        for antiga in self.miniaturas:
            antiga.hide()
            antiga.deleteLater()
        self.miniaturas = []
        self.apps = apps[:5]
        self.setVisible(bool(self.apps))
        for i, app in enumerate(self.apps):
            mini = Clicavel("miniatura")
            mini.setFixedHeight(64)
            mini.setMinimumWidth(60)
            mini.setAccessibleName(app.nome)
            mini.setToolTip(app.nome)
            linha = QHBoxLayout(mini)
            icone = QLabel()
            self.imagens.icone(icone, app, 40)
            linha.addWidget(icone, alignment=Qt.AlignmentFlag.AlignCenter)
            mini.clicado.connect(lambda i=i: self.mostrar(i))
            self.faixa.addWidget(mini)
            self.miniaturas.append(mini)
        if self.apps:
            self.mostrar(0)
            self.relogio.start()

    def mostrar(self, indice):
        self.atual = indice
        app = self.apps[indice]
        self.titulo.setText(app.nome)
        self.resumo.setText(app.resumo)
        # QLabel novo a cada troca: um download atrasado não troca o ícone errado.
        novo = QLabel()
        self.imagens.icone(novo, app, 144)
        self.icone.parentWidget().layout().replaceWidget(self.icone, novo)
        self.icone.hide()
        self.icone.deleteLater()
        self.icone = novo
        for i, mini in enumerate(self.miniaturas):
            mini.setProperty("ativo", i == indice)
            mini.style().unpolish(mini)
            mini.style().polish(mini)
