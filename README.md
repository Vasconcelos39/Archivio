# Archivio

**[English below](#english)**

Baixa um curso inteiro de um canal, grupo ou tópico do Telegram e já organiza em pastas, usando a mensagem de índice do curso:

```
= 1. Módulo 01
== 1. Boas Vindas
#F01
```

vira `Nome do chat/Módulo 01/01 - Boas Vindas.mp4`.

![Tela principal](docs/imagens/principal.png)

> **Você é responsável pelo que baixa.** O Archivio só baixa o que a sua própria conta já consegue ver no Telegram. Respeite os direitos de quem fez o curso e as regras do canal.

## Baixar e abrir

1. Vá em [Releases](https://github.com/Vasconcelos39/Archivio/releases) e baixe o arquivo do seu sistema:
   - Windows: `Archivio-vX.Y.Z-windows.zip`
   - Linux: `Archivio-vX.Y.Z-linux.tar.gz`
2. Extraia a pasta onde quiser. Não precisa instalar nada.
3. Abra o `Archivio.exe` (Windows) ou o `Archivio` (Linux) dentro da pasta.

**Windows:** o app não tem assinatura digital, então o SmartScreen pode avisar na primeira vez. Clique em **Mais informações → Executar assim mesmo**.

**Linux:** se ele não abrir com dois cliques, rode no terminal, dentro da pasta:

```
chmod +x Archivio
./Archivio
```

## Primeiro uso

Na primeira vez abre um tutorial de 3 passos. Para ver de novo, clique no **?** no canto da tela.

1. **Chave de API.** Em <https://my.telegram.org>, entre com o seu número, abra **Development Tools** e crie um app (título e nome curto podem ser quaisquer). Copie o `api_id` e o `api_hash` para o tutorial. Cada pessoa usa a própria chave, que fica salva só no seu computador.
2. **Link do índice.** No Telegram, clique com o botão direito na mensagem que lista os módulos e as #tags e escolha **Copiar link**.
3. **Baixar.** Clique em **Ver curso**, marque os cursos que quer, escolha a pasta e clique em **Baixar**. Na primeira vez ele pede seu telefone e o código que chega no Telegram, só para entrar na sua conta.

![Passo 1 do tutorial](docs/imagens/tutorial-1.png)
![Passo 2 do tutorial, tema escuro](docs/imagens/tutorial-2-escuro.png)

O que mais ele faz:

- **Pausar e continuar:** se fechar ou a internet cair, é só abrir de novo. O que já está completo é pulado.
- **Extras:** vídeos e arquivos do canal que não estão no índice vão para a pasta `Extras/`, se você marcar a opção.
- **Idiomas e tema:** português ou inglês, claro ou escuro. Fica na engrenagem ⚙.
- No fim ele mostra as tags do índice que não encontrou no chat.
- **Versão nova:** quando sai uma versão nova aqui no GitHub, aparece um aviso no topo do app com o passo a passo animado para atualizar.

O login e as configurações ficam em `%APPDATA%\Archivio` (Windows) ou `~/.config/archivio` (Linux). **Quem tiver o arquivo `archivio.session` entra na sua conta: não compartilhe.** Para sair, use ⚙ → Sair da conta.

## Rodar pelo código

Precisa do Python 3.13 ou mais novo.

```
py -m pip install -r requirements.txt
py -m archivio.gui
```

Também existe a versão de terminal, que usa a mesma chave e o mesmo login da janela (ou `TG_API_ID`/`TG_API_HASH` num arquivo `.env`, veja `.env.example`):

```
py -m archivio "https://t.me/c/1234567890/55" --simular
py -m archivio "https://t.me/c/1234567890/55" --destino D:\Cursos
```

| Opção | O que faz |
|---|---|
| `--simular` | só mostra a árvore de pastas e arquivos, sem baixar |
| `--destino PASTA` | onde salvar (padrão: pasta atual) |
| `--paralelo N` | downloads ao mesmo tempo (padrão: 3) |
| `--extras` | mídias sem tag do índice vão para `Extras/` |

Testes: `py -m pytest`. Pasta portátil: `py -m pip install pyinstaller` e `py -m PyInstaller archivio.spec` (sai em `dist/Archivio`). Ao publicar uma tag `v*`, o GitHub Actions gera as pastas de Windows e Linux e anexa à Release.

---

## English

Archivio downloads a whole course from a Telegram channel, group or topic and sorts it into folders, using the course's index message (`= module`, `== lesson`, `#tags`).

> **You are responsible for what you download.** Archivio only downloads what your own Telegram account can already see. Respect the course authors' rights and the channel's rules.

1. Download the file for your system from [Releases](https://github.com/Vasconcelos39/Archivio/releases), extract it anywhere and open `Archivio.exe` (Windows) or `Archivio` (Linux). Nothing to install.
   - Windows: the app is not code-signed. If SmartScreen warns you, click **More info → Run anyway**.
   - Linux: if it doesn't open, run `chmod +x Archivio && ./Archivio` inside the folder.
2. A 3-step tutorial opens the first time (the **?** button shows it again). It covers getting your own API key at <https://my.telegram.org>, copying the index message link, and downloading.
3. The language (English/Portuguese) and the theme (light/dark) are under ⚙.
4. When a new version is released, a banner at the top of the app shows an animated step-by-step guide to update.

Your login is stored in `%APPDATA%\Archivio` or `~/.config/archivio`. **Anyone with `archivio.session` can access your account: don't share it.**

From source: `pip install -r requirements.txt`, then `python -m archivio.gui`. The command-line version is `python -m archivio`, and its messages are in Portuguese.
