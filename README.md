<p align="center">
  <img src="pikaraoke/static/images/logo.png" alt="Meu Karaokê" width="520" />
</p>

<p align="center">
  <strong>Sistema completo de Karaokê para Windows — com instalador próprio, interface web moderna em Português (Brasil) e atualizações automáticas.</strong>
</p>

<p align="center">
  <a href="https://meukaraoke.app.br">
    <img src="https://img.shields.io/badge/Site%20Oficial-meukaraoke.app.br-f43f5e?style=for-the-badge" alt="Site Oficial" />
  </a>
  <a href="https://apps.microsoft.com/detail/9PDDSRM6Z3PV">
    <img src="https://img.shields.io/badge/Microsoft%20Store-Baixar%20Gr%C3%A1tis-0078D4?style=for-the-badge&logo=microsoft&logoColor=white" alt="Microsoft Store" />
  </a>
  <a href="https://github.com/asilvamaia/meu-karaoke/releases/latest">
    <img src="https://img.shields.io/github/v/release/asilvamaia/meu-karaoke?label=GitHub%20Releases&color=2dd4bf&style=for-the-badge" alt="Última versão" />
  </a>
  <img src="https://img.shields.io/badge/Plataformas-Windows%20%7C%20macOS%20%7C%20Linux-0ea5e9?style=for-the-badge" alt="Windows, macOS e Linux" />
  <a href="docs/LICENSE">
    <img src="https://img.shields.io/badge/Licen%C3%A7a-GPL--3.0-blue?style=for-the-badge" alt="GPL-3.0" />
  </a>
</p>

______________________________________________________________________

## Sobre o Projeto

