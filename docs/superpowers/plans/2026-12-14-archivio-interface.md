# Archivio — interface gráfica: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Janela CustomTkinter (PT/EN, claro/escuro) com tutorial animado, distribuída como pasta portátil Windows/Linux pelas Releases do GitHub.

**Architecture:** O que hoje está em `__main__.py` vira um núcleo reutilizável (`nucleo.py`) com callbacks de progresso e cancelamento; CLI e interface usam o mesmo núcleo e a mesma config (`config.py`). A interface roda o Telethon numa thread própria com loop asyncio e conversa com a janela por filas. Animações do tutorial são renderizadas uma vez, a partir de HTML, para WebP animado e tocadas quadro a quadro.

**Tech Stack:** Python 3.13+, Telethon, cryptg, customtkinter, Pillow, PyInstaller; Playwright só como ferramenta de desenvolvimento (render das animações); GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-14-archivio-interface-design.md` (e o núcleo em `2026-12-13-archivio-design.md`)

## Global Constraints
- Commits e push **sem** linha Co-Authored-By.
- Nada do logo/nome do Telegram como identidade do app; ícone = a caixa de arquivo dos mockups, nome "Archivio".
- Config e sessão em `%APPDATA%\Archivio` (Windows) / `$XDG_CONFIG_HOME/archivio` ou `~/.config/archivio` (Linux); `config.json` com permissão 600 no Linux. Nunca logar `api_hash`, telefone ou código.
- `TG_API_ID`/`TG_API_HASH` (ambiente ou `.env`) têm prioridade sobre a config.
- Paleta (dos mockups): claro — fundo `#F4F4F5`, cartão `#FFFFFF`, texto `#0F0F0F`, secundário `#707579`, borda `#E4E4E7`, campo `#F1F1F3`, botão `#1F74CC`, destaque `#3390EC`, ok `#2E9E5B`; escuro — `#0E1621`, `#17212B`, `#F5F5F5`, `#8B98A5`, `#243140`, `#0E1621`, `#2B6CB0`, `#3390EC`, `#5FCB8A`. Fonte Roboto empacotada.
- Download nunca na thread da janela; regra `.part` + renomear no fim mantida.
- Toda string visível vem de `locales/pt.json`/`en.json`; a CLI continua em português.

## Review Focus
1. Fechar a janela no meio do download: cancelar tarefas, desconectar o cliente, nenhum arquivo final incompleto (só `.part`). Teste na Task 1 (`baixar` cancelado não cria final).
2. Erros de login (código errado, número inválido, `SessionPasswordNeeded`, `FloodWait`) viram mensagens traduzidas, não traceback. Teste na Task 4 (mapa de exceções → chave de texto).
3. Link que não é índice / índice sem tags / chat sem acesso: mensagem clara, botão Baixar desabilitado. Teste na Task 1 (`ErroArchivio` com código) e Task 4.
4. Troca de idioma/tema em tempo de execução atualiza todos os textos (a janela recria o conteúdo). Verificação manual na Task 5.
5. Seleção vazia (nenhum curso marcado): Baixar desabilitado, totais zerados. Teste na Task 1 (`filtrar`).

---

### Task 1: Núcleo reutilizável + config

**Files:** Create `archivio/nucleo.py`, `archivio/config.py`, `tests/test_nucleo.py`, `tests/test_config.py`. Modify `archivio/__main__.py` (passa a ser só a CLI fina), `archivio/indice.py` (nada removido).

