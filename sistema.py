"""Conversa com o sistema: pacotes instalados, atualizações e transações."""

import os
import re
import shutil
import subprocess

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal

AJUDANTE = "/usr/libexec/kloja-helper"

# A loja se recusa a remover estes pacotes (sem eles o desktop não abre).
PROTEGIDOS = {
    "apt", "dpkg", "systemd", "sudo", "sddm", "plasma-desktop",
    "plasma-workspace", "kwin-wayland", "kwin-x11", "kloja",
}


def _saida(comando, tempo=60):
    ambiente = dict(os.environ, LC_ALL="C")
    try:
        return subprocess.run(
            comando, env=ambiente, capture_output=True, text=True,
            check=False, timeout=tempo).stdout
    except (subprocess.TimeoutExpired, OSError):
        return ""


def instalados():
    texto = _saida(["dpkg-query", "-W", "-f=${Package} ${db:Status-Status}\n"])
    return {
        linha.split()[0] for linha in texto.splitlines()
        if linha.endswith(" installed")
    }


def atualizaveis():
    texto = _saida(["apt-get", "-s", "upgrade", "--with-new-pkgs"])
    return set(re.findall(r"^Inst (\S+) \[", texto, re.MULTILINE))


def flatpak_instalados():
    """IDs dos apps Flatpak instalados para todo o sistema."""
    if not shutil.which("flatpak"):
        return set()
    texto = _saida(["flatpak", "list", "--system", "--app",
                    "--columns=application"])
    return {linha.strip() for linha in texto.splitlines() if linha.strip()}


def flatpak_atualizaveis():
    if not shutil.which("flatpak"):
        return set()
    texto = _saida(["flatpak", "remote-ls", "--system", "--updates", "--app",
                    "--columns=application"], tempo=40)
    return {linha.strip() for linha in texto.splitlines() if linha.strip()}


def flatpak_estado():
    """(flatpak instalado?, Flathub: None | "ativo" | "desativado")."""
    if not shutil.which("flatpak"):
        return False, None
    try:
        texto = _saida(["flatpak", "remotes", "--show-disabled", "--columns=name,url,options"])
    except OSError:
        return True, None
    estado = None
    for linha in texto.splitlines():
        campos = linha.split("\t")
        if len(campos) >= 2 and "flathub.org" in campos[1]:
            desativado = len(campos) > 2 and "disabled" in campos[2]
            if not desativado:
                return True, "ativo"
            estado = "desativado"
    return True, estado


def abrir(desktop_id):
    caminho = os.path.join("/usr/share/applications", desktop_id)
    if not os.path.isfile(caminho):
        return False
    if shutil.which("kioclient"):
        comando = ["kioclient", "exec", caminho]
    elif shutil.which("gio"):
        comando = ["gio", "launch", caminho]
    else:
        return False
    subprocess.Popen(comando, start_new_session=True)
    return True


def disponivel_sair():
    """True se há um barramento de sessão (Plasma) para pedir o logout."""
    from PyQt6.QtDBus import QDBusConnection
    return QDBusConnection.sessionBus().isConnected()


def sair_da_sessao():
    """Abre o diálogo de logout do Plasma (o usuário ainda confirma)."""
    from PyQt6.QtDBus import QDBusConnection, QDBusInterface
    QDBusInterface("org.kde.LogoutPrompt", "/LogoutPrompt",
                   "org.kde.LogoutPrompt", QDBusConnection.sessionBus()
                   ).call("promptLogout")


ID_FLATPAK = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*(\.[A-Za-z_][A-Za-z0-9_-]*)+")


def abrir_flatpak(app_id):
    if not ID_FLATPAK.fullmatch(app_id) or not shutil.which("flatpak"):
        return False
    subprocess.Popen(["flatpak", "run", app_id], start_new_session=True)
    return True


def notificar(titulo, texto):
    """Notificação nativa do Plasma."""
    if shutil.which("notify-send"):
        subprocess.Popen(
            ["notify-send", "--app-name=KLoja", "--icon=org.kloja.Store",
             titulo, texto]
        )


