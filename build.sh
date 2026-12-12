"""Ícones e capturas de tela, com cache em disco para as imagens remotas."""

import os

from PyQt6.QtCore import QObject, QStandardPaths, Qt, QUrl
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtNetwork import (QNetworkAccessManager, QNetworkDiskCache,
                             QNetworkReply, QNetworkRequest)


class Imagens(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rede = QNetworkAccessManager(self)
        cache = QNetworkDiskCache(self)
        pasta = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.CacheLocation)
        cache.setCacheDirectory(os.path.join(pasta, "imagens"))
        self.rede.setCache(cache)

    def icone(self, rotulo, app, tamanho):
        """Coloca o ícone do app em um QLabel."""
        rotulo.setFixedSize(tamanho, tamanho)
        rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if app.icone_arquivo and os.path.isfile(app.icone_arquivo):
            self._aplicar(rotulo, QIcon(app.icone_arquivo).pixmap(tamanho, tamanho))
            return
        if app.icone_tema and QIcon.hasThemeIcon(app.icone_tema):
            self._aplicar(rotulo, QIcon.fromTheme(app.icone_tema).pixmap(tamanho, tamanho))
            return
        reserva = QIcon.fromTheme("application-x-executable")
        self._aplicar(rotulo, reserva.pixmap(tamanho, tamanho))
        if app.icone_url:
            self.baixar(rotulo, app.icone_url, tamanho, tamanho)

    def baixar(self, rotulo, url, largura, altura):
        endereco = QUrl(url)
        if endereco.scheme() not in ("http", "https"):
            return
        pedido = QNetworkRequest(endereco)
        pedido.setAttribute(
            QNetworkRequest.Attribute.CacheLoadControlAttribute,
            QNetworkRequest.CacheLoadControl.PreferCache)
        pedido.setTransferTimeout(15000)
        resposta = self.rede.get(pedido)
        # A resposta passa a ser filha do rótulo: se o rótulo for destruído
        # (troca de página), o download é cancelado e o callback nunca roda.
        resposta.setParent(rotulo)

        def pronto():
            erro = resposta.error()
            dados = resposta.readAll()
            resposta.deleteLater()
            if erro != QNetworkReply.NetworkError.NoError:
                return
            imagem = QPixmap()
            if imagem.loadFromData(dados):
                self._aplicar(rotulo, imagem.scaled(
                    largura, altura, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))

        resposta.finished.connect(pronto)

    @staticmethod
    def _aplicar(rotulo, imagem):
        if not imagem.isNull():
            rotulo.setPixmap(imagem)