**Interfaces — Produces:**
- `config.py`: `pasta_config() -> Path`; `@dataclass Config: api_id: int|None, api_hash: str|None, idioma: str|None, tema: str = "sistema", ultimo_link: str = "", destino: str = "", paralelo: int = 3, extras: bool = False`; `carregar() -> Config` (aplica env/.env por cima); `salvar(c: Config) -> None`; `caminho_sessao() -> Path`; `migrar_sessao_antiga(projeto: Path) -> bool`.
- `nucleo.py`: `class ErroArchivio(Exception): codigo: str` (códigos: `link_invalido`, `sem_indice`, `sem_acesso`, `sem_credenciais`); `@dataclass Curso: nome: str, aulas: int, tamanho: int`; `@dataclass Analise: nome_chat: str, alvos: list[Alvo], faltando: list[str], avisos: list[str], originais: dict`; `async analisar(client, link: str, extras: bool) -> Analise`; `cursos(alvos) -> list[Curso]` (agrupa pelo 1º componente do caminho, na ordem); `filtrar(alvos, escolhidos: set[str]) -> list[Alvo]`; `@dataclass Progresso: feitos, total, bytes, bytes_total, velocidade: float, atual: str|None`; `async baixar(client, analise, alvos, raiz: Path, paralelo: int, ao_progresso: Callable[[Progresso], None], ao_arquivo: Callable[[Alvo, Exception|None], None]) -> int` (falhas; cancelável via `asyncio.CancelledError`).

- [ ] **Step 1: Testes**
  - `cursos` com alvos de 2 pastas de 1º nível → 2 `Curso` com contagem e soma certas, na ordem.
  - `filtrar(alvos, {"01 - A"})` só devolve os de `01 - A`; `filtrar(alvos, set()) == []`.
  - `baixar` com cliente falso (`download_media` que escreve bytes em `file`) cria os finais; com `download_media` que levanta `CancelledError` no meio, nenhum arquivo final existe e `CancelledError` propaga.
  - `ao_progresso` é chamado com `feitos` crescente e `bytes_total` = soma dos pendentes.
  - `config`: `salvar` + `carregar` ida e volta; `TG_API_ID` no ambiente vence a config; `migrar_sessao_antiga` copia `archivio.session` quando o destino não existe e não sobrescreve quando existe; no Linux (`skipif` Windows) `config.json` fica com modo `0o600`.
- [ ] **Step 2:** `py -m pytest -q` → novos testes FAIL.
- [ ] **Step 3:** Implementar movendo a lógica de `principal`/`baixar` de `__main__.py` para `nucleo.py` (mesmo comportamento: temp local + cópia em thread, `caminho_longo`, `precisa_baixar`). `velocidade` = média móvel de 5 s. CLI vira: carregar config → cliente com `caminho_sessao()` → `analisar` → imprimir árvore ou `baixar` com prints. `ErroArchivio` vira `sys.exit(mensagem em PT)`.
- [ ] **Step 4:** `py -m pytest -q` → tudo PASS; `py -m archivio <link do curso Python> --simular` mostra a mesma árvore de antes (286 arquivos).
- [ ] **Step 5:** Commit `"Núcleo reutilizável e config na pasta do usuário"`.

### Task 2: Idiomas

**Files:** Create `archivio/i18n.py`, `archivio/locales/pt.json`, `archivio/locales/en.json`, `tests/test_i18n.py`.

**Interfaces — Produces:** `idioma_do_sistema() -> str` (`"pt"` se `locale` começa com `pt`, senão `"en"`); `definir_idioma(codigo: str) -> None`; `t(chave: str, **valores) -> str` (formata com `str.format`; chave ausente → devolve a própria chave).

- [ ] **Step 1: Testes:** as duas línguas têm exatamente o mesmo conjunto de chaves; todo `{nome}` de uma chave existe na outra; `t("progresso", feitos=1, total=2, ...)` em `pt` e `en` diferem; `idioma_do_sistema()` com `locale` simulado `pt_BR` → `pt`, `en_US` → `en`, `None` → `en`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar; `locales/*.json` com todas as strings dos mockups (tela principal, ⚙, tutorial 1–3, login, erros de `ErroArchivio` e de login, resumo final). **Step 4:** PASS. **Step 5:** Commit `"Português e inglês"`.

### Task 3: Animações do tutorial

**Files:** Create `design/mockups/` (cópia dos `.dc.html` do canvas: Main, Escuro, Tutorial1–3), `design/tutorial/cena1.html`, `cena2.html`, `cena3.html`, `tools/renderizar_tutorial.py`, `archivio/assets/tutorial/` (12 WebP gerados), `requirements-dev.txt` (`playwright`).

