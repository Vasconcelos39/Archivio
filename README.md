# Archivio

Baixa um curso inteiro de um canal, grupo ou tópico do Telegram e organiza em pastas usando a mensagem de índice do curso:

```
= 1. Módulo 01
== 1. Boas Vindas
#F01
```

vira `Nome do chat/Módulo 01/01 - Boas Vindas.mp4`.

## 1. Pegar api_id e api_hash

1. Entre em <https://my.telegram.org> com o seu número.
2. Abra **API development tools** e crie um app (o nome e a descrição podem ser quaisquer).
3. Copie o `api_id` e o `api_hash`.
4. Copie `.env.example` para `.env` e preencha:

```
TG_API_ID=1234567
TG_API_HASH=abcdef0123456789...
```

O `.env` e o arquivo `archivio.session` (seu login) nunca devem ir para o Git; o `.gitignore` já cuida disso. **Quem tiver o `.session` entra na sua conta.**

## 2. Instalar

```
py -m pip install -r requirements.txt
py -m pip install cryptg   # opcional, deixa o download muito mais rápido
```

## 3. Rodar

No Telegram, clique com o botão direito na mensagem de índice → **Copiar link**. Depois:

```
py -m archivio "https://t.me/c/1234567890/55" --simular
py -m archivio "https://t.me/c/1234567890/55" --destino D:\Cursos
```

Na primeira vez ele pede seu telefone e o código que chega no Telegram; depois o login fica salvo.

| Opção | O que faz |
|---|---|
| `--simular` | só mostra a árvore de pastas e arquivos, sem baixar |
| `--destino PASTA` | onde salvar (padrão: pasta atual) |
| `--paralelo N` | downloads ao mesmo tempo (padrão: 3) |
| `--extras` | mídias sem tag do índice vão para `Extras/` |

Se cair no meio, é só rodar o mesmo comando de novo: o que já está completo é pulado. No fim ele lista as tags do índice que não achou no chat.

## Testes

```
py -m pytest
```
