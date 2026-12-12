"""Lê o catálogo de aplicativos (AppStream) fornecido pela distribuição."""

import os
from dataclasses import dataclass, field

import gi

gi.require_version("AppStream", "1.0")
from gi.repository import AppStream  # noqa: E402


@dataclass
class App:
    id: str
    pacote: str
    nome: str
    resumo: str
    descricao: str
    categorias: list
    palavras: list
    desenvolvedor: str
    licenca: str
    site: str
    icone_arquivo: str = ""
    icone_tema: str = ""
    icone_url: str = ""
    desktop_id: str = ""
    capturas: list = field(default_factory=list)
    flatpak_id: str = ""      # ex.: org.kde.kate (vazio = não existe no Flathub)
    flatpak_arq: str = "x86_64"

    @property
    def jogo(self):
        return "Game" in self.categorias

    @property
    def no_apt(self):
        return bool(self.pacote)

    @property
    def no_flathub(self):
        return bool(self.flatpak_id)


def _icones(comp):
    arquivo = tema = url = ""
    maior = -1
    for icone in comp.get_icons():
        tipo = icone.get_kind()
        if tipo == AppStream.IconKind.STOCK:
            tema = icone.get_name() or tema
        elif tipo == AppStream.IconKind.REMOTE:
            url = icone.get_url() or url
        elif icone.get_filename() and icone.get_width() > maior:
            arquivo, maior = icone.get_filename(), icone.get_width()
    return arquivo, tema, url


FLATPAK_DADOS = "/var/lib/flatpak/appstream"


def _icone_flatpak(origem, arquivo_id, arq):
    """Ícone no cache do Flathub (nem sempre vem na lista do AppStream)."""
    for tamanho in ("128x128", "64x64"):
        caminho = os.path.join(FLATPAK_DADOS, origem, arq, "active", "icons",
                               tamanho, arquivo_id + ".png")
        if os.path.isfile(caminho):
            return caminho
    return ""


def _capturas(comp):
    """Uma URL por captura de tela, na largura mais próxima de 750 px."""
    obter = getattr(comp, "get_screenshots_all", None) or comp.get_screenshots
    urls = []
    for captura in obter():
        imagens = [i for i in captura.get_images() if i.get_url()]
        if imagens:
            melhor = min(imagens, key=lambda i: abs((i.get_width() or 2000) - 750))
            urls.append(melhor.get_url())
    return urls[:6]


def _desenvolvedor(comp):
    if hasattr(comp, "get_developer"):  # AppStream 1.x
        dev = comp.get_developer()
        return (dev.get_name() if dev else "") or ""
    return comp.get_developer_name() or ""  # AppStream 0.16


def _app(comp, pacote="", flatpak_id="", arq="x86_64"):
    lancador = comp.get_launchable(AppStream.LaunchableKind.DESKTOP_ID)
    entradas = lancador.get_entries() if lancador else []
    arquivo, tema, url = _icones(comp)
    if flatpak_id and not (arquivo or tema or url):
        arquivo = _icone_flatpak(comp.get_origin() or "flathub", flatpak_id, arq)
    return App(
        id=comp.get_id(),
        pacote=pacote,
        nome=comp.get_name() or pacote or flatpak_id,
        resumo=comp.get_summary() or "",
        descricao=comp.get_description() or "",
        categorias=list(comp.get_categories()),
        palavras=[p.lower() for p in (comp.get_keywords() or [])],
        desenvolvedor=_desenvolvedor(comp),
        licenca=comp.get_project_license() or "",
        site=comp.get_url(AppStream.UrlKind.HOMEPAGE) or "",
        icone_arquivo=arquivo,
        icone_tema=tema,
        icone_url=url,
        desktop_id=entradas[0] if entradas else "",
        capturas=_capturas(comp),
        flatpak_id=flatpak_id,
        flatpak_arq=arq,
    )


def _chave(app):
    return app.id.removesuffix(".desktop").casefold()


def _juntar(apt, flatpak):
    """Um app que existe nos dois lugares vira uma entrada só."""
    por_id = {_chave(a): a for a in apt}
    por_nome = {}
    for a in apt:
        por_nome.setdefault(a.nome.casefold(), []).append(a)
    sobras = []
    for fp in flatpak:
        alvo = por_id.get(_chave(fp))
        if alvo is None:  # mesmo nome, desde que seja único no APT
            candidatos = por_nome.get(fp.nome.casefold(), [])
            alvo = candidatos[0] if len(candidatos) == 1 and not candidatos[0].flatpak_id else None
        if alvo is None:
            sobras.append(fp)
            continue
        alvo.flatpak_id, alvo.flatpak_arq = fp.flatpak_id, fp.flatpak_arq
        # completa o que faltar com os dados do Flathub
        for campo in ("capturas", "icone_arquivo", "icone_tema", "icone_url",
                      "descricao", "desenvolvedor", "site", "licenca"):
            if not getattr(alvo, campo) and getattr(fp, campo):
                setattr(alvo, campo, getattr(fp, campo))
    return apt + sobras


def carregar():
    """Apps gráficos do APT e do Flathub, já sem repetições."""
    pool = AppStream.Pool()
    pool.load()
    caixa = pool.get_components()
    componentes = caixa.as_array() if hasattr(caixa, "as_array") else caixa

    apt, flatpak, vistos = [], [], set()
    for comp in componentes:
        if comp.get_kind() != AppStream.ComponentKind.DESKTOP_APP:
            continue
        pacote = comp.get_pkgname()
        bundle = comp.get_bundle(AppStream.BundleKind.FLATPAK)
        if bundle and (comp.get_origin() or "") == "flathub":
            partes = bundle.get_id().split("/")  # app/ID/arquitetura/ramo
            if len(partes) >= 3 and partes[0] == "app":
                chave = ("fp", partes[1])
                if chave not in vistos:
                    vistos.add(chave)
                    flatpak.append(_app(comp, flatpak_id=partes[1], arq=partes[2]))
        elif pacote and ("apt", comp.get_id()) not in vistos:
            vistos.add(("apt", comp.get_id()))
            apt.append(_app(comp, pacote=pacote))
    return sorted(_juntar(apt, flatpak), key=lambda a: a.nome.casefold())


def buscar(apps, texto):
    """Busca simples, com o nome valendo mais que o resumo."""
    texto = texto.casefold().strip()
    achados = []
    for app in apps:
        nome = app.nome.casefold()
        if nome == texto or texto in (app.pacote, app.flatpak_id.casefold()):
            nota = 0
        elif nome.startswith(texto):
            nota = 1
        elif texto in nome or texto in app.pacote or texto in app.flatpak_id.casefold():
            nota = 2
        elif any(texto in p for p in app.palavras):
            nota = 3
        elif texto in app.resumo.casefold():
            nota = 4
        else:
            continue
        achados.append((nota, nome, app))
    return [app for _, _, app in sorted(achados, key=lambda t: t[:2])]
