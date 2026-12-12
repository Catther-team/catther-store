"""Janela principal da loja."""

import threading

from PyQt6.QtCore import QEvent, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QGridLayout,
                             QHBoxLayout,
                             QLabel, QLineEdit, QMainWindow, QMessageBox,
                             QProgressBar, QPushButton, QScrollArea,
                             QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from . import __version__, catalogo, sistema
from .imagens import Imagens
from .widgets import ESTILO, Cartao, Destaque, Grade, rotulo

APPS_DESTAQUE = ["kdenlive", "krita", "vlc", "gimp", "inkscape", "blender",
                 "libreoffice-writer", "audacity", "obs-studio", "okular",
                 "kate", "elisa", "gwenview", "thunderbird"]
JOGOS_DESTAQUE = ["supertuxkart", "0ad", "supertux", "kpat", "kmines",
                  "xonotic", "minetest", "luanti", "frozen-bubble", "ksudoku"]
CATEGORIAS = [("Todos", ""), ("Internet", "Network"), ("Escritório", "Office"),
              ("Gráficos", "Graphics"), ("Multimídia", "AudioVideo"),
              ("Programação", "Development"), ("Utilitários", "Utility"),
              ("Educação", "Education"), ("Sistema", "System")]
POR_PAGINA = 60


def pagina_rolavel():
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    corpo = QWidget()
    caixa = QVBoxLayout(corpo)
    caixa.setContentsMargins(32, 20, 32, 28)
    caixa.setSpacing(14)
    area.setWidget(corpo)
    return area, caixa


