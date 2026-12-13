# Archivio — design

## Para que serve
Baixar um curso inteiro de um canal, grupo ou tópico do Telegram em que o usuário já está, e organizá-lo em pastas por módulo, com aulas numeradas. O objetivo é assistir em ordem, fora do Telegram, sem precisar clicar em cada hashtag.

## Objetivos
- Ler a mensagem de índice (`= módulo`, `== aula`, linhas de `#tags`) e montar o mapa tag → pasta + nome do arquivo.
- Baixar em paralelo (padrão 3), com arquivo `.part` e retomada.
- `--simular` mostra a árvore sem baixar. `--extras` também baixa as mídias sem tag.
- No fim, listar as tags do índice que não foram encontradas no chat.

## Fora do escopo
Interface gráfica, vários cursos por execução, cursos que não usam esse formato de índice.

## O que contaria como falha
Salvar um vídeo no lugar de outro (aula errada). Apagar ou sobrescrever um arquivo completo. Deixar a sessão de login ou o `.env` irem para o repositório, que é **público**.

## Abordagem
Um único pacote Python pequeno: `archivio/indice.py` é o parser, puro e testável; `archivio/__main__.py` cuida do Telegram, do download e da linha de comando. Usa Telethon e, se estiver instalado, cryptg. Os testes usam pytest. Havia praticamente um caminho só; as alternativas (Pyrogram, script de arquivo único) não trazem vantagem: o pedido foi Telethon, e separar o parser é o que torna os testes possíveis.

## Regras do parser
- `= N. Nome` → módulo. Pasta = `Nome`. Se o nome não começar com "Módulo", a pasta vira `NN - Nome` (decisão minha, para manter a ordem).
- `== N. Nome` → aula; o arquivo fica `NN - Nome`, mantendo a numeração original, com buracos.
- Uma linha só com hashtags → arquivos da aula atual. Com várias tags, `(parte 1)`, `(parte 2)`…
- Outra linha curta, sem tags, seguida de uma linha de tags e fora de qualquer aula (ex.: "Documents") → cabeçalho solto; vira pasta própria.
- Todo o resto (avisos, "Bons estudos!", créditos, "Clique aqui…") é ignorado.
- Título: tirar "mp4" grudado no fim e limpar para o Windows (`<>:"/\|?*`, espaços duplos, ponto ou espaço no fim, nomes reservados, limite de tamanho).

## Busca e download
- Se o link tiver tópico, a busca fica só naquele tópico (decisão minha; evita pegar o `#F01` de outro curso).
- O chat é percorrido uma vez. Se a mesma tag aparecer em mais de uma mensagem, vale a mais antiga, e o script avisa.
- Álbuns: uma mídia sem legenda herda as tags da mensagem com legenda do mesmo álbum (decisão minha).
- Índice dividido: se a mensagem seguinte do mesmo autor continuar o formato de índice, ela é lida também (decisão minha).
- Extensão: vem da mídia real. Documentos sem módulo usam o nome original do arquivo, quando houver.
- Retomada: se o arquivo final existe com o mesmo tamanho, pula. Senão, baixa para `.part` e renomeia no fim.

## Configuração
`TG_API_ID` e `TG_API_HASH` vêm do ambiente ou do `.env`. A sessão fica em `archivio.session`. `.env`, `*.session` e downloads vão no `.gitignore`.

## Fica para quem constrói
Formato do progresso no terminal, nomes internos e estrutura dos testes.
