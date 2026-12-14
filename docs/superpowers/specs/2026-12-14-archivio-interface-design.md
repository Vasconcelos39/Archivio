# Archivio — interface gráfica e distribuição

Continua `2026-12-13-archivio-design.md` (o núcleo: índice → pastas, download com retomada), que já funciona pela linha de comando e foi validado num curso real (286 aulas, 22,7 GB).

## Para que serve
Deixar o Archivio público no GitHub para qualquer pessoa usar **sem saber Python nem terminal**: baixar uma pasta, extrair, dar dois cliques, seguir um tutorial e baixar um curso.

## Objetivos
- Interface gráfica com os mockups aprovados (canvas "Archivio — opções de visual": telas `Main` = tema claro, `Escuro` = tema escuro, `Tutorial1..3`).
- Tutorial de 3 passos na primeira execução, com animações; botão `( ? )` reabre.
- Idiomas **português e inglês**; tema **Sistema / Claro / Escuro**.
- Cada pessoa usa o **próprio** `api_id`/`api_hash`, pedidos no tutorial.
- Pasta portátil para **Windows** (`.zip`) e **Linux** (`.tar.gz`), gerada pelo GitHub Actions e publicada nas Releases.
- A linha de comando atual continua funcionando.

## Fora do escopo (por enquanto)
macOS; reportar índice não reconhecido (fase seguinte); atualização automática; vários cursos na fila; instalador.

## O que contaria como falha
- Qualquer coisa que pareça o app oficial do Telegram (logo, nome): o app pede telefone e código, e isso viraria cara de golpe.
- Sessão de login ou chave de API indo parar no repositório, no zip ou em log.
- Interface travando durante o download (o download não pode rodar na thread da janela).
- Perder ou corromper um arquivo já completo; a regra `.part` + renomear no fim continua.

## Abordagens consideradas
1. **Kit da janela** — CustomTkinter (**escolhido**: leve, ~30 MB, fácil de ler/aprender, dá conta do visual), PySide6 (mais bonito por padrão, 150–200 MB, mais código), página web local (servidor por trás, fechar a aba não fecha o app). Escolhido pelo usuário.
2. **Animações do tutorial** — (a) **pré-renderizadas a partir dos próprios mockups HTML** para WebP animado, tocadas quadro a quadro na janela (**escolhido**: fica idêntico ao que foi aprovado, alta qualidade, sem dados reais); (b) desenhadas em código no `Canvas` do Tk (muito código, resultado inferior). O usuário escolheu "animações desenhadas" e pediu qualidade alta; (a) é a forma de entregar exatamente isso.
3. **Onde guardar config/sessão** — (a) **pasta do usuário** (`%APPDATA%\Archivio` no Windows, `~/.config/archivio` no Linux) (**escolhido**, decisão minha); (b) dentro da pasta portátil. Com (b), quem compartilhar a pasta entrega o login do Telegram junto.

## Como o usuário vê
- **Tela principal** (mockup `Main`/`Escuro`): cabeçalho "Archivio" + "Conectado como <nome>" + `( ? )` + `⚙`. Cartão com *Link do índice* [Ver curso] e *Salvar em* [Escolher…]. Lista de cursos do índice (módulos de 1º nível, com nº de aulas, tamanho e estado: pendente / % / ✓ pronto), expansível para ver as aulas. Rodapé: *Extras*, *Paralelo* (1–8, padrão 3), barra de progresso com "N de M · X de Y GB · velocidade · tempo restante", botão **Baixar / Pausar / Continuar**.
- "Ver curso" = o atual `--simular`: lê índice e chat e preenche a lista; nada é baixado.
- **Pausar** cancela os downloads em andamento (os `.part` locais são refeitos); **Continuar**/reabrir o app pula o que já está completo (regra atual de tamanho igual).
- Ao terminar: aviso com quantas aulas baixaram, falhas (com "Tentar de novo") e tags do índice não encontradas.
- **⚙**: Idioma (Português/English), Tema (Sistema/Claro/Escuro), "Sair da conta" (apaga sessão) e "Trocar chave de API".
- **Primeira execução** (sem `api_id` salvo): tutorial passo 1 (chave, com campos), 2 (link, com campo), 3 (pronto). "Pular tutorial" existe, mas sem chave não dá para baixar; o app volta ao passo 1 quando a pessoa tentar.
- **Login** (sem sessão válida, ao clicar Ver curso): janelinhas pedindo telefone → código → senha de duas etapas (se houver), com mensagens de erro claras (código errado, número inválido, muitas tentativas).
- **Erros comuns em linguagem simples**: link inválido, mensagem sem índice, sem acesso ao chat, sem internet, disco cheio, pasta sem permissão.