O **Meu Karaokê** é um port e personalização para Windows baseado no excelente projeto open-source [PiKaraoke](https://github.com/vicwomg/pikaraoke) (de Vic Wong).

Ele transforma qualquer PC Windows conectado a uma TV em uma máquina de karaokê profissional para festas e reuniões: a TV exibe os vídeos, letras e QR Code, enquanto os convidados escaneiam o QR Code no celular para escolher músicas, buscar no YouTube, entrar na fila e acompanhar sua vez — sem precisar instalar nada no celular.

______________________________________________________________________

## Download e Instalação

- **Windows (Microsoft Store — Recomendado):** instale direto pela **[Microsoft Store](https://apps.microsoft.com/detail/9PDDSRM6Z3PV)** (assinado pela Microsoft e com atualizações automáticas).
- **Windows (Instalador direto `.exe`):** baixe `MeuKaraoke-X.Y-windows-setup.exe` na **[página de Releases](https://github.com/asilvamaia/meu-karaoke/releases/latest)**.
- **macOS (`.dmg`):** baixe `MeuKaraoke-X.Y-macos-arm64.dmg`, arraste `MeuKaraoke.app` para *Aplicativos* e na primeira abertura clique com o botão direito → **Abrir**.
- **Linux (`.deb` / `.AppImage`):** baixe `MeuKaraoke-X.Y-linux-x86_64.deb` (Ubuntu/Debian/Mint) ou `MeuKaraoke-X.Y-linux-x86_64.AppImage` (qualquer distribuição).
- **Manual completo do usuário (PDF):** [meukaraoke.app.br/manual](https://meukaraoke.app.br/manual).

**Não é necessário instalar Python, FFmpeg, Deno ou yt-dlp separadamente** — tudo já vem empacotado.

> **Dica:** Suas músicas ficam salvas por padrão em `C:\Users\<SeuUsuario>\pikaraoke-songs` (ou na pasta que você escolher nas Configurações).

______________________________________________________________________

## Principais Recursos e Diferenciais deste Port

- **Executável e Instalador Standalone para Windows (`MeuKaraoke.exe`)**
  - Empacotado com PyInstaller + Inno Setup, incluindo `FFmpeg` (com filtro `librubberband` para mudança de tom), `FFprobe`, `Deno` (runtime JS) e `yt-dlp`.
  - **Seletor de Monitor da TV (Tela 2):** detecta todos os monitores conectados e permite abrir a tela cheia do karaokê diretamente na TV com 1 clique.
  - **Seletor de Pasta de Músicas na Interface:** escolha qualquer pasta (incluindo HD externo) pelo explorador nativo do Windows direto em *Configurações*.
  - **Backup e Restauração (.zip):** exporte e restaure configurações, cantores, favoritos e histórico em um único arquivo `.zip`.
  - Liberação automática no Firewall do Windows durante a instalação (e remoção limpa ao desinstalar).
- **Atualizações Automáticas (App + Componentes)**
  - Ao abrir o aplicativo no Windows, ele verifica novas releases no GitHub e pergunta se você deseja baixar e atualizar na hora.
  - Banner de atualização na interface web para administradores.
  - Painel **Atualização de Componentes** em *Configurações* para atualizar individualmente ou de uma só vez: **Meu Karaokê**, **yt-dlp**, **FFmpeg** e **Deno** (também disponível via atalho no Menu Iniciar).
- **Interface Web Moderna 100% em Português (Brasil)**
  - Tema escuro *Karaoke Night* com efeito *glassmorphism*.
  - **Barra de navegação inferior fixa no celular** (Início, Fila com contador ao vivo, Músicas e Adicionar).
  - **Mini-player flutuante persistente** ao navegar pelas páginas.
  - **Busca unificada instantânea** na tela inicial (filtra a biblioteca local em tempo real + atalho direto para o YouTube).
  - **Painel "Minha Vez"** na Fila com posição, tempo estimado de espera (**ETA**) e miniaturas dos vídeos do YouTube.
  - **Suporte PWA** — os convidados podem adicionar o Meu Karaokê à tela inicial do celular como se fosse um app nativo.
  - **Modo Dueto e Reações ao Vivo na TV:** os convidados podem ativar o modo dueto (`Nome 1 & Nome 2`) em 1 toque e enviar reações animadas (`👏`, `❤️`, `🔥`, `⭐`, `🎉`) que flutuam ao vivo na tela da TV durante a música!
  - **🏆 Pódio da Noite e 🎤 Chamada de Palco na TV:** ranking ao vivo do Top 3 cantores na tela inicial e aviso animado em destaque na TV chamando o próximo cantor entre as músicas.
  - **✨ Assistente de Primeiro Uso (30s):** guia rápido na primeira abertura para escolher nome da festa, pasta das músicas e monitor da TV, além do botão **Abrir Tela da TV** no menu principal e **Visualizador de Logs** em *Configurações*.
  - Botão **Sair do Meu Karaokê** acessível diretamente no menu principal.
- **Busca e Organização Inteligente da Biblioteca**
  - Quantidade de resultados da busca no YouTube configurável em *Configurações* (5, 10, 15, 20, 30 ou 50), com **sugestões rápidas por estilo musical** (*Sertanejo, Pagode, Rock Nacional, MPB, Anos 80/90, Pop, Infantil, Axé*).
  - **Paginação sem duplicatas** (*Anterior / Próximo*) na busca do YouTube e **aviso automático de músicas parecidas já baixadas** (toque em 1 clique sem baixar de novo).
  - **Limpeza automática e Organizador em lote:** remove códigos de catálogo (ex.: `17498 - ...`) e termos como `"karaoke"` / `"playback"`, padronizando como **`Nome do Artista - Nome da Música`** — tanto ao baixar quanto em lote nas músicas antigas via *Configurações → Organizar nomes da biblioteca*.
- **Recursos completos do PiKaraoke**
  - Mudança de tom (semitons) em tempo real e memorização de tom por cantor/música.
  - Gerenciamento de sessões, histórico de reproduções, rankings, favoritos, fila justa (rodízio), modo KJ e passthrough de microfone.

______________________________________________________________________

## Como Usar na Festa

1. Abra o **Meu Karaokê** pelo atalho na Área de Trabalho ou Menu Iniciar.
2. A tela da TV (Splash) abrirá automaticamente com o **QR Code** e o endereço local (ex.: `http://192.168.0.x:5555`).
3. Conecte os celulares na **mesma rede Wi-Fi** do PC, escaneie o QR Code e comece a cantar!

______________________________________________________________________

## Compilar e Publicar Novas Versões (Desenvolvimento)

### Pré-requisitos no Windows

- Python 3.10+
- [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install -e --id JRSoftware.InnoSetup`)
- [GitHub CLI](https://cli.github.com/) (`gh`) autenticado (apenas para publicar Releases)

### Gerar Executável e Instalador localmente

```powershell
powershell -ExecutionPolicy Bypass -File build_scripts\windows\build_windows.ps1
```

Os artefatos são gerados em `dist\MeuKaraoke\MeuKaraoke.exe` e `dist\MeuKaraoke-<versão>-windows-setup.exe`.

### Publicar uma nova versão no GitHub (dispara update automático para todos os usuários)

```powershell
powershell -ExecutionPolicy Bypass -File build_scripts\windows\publish_release.ps1 -Version "1.24.0" -Notes "Descrição das novidades"
```

### Rodar os testes unitários

```powershell
.venv\Scripts\pytest.exe tests/unit -q
```

______________________________________________________________________

## Roadmap / Implementações Futuras

- **Importação de Playlists do YouTube:** baixar playlists inteiras de karaokê de uma só vez para montar a biblioteca rapidamente.
- **Remoção Vocal com IA (opcional):** transformar músicas comuns em versões karaokê removendo a voz principal automaticamente.

______________________________________________________________________

## Política de Assinatura de Código (Code Signing Policy)

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org) *(pending approval)*.

- **Committers & Reviewers:** Repository maintainers (`@asilvamaia`) review all changes and approve release builds.
- **Privacy & Safety:** Meu Karaokê runs locally on the user's machine/LAN, does not collect telemetry, does not transmit personal data to third parties, and contains no malware or adware.
- **Build Integrity:** Official Windows installers are built transparently from public source via GitHub Actions (`.github/workflows/windows-release.yml`).

______________________________________________________________________

## Créditos e Licença

Este projeto é derivado do **[PiKaraoke](https://github.com/vicwomg/pikaraoke)** criado por **Vic Wong** e colaboradores, licenciado sob a **GNU General Public License v3.0 (GPL-3.0)**. Veja o arquivo [docs/LICENSE](docs/LICENSE) para mais detalhes.