**Interfaces — Produces:** arquivos `archivio/assets/tutorial/{1,2,3}-{pt,en}-{claro,escuro}.webp`, 584×250, loop infinito.

- [ ] **Step 1:** `cenaN.html` = só a área animada (584×250) do `TutorialN.dc.html`, HTML puro sem `support.js`, com CSS variables para as cores dos dois temas (`<html class="escuro">`) e textos em `data-i18n` preenchidos por `?lang=pt|en` a partir de `locales/*.json` (chaves `cena.*`). Menu do Telegram fica em inglês nas duas línguas (decisão do spec).
- [ ] **Step 2:** `renderizar_tutorial.py`: Playwright (Chromium) abre cada cena × idioma × tema, pausa as animações (`document.getAnimations()`), avança `currentTime` de 1000/25 ms por quadro durante a duração da cena, tira screenshot em `device_scale_factor=2` e reduz para 584×250 com Lanczos; Pillow salva WebP animado (`duration=40`, `loop=0`, `quality=82`, `method=6`).
- [ ] **Step 3:** Rodar `py tools/renderizar_tutorial.py` → 12 arquivos; cada um < 1,5 MB; abrir 2 no navegador e conferir que batem com o canvas (cursor cai nos ícones certos, sem corte).
- [ ] **Step 4:** Commit `"Animações do tutorial renderizadas dos mockups"`.

### Task 4: Trabalhador do Telegram (thread + filas)

**Files:** Create `archivio/gui/__init__.py`, `archivio/gui/trabalhador.py`, `tests/test_trabalhador.py`.

**Interfaces:**
- Consumes: `nucleo.analisar`, `nucleo.baixar`, `config.caminho_sessao`.
- Produces: `class Trabalhador(threading.Thread)` com `pedir(comando: tuple)` (`("analisar", link, extras)`, `("baixar", escolhidos: set[str], destino, paralelo)`, `("pausar",)`, `("sair_da_conta",)`, `("encerrar",)`), fila `eventos: queue.Queue` com tuplas `("precisa_login", etapa)` (`telefone`|`codigo`|`senha`), `("conectado", nome)`, `("analise", Analise, list[Curso])`, `("progresso", Progresso)`, `("arquivo", Alvo, erro|None)`, `("fim", falhas, faltando, avisos)`, `("erro", chave_i18n)`; `responder_login(valor: str)`. `erro_para_chave(e: Exception) -> str`.
- [ ] **Step 1: Testes:** `erro_para_chave` mapeia `PhoneCodeInvalidError`→`erro.codigo_invalido`, `PhoneNumberInvalidError`→`erro.telefone_invalido`, `FloodWaitError(seconds=30)`→`erro.espere`, `ErroArchivio("sem_indice")`→`erro.sem_indice`, exceção qualquer→`erro.desconhecido`; todas as chaves existem em `pt.json`. Com um cliente falso injetado, `("analisar", ...)` produz `("analise", ...)` na fila; `("pausar",)` durante `baixar` cancela e produz `("fim", ...)` sem arquivo final incompleto.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar: a thread cria o loop e o `TelegramClient(caminho_sessao())`; login via `client.start(phone=..., code_callback=..., password=...)` onde cada callback põe `("precisa_login", etapa)` e espera `responder_login` (`queue.Queue` de respostas). **Step 4:** PASS. **Step 5:** Commit `"Trabalhador do Telegram em thread"`.

### Task 5: Janela principal, ⚙ e login

**Files:** Create `archivio/gui/app.py`, `archivio/gui/tema.py`, `archivio/gui/dialogos.py`, `archivio/gui/__main__.py`, `archivio/assets/fontes/Roboto-*.ttf`, `archivio/assets/icone.png`/`.ico`. Modify `requirements.txt` (+`customtkinter`, `Pillow`).