## Idiomas
Textos em `archivio/locales/pt.json` e `en.json` (mesmas chaves). Idioma inicial: `pt` se o locale do sistema começa com `pt`, senão `en`. As animações existem nas duas línguas (os textos dentro delas vêm do mesmo idioma). A linha de comando continua só em português (decisão minha; muda pouco quem usa terminal).

## Distribuição
- PyInstaller em modo pasta (`onedir`), executável `Archivio.exe` / `Archivio`, com cryptg incluído.
- GitHub Actions: ao criar uma tag `v*`, constrói em `windows-latest` e `ubuntu-latest`, roda os testes e anexa `Archivio-<versão>-windows.zip` e `Archivio-<versão>-linux.tar.gz` à Release. Repositório público: Actions e Releases sem custo; confirmar na conta antes de ativar.
- README: o que é, download, tutorial com prints, aviso **"você é responsável pelo que baixa"**, como rodar pelo código.
- Commits e push **sem coautor**.

## Decisões do usuário após a revisão
- **Caixinha por curso** na lista (cada pasta de 1º nível), todas marcadas por padrão. Baixar pega só os marcados; contagem de aulas, GB e progresso acompanham a seleção. A seleção é por sessão (não fica salva). `--extras` não depende da seleção.
- **Sem assinatura digital.** README e página da Release explicam o aviso do SmartScreen ("Mais informações → Executar assim mesmo") e, no Linux, o `chmod +x` se preciso.

## Decisões complementares (minhas, após a revisão)
- **Mockups no repositório:** os arquivos do canvas vão para `design/mockups/` (`Main`, `Escuro`, `Tutorial1..3`, `.dc.html`). Animados: `Tutorial1` (my.telegram.org → Credentials, copiar api_id, revelar e copiar api_hash), `Tutorial2` (botão direito na mensagem de índice → Copy Post Link → aviso) e `Tutorial3` (entrada dos cartões). Só existem em PT; a versão EN é feita trocando os textos ao renderizar (o menu do Telegram já está em inglês nos mockups; em PT ele continua em inglês porque é o que aparece no Telegram da maioria).
- **Uma config só, para CLI e interface:** `config.json` e `archivio.session` ficam na pasta do usuário. A CLI passa a ler de lá também; variáveis `TG_API_ID`/`TG_API_HASH` e `.env` continuam valendo e têm prioridade. Na primeira execução, se existir `archivio.session` na pasta do projeto e nenhuma na pasta do usuário, ela é copiada (o login atual não se perde).
- **`api_hash` em JSON simples** na pasta do usuário (no Linux com permissão 600). Sem keyring: a sessão do Telegram, que é bem mais sensível, já fica nessa pasta e sem keyring também.
- **O que a config lembra:** último link, pasta de destino, paralelo, extras, idioma e tema. A lista do curso não é guardada; reabre com "Ver curso".
- **"Curso" na lista** = cada pasta de 1º nível do índice: no formato de formação (`= curso / == módulo`) são os cursos; no formato `= Módulo / == aula`, são os módulos.

## O que fica para quem constrói
Estrutura interna dos módulos da interface; como a thread do Telethon conversa com a janela (fila + `after()` é o caminho óbvio); ferramenta para renderizar os mockups em WebP (Playwright é o óbvio); nomes de chaves de tradução; testes da interface além de: núcleo continua testado, paridade de chaves entre `pt.json` e `en.json`, leitura/gravação da config.