class Transacao(QObject):
    """Simula a operação, pede confirmação se preciso e executa como root."""

    progresso = pyqtSignal(int, str)           # porcentagem (-1 = indefinida)
    confirmar = pyqtSignal(list, list)         # pacotes novos, removidos
    terminou = pyqtSignal(bool, str)           # sucesso, mensagem

    def __init__(self, acao, pacotes=(), parent=None):
        super().__init__(parent)
        self.acao = acao                       # instalar | remover | atualizar | catalogo | ativar-flathub | flatpak-*
        self.pacotes = list(pacotes)
        self._remocoes = []
        self._resto = ""
        self._erros = []
        self._processo = None

    def iniciar(self):
        if self.acao in ("catalogo", "ativar-flathub", "flatpak-instalar",
                         "flatpak-atualizar"):
            self.executar()
            return
        if self.acao == "flatpak-remover":  # nada a simular: só confirmar
            self.confirmar.emit([], list(self.pacotes))
            return
        self.progresso.emit(-1, "Verificando dependências…")
        argumentos = {
            "instalar": ["install"],
            "remover": ["remove"],
            "atualizar": ["install", "--only-upgrade"],
        }[self.acao]
        self._processo = QProcess(self)
        ambiente = QProcessEnvironment.systemEnvironment()
        ambiente.insert("LC_ALL", "C")
        self._processo.setProcessEnvironment(ambiente)
        self._processo.finished.connect(self._simulado)
        self._processo.start("apt-get", ["-s", *argumentos, "--", *self.pacotes])

    def _simulado(self, codigo, _estado):
        saida = bytes(self._processo.readAllStandardOutput()).decode(errors="replace")
        if codigo != 0:
            erro = bytes(self._processo.readAllStandardError()).decode(errors="replace")
            self.terminou.emit(False, erro.strip() or saida.strip())
            return
        novos = re.findall(r"^Inst (\S+)", saida, re.MULTILINE)
        self._remocoes = re.findall(r"^Remv (\S+)", saida, re.MULTILINE)
        bloqueados = sorted(
            {p.split(":")[0] for p in self._remocoes} & PROTEGIDOS
        )
        if bloqueados:
            self.terminou.emit(
                False,
                "Operação bloqueada: ela removeria pacotes essenciais do "
                "sistema: " + ", ".join(bloqueados),
            )
        elif self.acao == "remover" or self._remocoes:
            self.confirmar.emit(novos, self._remocoes)  # a janela decide
        else:
            self.executar()

    def executar(self):
        argumentos = ["atualizar-catalogo" if self.acao == "catalogo" else self.acao]
        if self._remocoes and self.acao != "remover":
            argumentos.append("--permitir-remocoes")
        argumentos += self.pacotes
        if os.geteuid() == 0:
            programa = AJUDANTE
        else:
            programa, argumentos = "pkexec", [AJUDANTE, *argumentos]
        self.progresso.emit(-1, "Aguardando autorização…")
        self._processo = QProcess(self)
        self._processo.readyReadStandardOutput.connect(self._ler)
        self._processo.readyReadStandardError.connect(self._ler_erro)
        self._processo.finished.connect(self._fim)
        self._processo.errorOccurred.connect(self._falha_ao_iniciar)
        self._processo.start(programa, argumentos)

    def _ler(self):
        self._resto += bytes(self._processo.readAllStandardOutput()).decode(errors="replace")
        *linhas, self._resto = self._resto.split("\n")
        for linha in linhas:
            partes = linha.split(":")
            if partes[0] not in ("dlstatus", "pmstatus") or len(partes) < 4:
                achado = re.search(r"(\d{1,3})%", linha)
                if achado and self.acao.startswith("flatpak"):
                    self.progresso.emit(min(int(achado.group(1)), 100),
                                        "Baixando do Flathub…")
                continue
            try:
                porcento = int(float(partes[-2] if partes[0] == "dlstatus" else partes[2]))
            except ValueError:
                porcento = -1
            texto = "Baixando…" if partes[0] == "dlstatus" else "Aplicando alterações…"
            self.progresso.emit(porcento, texto)

    def _ler_erro(self):
        texto = bytes(self._processo.readAllStandardError()).decode(errors="replace")
        self._erros = (self._erros + texto.splitlines())[-12:]

    def _falha_ao_iniciar(self, erro):
        if erro == QProcess.ProcessError.FailedToStart:
            self.terminou.emit(False, "Não foi possível iniciar o pkexec/ajudante.")

    def _fim(self, codigo, _estado):
        if codigo == 0:
            self.terminou.emit(True, "Concluído.")
        elif codigo == 126:
            self.terminou.emit(False, "Autorização cancelada.")
        else:
            self.terminou.emit(False, "\n".join(self._erros) or f"Erro {codigo}.")