**Interfaces:** Consumes `Trabalhador`, `t`, `Config`. Produces `main()` em `archivio/gui/__main__.py` (`py -m archivio.gui`).
- [ ] **Step 1:** `tema.py`: as duas paletas da Global Constraints + `aplicar(tema: "sistema"|"claro"|"escuro")` (customtkinter `set_appearance_mode`).
- [ ] **Step 2:** `app.py`: layout do mockup `Main` (cabeçalho com nome, `( ? )`, `⚙`; cartão link/destino; lista rolável de cursos com caixinha, nº de aulas, tamanho, estado; rodapé Extras/Paralelo/barra/texto/botão). Polling `after(100)` da fila de eventos. Botão principal: Baixar (desabilitado sem análise ou sem seleção) → Pausar → Continuar. Destino via `filedialog.askdirectory`. Lembra link/destino/paralelo/extras na config.
- [ ] **Step 3:** `dialogos.py`: login (telefone, código, senha com campo oculto), resumo final (baixadas, falhas com "Tentar de novo", tags faltando), menu ⚙ (idioma, tema, sair da conta, trocar chave). Trocar idioma/tema salva e recria o conteúdo da janela.
- [ ] **Step 4:** Fechar a janela no meio: confirma, manda `("encerrar",)`, espera a thread até 5 s.
- [ ] **Step 5:** Rodar `py -m archivio.gui`, fazer: Ver curso no link do curso Python (árvore = 12 cursos), desmarcar todos menos 2, Baixar para uma pasta de teste, Pausar, Continuar, trocar para inglês e para escuro. Screenshot de cada tema para o usuário. Commit `"Janela principal, configurações e login"`.

### Task 6: Tutorial na janela

**Files:** Create `archivio/gui/tutorial.py`. Modify `archivio/gui/app.py`.

**Interfaces:** Consumes os WebP da Task 3, `t`, `Config`. Produces `Tutorial(janela, config, ao_fechar)` (janela modal 640×620).
- [ ] **Step 1:** Player: Pillow `ImageSequence` → lista de `CTkImage`, troca de quadro com `after(duração)`; escolhe o arquivo por passo/idioma/tema; para quando a janela fecha.
- [ ] **Step 2:** Passos 1–3 com os textos e campos dos mockups; passo 1 valida `api_id` numérico e `api_hash` com 32 caracteres hex antes de "Próximo" e salva na config; passo 2 preenche o link na tela principal.
- [ ] **Step 3:** Abre sozinho quando a config não tem `api_id`; `( ? )` reabre; "Pular" fecha, e Ver curso sem chave reabre no passo 1.
- [ ] **Step 4:** Verificar manualmente em PT/EN e claro/escuro; screenshot para o usuário. Commit `"Tutorial animado"`.

### Task 7: Pasta portátil, Actions e README

**Files:** Create `archivio.spec` (PyInstaller), `.github/workflows/release.yml`. Modify `README.md`, `.gitignore` (`build/`, `dist/`).
- [ ] **Step 1:** `archivio.spec`: `onedir`, entrada `archivio/gui/__main__.py`, nome `Archivio`, inclui `archivio/locales`, `archivio/assets`, dados do customtkinter, cryptg; `console=False`; ícone.
- [ ] **Step 2:** Local: `py -m PyInstaller archivio.spec` → `dist/Archivio/Archivio.exe` abre a janela; tamanho da pasta < 150 MB (teto subiu de 80 para 150 MB em 2026-12-14, a pedido do Pedro: animações em 50 quadros/s e o guia de atualização).
- [ ] **Step 3:** `release.yml`: em `push` de tag `v*`, matrix `windows-latest`/`ubuntu-latest`: instalar deps (no Ubuntu `python3-tk`), `pytest`, PyInstaller, compactar (`Archivio-<tag>-windows.zip` / `Archivio-<tag>-linux.tar.gz`), `softprops/action-gh-release` anexa à Release. Antes de ativar, confirmar com o usuário os limites da conta (`gh api /repos/Vasconcelos39/Archivio`).
- [ ] **Step 4:** README: o que é; download e "extrair e rodar"; aviso do SmartScreen ("Mais informações → Executar assim mesmo") e `chmod +x` no Linux; tutorial com prints; **"Você é responsável pelo que baixa"**; como rodar pelo código e pela CLI; idiomas.
- [ ] **Step 5:** Commit `"Pasta portátil, release automática e README"`; push sem coautor só com o ok do usuário; tag `v1.0.0` só com o ok do usuário.