def esvaziar(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            esvaziar(item.layout())
            item.layout().deleteLater()


class Janela(QMainWindow):
    carregado = pyqtSignal(object)        # dicionário com o resultado
    fp_atualizacoes = pyqtSignal(object)  # chega depois: consulta a rede

    def __init__(self, abrir_id="", biblioteca=False):
        super().__init__()
        self.setWindowTitle("KLoja")
        self.resize(1120, 780)
        self.setMinimumSize(720, 520)
        self.imagens = Imagens(self)
        self.apps, self.instalados, self.atualizaveis = [], set(), set()
        self.transacao = None
        self.limpando = False
        self.fila = []  # próximas etapas de uma operação em várias partes
        self.geracao = 0
        self.fp_instalados, self.fp_atualizaveis = set(), set()
        self.fp_estado = (False, None)
        self.sessao_nova = False  # Flatpak recém-instalado: pede novo login
        self.app_aberto = None
        self.pendente = (abrir_id, biblioteca)
        self.secao = "inicio"
        self.categoria = ""
        self.limite = POR_PAGINA
        self._montar()
        self.carregado.connect(self._ao_carregar)
        self.fp_atualizacoes.connect(self._ao_atualizacoes_fp)
        self.setStyleSheet(ESTILO)
        self.recarregar()

    # ----- montagem -----------------------------------------------------
    def _montar(self):
        central = QWidget()
        self.setCentralWidget(central)
        tudo = QVBoxLayout(central)
        tudo.setContentsMargins(0, 0, 0, 0)
        tudo.setSpacing(0)

        topo = QHBoxLayout()
        topo.setContentsMargins(10, 8, 10, 8)
        self.voltar = QToolButton()
        self.voltar.setIcon(QIcon.fromTheme("go-previous"))
        self.voltar.setToolTip("Voltar (Alt+←)")
        self.voltar.setAutoRaise(True)
        self.voltar.clicked.connect(self.voltar_pagina)
        self.voltar.setEnabled(False)
        topo.addWidget(self.voltar)
        topo.addStretch(1)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar apps e jogos")
        self.busca.setClearButtonEnabled(True)
        self.busca.addAction(QIcon.fromTheme("edit-find"),
                             QLineEdit.ActionPosition.LeadingPosition)
        self.busca.setMaximumWidth(520)
        self.busca.setMinimumHeight(32)
        topo.addWidget(self.busca, 4)
        topo.addStretch(1)
        self.atualizar_catalogo = QToolButton()
        self.atualizar_catalogo.setIcon(QIcon.fromTheme("view-refresh"))
        self.atualizar_catalogo.setToolTip("Atualizar catálogo (F5)")
        self.atualizar_catalogo.setAutoRaise(True)
        self.atualizar_catalogo.clicked.connect(
            lambda: self.iniciar_transacao("catalogo"))
        topo.addWidget(self.atualizar_catalogo)
        tudo.addLayout(topo)

        meio = QHBoxLayout()
        meio.setSpacing(0)
        tudo.addLayout(meio, 1)

        lateral = QFrame()
        lateral.setObjectName("lateral")
        lateral.setFixedWidth(92)
        coluna = QVBoxLayout(lateral)
        coluna.setContentsMargins(6, 6, 6, 6)
        self.botoes = {}
        grupo = QButtonGroup(self)
        for chave, texto, icone in [
                ("inicio", "Início", "go-home"),
                ("apps", "Apps", "applications-all"),
                ("jogos", "Jogos", "applications-games"),
                (None, "", ""),
                ("biblioteca", "Biblioteca", "folder-download"),
                ("fontes", "Fontes", "preferences-system-network"),
                ("ajuda", "Ajuda", "help-about")]:
            if chave is None:
                coluna.addStretch()
                continue
            botao = QToolButton()
            botao.setText(texto)
            botao.setIcon(QIcon.fromTheme(icone))
            botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            botao.setFixedWidth(80)
            if chave == "ajuda":
                botao.clicked.connect(self.ajuda)
            else:
                botao.setCheckable(True)
                grupo.addButton(botao)
                botao.clicked.connect(lambda _=False, c=chave: self.ir(c))
            coluna.addWidget(botao)
            self.botoes[chave] = botao
        meio.addWidget(lateral)

        self.pilha = QStackedWidget()
        meio.addWidget(self.pilha, 1)

        self.pagina_inicio, caixa = pagina_rolavel()
        caixa.addWidget(rotulo("Início", "titulo"))
        self.aviso = rotulo("Carregando o catálogo…", quebra=True)
        caixa.addWidget(self.aviso)
        self.destaque = Destaque(self.imagens)
        self.destaque.abrir.connect(self.detalhes)
        self.destaque.hide()
        caixa.addWidget(self.destaque)
        self.titulo_apps = rotulo("Apps em destaque", "secao")
        self.grade_apps = Grade(linhas_max=2)
        self.titulo_jogos = rotulo("Jogos em destaque", "secao")
        self.grade_jogos = Grade(linhas_max=1)
        for w in (self.titulo_apps, self.grade_apps,
                  self.titulo_jogos, self.grade_jogos):
            caixa.addWidget(w)
        caixa.addStretch()

        self.pagina_lista, caixa = pagina_rolavel()
        self.titulo_lista = rotulo("", "titulo")
        caixa.addWidget(self.titulo_lista)
        self.filtros = QWidget()
        linha = QGridLayout(self.filtros)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.grupo_categorias = QButtonGroup(self)
        for i, (texto, chave) in enumerate(CATEGORIAS):
            botao = QPushButton(texto)
            botao.setCheckable(True)
            botao.setChecked(not chave)
            botao.clicked.connect(lambda _=False, c=chave: self.filtrar(c))
            self.grupo_categorias.addButton(botao)
            linha.addWidget(botao, *divmod(i, 5))
        caixa.addWidget(self.filtros)
        self.contagem = rotulo("")
        caixa.addWidget(self.contagem)
        self.grade_lista = Grade()
        caixa.addWidget(self.grade_lista)
        self.mais = QPushButton("Mostrar mais")
        self.mais.clicked.connect(self.mostrar_mais)
        caixa.addWidget(self.mais, alignment=Qt.AlignmentFlag.AlignHCenter)
        caixa.addStretch()

        self.pagina_biblioteca, caixa = pagina_rolavel()
        caixa.addWidget(rotulo("Biblioteca", "titulo"))
        cabecalho = QHBoxLayout()
        self.titulo_atualizacoes = rotulo("", "secao")
        cabecalho.addWidget(self.titulo_atualizacoes)
        cabecalho.addStretch()
        self.atualizar_todos = QPushButton(
            QIcon.fromTheme("system-software-update"), "Atualizar todos os apps")
        self.atualizar_todos.clicked.connect(self._atualizar_todos)
        cabecalho.addWidget(self.atualizar_todos)
        caixa.addLayout(cabecalho)
        self.grade_atualizacoes = Grade()
        caixa.addWidget(self.grade_atualizacoes)
        self.titulo_instalados = rotulo("Instalados", "secao")
        caixa.addWidget(self.titulo_instalados)
        self.grade_instalados = Grade()
        caixa.addWidget(self.grade_instalados)
        caixa.addStretch()

        self.pagina_fontes, self.caixa_fontes = pagina_rolavel()
        self.pagina_detalhes, self.caixa_detalhes = pagina_rolavel()

        for pagina in (self.pagina_inicio, self.pagina_lista,
                       self.pagina_biblioteca, self.pagina_fontes,
                       self.pagina_detalhes):
            self.pilha.addWidget(pagina)

        self.barra = QWidget()
        linha = QHBoxLayout(self.barra)
        linha.setContentsMargins(14, 6, 14, 8)
        self.texto_barra = rotulo("")
        linha.addWidget(self.texto_barra)
        self.progresso = QProgressBar()
        linha.addWidget(self.progresso, 1)
        self.barra.hide()
        tudo.addWidget(self.barra)

        self.espera = QTimer(self)
        self.espera.setSingleShot(True)
        self.espera.setInterval(250)
        self.espera.timeout.connect(self.pesquisar)
        self.busca.textChanged.connect(self._busca_mudou)
        QShortcut(QKeySequence.StandardKey.Find, self, self.busca.setFocus)
        QShortcut(QKeySequence.StandardKey.Quit, self, self.close)
        QShortcut(QKeySequence("F5"), self, self.atualizar_catalogo.click)
        QShortcut(QKeySequence("Alt+Left"), self, self.voltar_pagina)
        self.botoes["inicio"].setChecked(True)

    def _busca_mudou(self, _texto):
        if not self.limpando:
            self.espera.start()

    # ----- dados --------------------------------------------------------
    def recarregar(self):
        """Lê catálogo e pacotes em segundo plano para não travar a janela."""
        self.geracao += 1
        geracao = self.geracao

        def tarefa():
            dados = {"geracao": geracao, "erro": "", "apps": [],
                     "instalados": set(), "atualizaveis": set(),
                     "fp_instalados": set(), "fp_estado": (False, None)}
            try:
                dados.update(
                    apps=catalogo.carregar(), instalados=sistema.instalados(),
                    atualizaveis=sistema.atualizaveis(),
                    fp_instalados=sistema.flatpak_instalados(),
                    fp_estado=sistema.flatpak_estado())
            except Exception as erro:  # mostrado ao usuário
                dados["erro"] = str(erro)
            self.carregado.emit(dados)
            # Atualizações do Flatpak vão à rede: chegam depois, sem travar.
            if not dados["erro"] and dados["fp_instalados"]:
                self.fp_atualizacoes.emit((geracao, sistema.flatpak_atualizaveis()))

        threading.Thread(target=tarefa, daemon=True).start()

    def _ao_atualizacoes_fp(self, resultado):
        geracao, atualizaveis = resultado
        if geracao == self.geracao and atualizaveis != self.fp_atualizaveis:
            self.fp_atualizaveis = atualizaveis
            if not self.transacao:
                self._renderizar(manter_rolagem=True)

    def _ao_carregar(self, dados):
        if dados["geracao"] != self.geracao:
            return  # resposta de uma leitura antiga
        apps, erro = dados["apps"], dados["erro"]
        self.apps, self.instalados = apps, dados["instalados"]
        self.atualizaveis = dados["atualizaveis"]
        self.fp_instalados, self.fp_estado = dados["fp_instalados"], dados["fp_estado"]
        self.fp_atualizaveis = set()
        if erro:
            self.aviso.setText("Não foi possível ler o catálogo: " + erro)
        elif not apps:
            self.aviso.setText(
                "O catálogo está vazio. Clique no botão de atualizar, no canto "
                "superior direito, para baixá-lo.")
        self.aviso.setVisible(bool(erro) or not apps)

        por_pacote = {}
        for app in apps:
            if app.pacote:
                por_pacote.setdefault(app.pacote, app)
        destaques = [por_pacote[p] for p in APPS_DESTAQUE if p in por_pacote]
        destaques = destaques or [a for a in apps if not a.jogo][:14]
        jogos = [por_pacote[p] for p in JOGOS_DESTAQUE if p in por_pacote]
        jogos = jogos or [a for a in apps if a.jogo][:10]
        self.destaque.preencher(destaques)
        self.titulo_apps.setVisible(bool(destaques))
        self.titulo_jogos.setVisible(bool(jogos))
        self.grade_apps.preencher(self._cartoes(destaques[5:] or destaques))
        self.grade_jogos.preencher(self._cartoes(jogos))
        self._renderizar()

        abrir_id, biblioteca = self.pendente
        self.pendente = ("", False)
        if abrir_id:
            alvo = next((a for a in apps if abrir_id in
                         (a.id, a.id.removesuffix(".desktop"), a.pacote,
                          a.flatpak_id)), None)
            if alvo:
                self.detalhes(alvo)
            else:
                self.busca.setText(abrir_id)
        elif biblioteca:
            self.ir("biblioteca")

    # ----- de onde veio cada app ----------------------------------------
    def _inst_apt(self, app):
        return app.no_apt and app.pacote in self.instalados

    def _inst_fp(self, app):
        return app.no_flathub and app.flatpak_id in self.fp_instalados

    def _instalado(self, app):
        return self._inst_apt(app) or self._inst_fp(app)

    def _atualizavel(self, app):
        return ((self._inst_apt(app) and app.pacote in self.atualizaveis)
                or (self._inst_fp(app) and app.flatpak_id in self.fp_atualizaveis))

    def _fontes_para_instalar(self, app):
        """Fontes de onde dá para instalar. O Flathub vem primeiro (padrão)."""
        fontes = []
        if app.no_flathub and self.fp_estado == (True, "ativo"):
            fontes.append(("flatpak", "Flathub"))
        if app.no_apt:
            fontes.append(("apt", "Repositórios do sistema (APT)"))
        return fontes

    def _cartoes(self, apps):
        cartoes = []
        for app in apps:
            if self._atualizavel(app):
                estado = "Atualização disponível"
            elif self._instalado(app):
                estado = "✓ Instalado"
            else:
                estado = "Gratuito"
            cartao = Cartao(app, self.imagens, estado)
            cartao.clicado.connect(lambda a=app: self.detalhes(a))
            cartoes.append(cartao)
        return cartoes

    # ----- navegação ----------------------------------------------------
    def ir(self, secao):
        self.secao = secao
        self.limite = POR_PAGINA
        self.app_aberto = None
        self.espera.stop()
        self.limpando = True  # não bloquear sinais: o botão "X" depende deles
        self.busca.clear()
        self.limpando = False
        self.botoes[secao].setChecked(True)
        self._renderizar()

    def voltar_pagina(self):
        if self.app_aberto:
            self.app_aberto = None
            self._renderizar(manter_rolagem=True)
        elif self.busca.text() or self.secao != "inicio":
            self.ir("inicio")

    def pesquisar(self):
        self.app_aberto = None
        self.limite = POR_PAGINA
        self._renderizar()

    def filtrar(self, categoria):
        self.categoria = categoria
        self.limite = POR_PAGINA
        self._renderizar()

    def mostrar_mais(self):
        self.limite += POR_PAGINA
        self._renderizar(manter_rolagem=True)

    def _renderizar(self, manter_rolagem=False):
        texto = self.busca.text().strip()
        if self.app_aberto:
            self._montar_detalhes(self.app_aberto)
            pagina = self.pagina_detalhes
        elif texto or self.secao in ("apps", "jogos"):
            self._montar_lista(texto)
            pagina = self.pagina_lista
        elif self.secao == "biblioteca":
            self._montar_biblioteca()
            pagina = self.pagina_biblioteca
        elif self.secao == "fontes":
            self._montar_fontes()
            pagina = self.pagina_fontes
        else:
            pagina = self.pagina_inicio
        self.pilha.setCurrentWidget(pagina)
        if not manter_rolagem:
            pagina.verticalScrollBar().setValue(0)
        self.voltar.setEnabled(pagina is not self.pagina_inicio)

    def _montar_lista(self, texto):
        if texto:
            apps = catalogo.buscar(self.apps, texto)
            self.titulo_lista.setText(f"Resultados para “{texto}”")
        elif self.secao == "jogos":
            apps = [a for a in self.apps if a.jogo]
            self.titulo_lista.setText("Jogos")
        else:
            apps = [a for a in self.apps if not a.jogo and
                    (not self.categoria or self.categoria in a.categorias)]
            self.titulo_lista.setText("Apps")
        self.filtros.setVisible(not texto and self.secao == "apps")
        self.contagem.setText(f"{len(apps)} encontrados" if apps
                              else "Nada encontrado. Tente outro termo.")
        self.grade_lista.preencher(self._cartoes(apps[:self.limite]))
        self.mais.setVisible(len(apps) > self.limite)

    def _montar_biblioteca(self):
        novos = [a for a in self.apps if self._atualizavel(a)]
        meus = [a for a in self.apps if self._instalado(a)]
        self.titulo_atualizacoes.setText(
            f"Atualizações ({len(novos)})" if novos else "Seus apps estão em dia")
        self.atualizar_todos.setVisible(bool(novos))
        self.grade_atualizacoes.preencher(self._cartoes(novos))
        self.titulo_instalados.setText(f"Instalados ({len(meus)})")
        self.grade_instalados.preencher(self._cartoes(meus))

    # ----- fontes --------------------------------------------------------
    def _linha_fonte(self, icone, titulo, texto, estado, botao=None, acao=None):
        quadro = QFrame()
        quadro.setObjectName("fonte")
        linha = QHBoxLayout(quadro)
        linha.setContentsMargins(18, 14, 18, 14)
        linha.setSpacing(16)
        figura = QLabel()
        figura.setPixmap(QIcon.fromTheme(icone).pixmap(40, 40))
        linha.addWidget(figura, alignment=Qt.AlignmentFlag.AlignTop)
        coluna = QVBoxLayout()
        coluna.addWidget(rotulo(titulo, "nome"))
        coluna.addWidget(rotulo(texto, quebra=True))
        coluna.addWidget(rotulo(estado))
        linha.addLayout(coluna, 1)
        if botao:
            b = QPushButton(botao)
            b.setEnabled(self.transacao is None)
            b.clicked.connect(acao)
            linha.addWidget(b, alignment=Qt.AlignmentFlag.AlignVCenter)
        return quadro

    def _montar_fontes(self):
        caixa = self.caixa_fontes
        esvaziar(caixa)
        flatpak, flathub = sistema.flatpak_estado()
        caixa.addWidget(rotulo("Fontes de aplicativos", "titulo"))
        caixa.addWidget(rotulo(
            "De onde a KLoja traz aplicativos. Com o Flathub ativo, os apps dele "
            "aparecem na busca junto com os do sistema. Quando um app existe "
            "nos dois lugares, o Flathub é o padrão (você pode trocar na "
            "página do app).", quebra=True))

        pronto = flatpak and flathub == "ativo"
        if not pronto:
            b = QPushButton(QIcon.fromTheme("flatpak-discover"
                            if QIcon.hasThemeIcon("flatpak-discover")
                            else "download"),
                            "Configurar Flatpak e Flathub")
            b.setEnabled(self.transacao is None)
            b.setDefault(True)
            b.clicked.connect(self._configurar_flatpak)
            caixa.addWidget(b, alignment=Qt.AlignmentFlag.AlignLeft)

        caixa.addWidget(self._linha_fonte(
            "package-x-generic", "Repositórios da distribuição (APT)",
            "Os programas oficiais do seu sistema.", "✓ Ativa"))
        caixa.addWidget(self._linha_fonte(
            "application-x-flatpak" if QIcon.hasThemeIcon("application-x-flatpak")
            else "package-x-generic", "Flatpak",
            "Programa que instala e atualiza apps em formato Flatpak.",
            "✓ Instalado" if flatpak else "Não instalado",
            None if flatpak else "Instalar Flatpak",
            lambda: self.iniciar_transacao("instalar", ["flatpak"])))
        if not flatpak:
            estado, botao = "Requer o Flatpak instalado", None
        elif flathub == "ativo":
            estado, botao = "✓ Ativo · fonte padrão", None
        elif flathub == "desativado":
            estado, botao = "Desativado", "Ativar Flathub"
        else:
            estado, botao = "Não adicionado", "Adicionar Flathub"
        caixa.addWidget(self._linha_fonte(
            "internet-services", "Flathub",
            "A maior loja de apps Flatpak (flathub.org). É adicionada para "
            "todos os usuários do computador.", estado, botao,
            lambda: self.iniciar_transacao("ativar-flathub")))

        if pronto:
            caixa.addWidget(rotulo(
                "Dica: se os apps do Flatpak não aparecerem no menu, saia da "
                "sessão e entre de novo.",
                quebra=True))
        caixa.addStretch()

    def _configurar_flatpak(self):
        """Instala o Flatpak (se faltar) e em seguida ativa o Flathub."""
        if sistema.flatpak_estado()[0]:
            self.iniciar_transacao("ativar-flathub")
        else:
            self.fila = [("ativar-flathub", ())]
            self.iniciar_transacao("instalar", ["flatpak"])

    # ----- detalhes -----------------------------------------------------
    def detalhes(self, app):
        self.app_aberto = app
        self._renderizar()

    def _montar_detalhes(self, app):
        caixa = self.caixa_detalhes
        esvaziar(caixa)

        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(24)
        icone = QLabel()
        self.imagens.icone(icone, app, 112)
        cabecalho.addWidget(icone, alignment=Qt.AlignmentFlag.AlignTop)
        textos = QVBoxLayout()
        textos.addWidget(rotulo(app.nome, "titulo", quebra=True))
        if app.desenvolvedor:
            textos.addWidget(rotulo(app.desenvolvedor, quebra=True))
        textos.addWidget(rotulo(app.resumo, quebra=True))
        textos.addSpacing(8)
        self._botoes_do_app(app, textos)
        textos.addStretch()
        cabecalho.addLayout(textos, 1)
        caixa.addLayout(cabecalho)

        if app.capturas:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.Shape.NoFrame)
            area.setFixedHeight(300)
            faixa = QWidget()
            linha = QHBoxLayout(faixa)
            linha.setContentsMargins(0, 0, 0, 0)
            for url in app.capturas:
                quadro = rotulo("Carregando imagem…")
                quadro.setAlignment(Qt.AlignmentFlag.AlignCenter)
                quadro.setMinimumSize(440, 270)
                self.imagens.baixar(quadro, url, 480, 270)
                linha.addWidget(quadro)
            linha.addStretch()
            area.setWidget(faixa)
            caixa.addWidget(area)

        caixa.addWidget(rotulo("Descrição", "secao"))
        descricao = QLabel(app.descricao or "Sem descrição.")
        descricao.setTextFormat(Qt.TextFormat.RichText)
        descricao.setWordWrap(True)
        caixa.addWidget(descricao)
        caixa.addWidget(rotulo("Informações", "secao"))
        info = []
        if app.no_flathub:
            info.append(f"Flathub: {app.flatpak_id}")
        if app.no_apt:
            info.append(f"Pacote APT: {app.pacote}")
        info.append(f"Licença: {app.licenca or 'não informada'}")
        caixa.addWidget(rotulo("\n".join(info)))
        if app.site.startswith(("http://", "https://")):
            site = QPushButton(QIcon.fromTheme("internet-web-browser"),
                               "Visitar site")
            site.clicked.connect(
                lambda: QDesktopServices.openUrl(QUrl(app.site)))
            caixa.addWidget(site, alignment=Qt.AlignmentFlag.AlignLeft)
        caixa.addStretch()

    def _botoes_do_app(self, app, textos):
        livre = self.transacao is None

        def botao(linha, texto, icone_nome, acao, padrao=False):
            b = QPushButton(QIcon.fromTheme(icone_nome), texto)
            b.setEnabled(livre)
            b.setDefault(padrao)
            b.clicked.connect(acao)
            linha.addWidget(b)
            return b

        instaladas = []
        if self._inst_fp(app):
            instaladas.append(("flatpak", "Flathub"))
        if self._inst_apt(app):
            instaladas.append(("apt", "Repositórios do sistema (APT)"))

        if not instaladas:
            fontes = self._fontes_para_instalar(app)
            if not fontes:
                textos.addWidget(rotulo(
                    "Este app está no Flathub. Para instalá-lo, configure o "
                    "Flatpak na página Fontes.", quebra=True))
                linha = QHBoxLayout()
                botao(linha, "Abrir Fontes", "preferences-system-network",
                      lambda: self.ir("fontes"))
                linha.addStretch()
                textos.addLayout(linha)
                return
            combo = None
            if len(fontes) > 1:
                textos.addWidget(rotulo("Instalar de:"))
                combo = QComboBox()
                combo.setEnabled(livre)
                for chave, nome in fontes:
                    combo.addItem(nome + (" (padrão)" if chave == "flatpak" else ""),
                                  chave)
                combo.setMaximumWidth(320)
                textos.addWidget(combo)

            def instalar():
                chave = combo.currentData() if combo else fontes[0][0]
                if chave == "flatpak":
                    self.iniciar_transacao("flatpak-instalar", [app.flatpak_id])
                else:
                    self.iniciar_transacao("instalar", [app.pacote])

            linha = QHBoxLayout()
            botao(linha, "Instalar", "download", instalar, padrao=True)
            linha.addStretch()
            textos.addLayout(linha)
            return

        for chave, nome in instaladas:
            if len(instaladas) > 1:
                textos.addWidget(rotulo(nome, "nome"))
            else:
                textos.addWidget(rotulo(f"Instalado via {nome}"))
            linha = QHBoxLayout()
            if chave == "flatpak":
                botao(linha, "Abrir", "system-run", lambda: self._abrir_flatpak(app))
                if app.flatpak_id in self.fp_atualizaveis:
                    botao(linha, "Atualizar", "system-software-update",
                          lambda: self.iniciar_transacao(
                              "flatpak-atualizar", [app.flatpak_id]))
                botao(linha, "Remover", "edit-delete",
                      lambda: self.iniciar_transacao(
                          "flatpak-remover", [app.flatpak_id]))
            else:
                if app.desktop_id:
                    botao(linha, "Abrir", "system-run", lambda: self._abrir(app))
                if app.pacote in self.atualizaveis:
                    botao(linha, "Atualizar", "system-software-update",
                          lambda: self.iniciar_transacao("atualizar", [app.pacote]))
                botao(linha, "Remover", "edit-delete",
                      lambda: self.iniciar_transacao("remover", [app.pacote]))
            linha.addStretch()
            textos.addLayout(linha)

    def _abrir_flatpak(self, app):
        if not sistema.abrir_flatpak(app.flatpak_id):
            QMessageBox.information(
                self, "KLoja", "Não consegui abrir. Procure o app no menu do KDE.")

    def _abrir(self, app):
        if not sistema.abrir(app.desktop_id):
            QMessageBox.information(
                self, "KLoja", "Não consegui abrir. Procure o app no menu do KDE.")

    # ----- transações ---------------------------------------------------
    def _atualizar_todos(self):
        apt = sorted({a.pacote for a in self.apps
                      if self._inst_apt(a) and a.pacote in self.atualizaveis})
        fp = sorted({a.flatpak_id for a in self.apps
                     if self._inst_fp(a) and a.flatpak_id in self.fp_atualizaveis})
        etapas = ([("atualizar", apt)] if apt else []) + \
                 ([("flatpak-atualizar", fp)] if fp else [])
        if etapas:
            primeira, *self.fila = etapas
            self.iniciar_transacao(*primeira)

    def iniciar_transacao(self, acao, pacotes=()):
        if self.transacao:
            return
        self.transacao = sistema.Transacao(acao, pacotes, self)
        self.transacao.progresso.connect(self._progresso)
        self.transacao.confirmar.connect(self._confirmar)
        self.transacao.terminou.connect(self._terminou)
        self._ocupado(True)
        self.transacao.iniciar()

    def _ocupado(self, ocupado):
        self.barra.setVisible(ocupado)
        self.atualizar_catalogo.setEnabled(not ocupado)
        self.atualizar_todos.setEnabled(not ocupado)
        if self.app_aberto:
            self._montar_detalhes(self.app_aberto)
        elif self.secao == "fontes" and not self.busca.text().strip():
            self._montar_fontes()

    def _progresso(self, porcento, texto):
        self.texto_barra.setText(texto)
        self.progresso.setRange(0, 0 if porcento < 0 else 100)
        if porcento >= 0:
            self.progresso.setValue(porcento)

    def _confirmar(self, novos, removidos):
        caixa = QMessageBox(self)
        caixa.setWindowTitle("Confirmar")
        caixa.setIcon(QMessageBox.Icon.Warning if len(removidos) > 1 or novos
                      else QMessageBox.Icon.Question)
        linhas = []
        if removidos:
            linhas.append(f"{len(removidos)} pacote(s) serão REMOVIDOS:\n"
                          + ", ".join(removidos[:25])
                          + ("…" if len(removidos) > 25 else ""))
        if novos:
            linhas.append(f"{len(novos)} pacote(s) serão instalados ou atualizados.")
        caixa.setText("\n\n".join(linhas) or "Continuar?")
        caixa.setDetailedText("Remover:\n" + "\n".join(removidos)
                              + "\n\nInstalar:\n" + "\n".join(novos))
        sim = caixa.addButton("Continuar", QMessageBox.ButtonRole.AcceptRole)
        nao = caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(nao)
        caixa.exec()
        if caixa.clickedButton() is sim:
            self.transacao.executar()
        else:
            self._terminou(False, "")

    def _terminou(self, sucesso, mensagem):
        transacao, self.transacao = self.transacao, None
        transacao.deleteLater()
        self._ocupado(False)
        if sucesso:
            self.recarregar()
            if transacao.acao == "instalar" and transacao.pacotes == ["flatpak"]:
                self.sessao_nova = True
            if self.fila:  # a operação tem mais etapas
                proxima, *self.fila = self.fila
                self.iniciar_transacao(*proxima)
                return
            alvo = {"ativar-flathub": "Flathub ativado",
                    "catalogo": "Catálogo atualizado"}.get(
                transacao.acao, ", ".join(transacao.pacotes) or "Concluído")
            sistema.notificar("Concluído", alvo)
            if self.secao == "fontes" and not self.app_aberto:
                self._montar_fontes()
            if self.sessao_nova:
                self.sessao_nova = False
                self._aviso_sessao()
            return
        self.fila = []
        self.sessao_nova = False
        if mensagem and mensagem != "Autorização cancelada.":
            QMessageBox.warning(self, "Não deu certo", mensagem)

    def _aviso_sessao(self):
        """O Flatpak só entra no menu do KDE depois de um novo login."""
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Information)
        caixa.setWindowTitle("Reinicie a sessão")
        caixa.setText("O Flatpak foi instalado.")
        caixa.setInformativeText(
            "Para os apps do Flatpak aparecerem no menu do KDE, saia da sessão "
            "e entre de novo. Salve seu trabalho antes.")
        sair = None
        if sistema.disponivel_sair():
            sair = caixa.addButton("Sair da sessão agora",
                                   QMessageBox.ButtonRole.AcceptRole)
        depois = caixa.addButton("Depois", QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(depois)
        caixa.exec()
        if sair is not None and caixa.clickedButton() is sair:
            sistema.sair_da_sessao()

    # ----- outros -------------------------------------------------------
    def ajuda(self):
        QMessageBox.about(
            self, "Sobre a KLoja",
            f"KLoja {__version__}\n\nLoja de aplicativos simples para o KDE.\n"
            "Usa os repositórios APT da sua distribuição.\n\n"
            "Atalhos: Ctrl+F buscar · F5 atualizar catálogo · "
            "Alt+← voltar · Ctrl+Q sair")

    def changeEvent(self, evento):
        # Reaplica as cores quando o usuário troca o tema do Plasma.
        if evento.type() == QEvent.Type.ApplicationPaletteChange:
            self.setStyleSheet("")
            self.setStyleSheet(ESTILO)
        super().changeEvent(evento)

    def closeEvent(self, evento):
        if self.transacao:
            QMessageBox.information(
                self, "KLoja", "Aguarde a operação terminar antes de fechar.")
            evento.ignore()
        else:
            evento.accept()
