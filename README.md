# KLoja/catther-store

> **Esse projeto é mantido pela Catther development.** O projeto foi escrito para o [projeto Doortable](https://github.com/Catther-team/Doortable).

> **Este projeto foi feito por IA.** O código, a documentação e este README foram
> escritos pelo Claude (IA da Anthropic), a partir de pedidos e revisões de uma pessoa.
> Foi testado só de forma limitada (veja "Estado" no fim) e pode ter erros: leia e teste
> antes de usar em produção ou de distribuir.

Loja de aplicativos simples para o **KDE Plasma**, escrita em Python com Qt 6 e inspirada na Microsoft Store.

Encontre, instale, atualize e remova aplicativos dos repositórios da sua distribuição (APT) e do **Flathub**, tudo em uma janela só.

## Recursos

- **Início** com banner de destaques e apps em destaque; páginas de **Apps** (com filtro por categoria) e **Jogos**.
- **Busca** instantânea por nome, pacote e palavras-chave (`Ctrl+F`).
- **Página do app** com descrição, capturas de tela, licença e botões de Instalar, Abrir, Atualizar e Remover.
- **Biblioteca** com os apps instalados e as atualizações pendentes, com "Atualizar todos".
- **Fontes**: instala o Flatpak e adiciona o Flathub em um clique. Com o Flathub ativo, os apps dele aparecem junto com os do sistema, e ele é a fonte padrão quando o mesmo app existe nos dois lugares.
- **Integração com o KDE**: cores e ícones seguem o tema do Plasma (claro ou escuro), a senha é pedida pelo polkit e as notificações usam o Plasma.

## Requisitos

- Distribuição baseada em **Debian/Ubuntu** (APT), com o KDE Plasma de preferência (deve abrir em outros desktops, mas isso não foi testado).
- Python 3.11 ou mais novo.

## Instalação

Baixe o `.deb` na página de [Releases](../../releases) (ou gere o seu, veja abaixo) e instale:

```bash
sudo apt install ./kloja_1.2.0_all.deb
```

Depois é só abrir a **KLoja** pelo menu de aplicativos, ou rodar `kloja` no terminal.

Na primeira vez, clique no botão de atualizar (canto superior direito) para baixar o catálogo, caso ele esteja vazio.

### Ativando o Flathub

1. Abra a página **Fontes**.
2. Clique em **Configurar Flatpak e Flathub**.
3. Quando o Flatpak é instalado agora, a KLoja avisa para você sair da sessão e entrar de novo. Isso é necessário para os apps Flatpak aparecerem no menu do KDE.

O Flathub é adicionado para todos os usuários do computador (`flatpak --system`).

## Atalhos

| Atalho | Ação |
| --- | --- |
| `Ctrl+F` | Buscar |
| `F5` | Atualizar catálogo |
| `Alt+←` | Voltar |
| `Ctrl+Q` | Sair |

## Como funciona

```
kloja/               código da interface (PyQt6)
  catalogo.py        lê o catálogo AppStream (APT + Flathub) e junta os apps repetidos
  sistema.py         consulta pacotes instalados/atualizações e coordena as operações
  janela.py          janela principal e todas as páginas
  widgets.py         cartões, grade responsiva e banner de destaque
  imagens.py         ícones e capturas de tela, com cache em disco
dados/
  kloja              script de entrada (/usr/bin/kloja)
  kloja-helper       ajudante que roda como root (/usr/libexec/kloja-helper)
  org.kloja.Store.*  atalho do menu, política do polkit, ícone e metadados
build.sh             gera o pacote .deb
```

- **Catálogo:** usa o AppStream (o mesmo que o Discover usa). Apps do APT e do Flathub com o mesmo ID, ou com o mesmo nome (quando o nome é único), viram uma entrada só.
- **Privilégios:** a interface roda sem privilégios. Instalar, remover e atualizar passam por um único ajudante, chamado com `pkexec` (polkit). O ajudante só aceita um conjunto fixo de ações, valida os nomes de pacote contra o APT e os IDs de Flatpak por expressão regular, e usa sempre o remoto `flathub` no sistema.
- **Proteções:** antes de instalar ou remover pelo APT, a loja simula a operação (`apt-get -s`), pede confirmação quando algo seria removido e bloqueia operações que removeriam pacotes essenciais (como `apt`, `systemd` e o próprio `plasma-desktop`).

## Gerando o `.deb`

Precisa do `dpkg-deb` (pacote `dpkg-dev` ou o próprio `dpkg`):

```bash
sh build.sh
```

O arquivo `kloja_<versão>_all.deb` é criado na pasta do projeto. A versão vem de `kloja/__init__.py`.

Antes de publicar, ajuste o campo `Maintainer` em `build.sh` (nome e e-mail) e o nome em `LICENSE`.

## Rodando direto do código

Para ver a interface sem instalar o pacote:

```bash
sudo apt install python3-pyqt6 libqt6svg6 python3-gi gir1.2-appstream-1.0 appstream
python3 -m kloja
```

A navegação e a busca funcionam. Para instalar, remover ou atualizar apps é preciso ter o ajudante instalado em `/usr/libexec/kloja-helper`, o que o `.deb` faz.

## Limitações

- Só funciona em sistemas com **APT**. Não instala Snap nem pacotes de outras distribuições.
- O Flathub é configurado só para o sistema inteiro, não por usuário.
- O flatpak já está sendo testado sua compatibilidade.
- O catálogo depende dos dados AppStream da distribuição; apps sem metadados não aparecem.


## Autoria

Escrito por IA (Claude, Anthropic) sob direção e revisão humana. Quem publicar ou
redistribuir este projeto deve manter este aviso.
