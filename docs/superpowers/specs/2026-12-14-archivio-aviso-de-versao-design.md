# Archivio — aviso de versão nova (design curto)

**Por quê:** o app é distribuído como pasta portátil pelas Releases do GitHub; quem usa precisa saber quando sai versão nova e como instalar sem se perder.

**Decisão do Pedro:** só avisar (sem atualizar sozinho) e mostrar as instruções de instalação com o mesmo tutorial animado. Teto da pasta portátil sobe de 80 para 150 MB.

**Abordagens consideradas:** A) só avisar e abrir a página da Release; B) baixar, conferir SHA-256 e trocar a pasta sozinho, com backup. Escolhida: A + guia animado (mais simples, não tem como quebrar a instalação).

**Como funciona:**
- Ao abrir, no máximo 1x por dia e numa thread, consulta `api.github.com/repos/Vasconcelos39/Archivio/releases/latest`. Sem internet ou erro: silêncio.
- Versão do app em `archivio/__init__.py` (`__version__`); a release automática falha se a tag não bater.
- Versão mais nova que a instalada → faixa azul clara abaixo do topo: "Nova versão X disponível · Como atualizar · ×". O × ignora aquela versão até sair outra.
- "Como atualizar" abre o guia (mesma janela/estilo do tutorial, PT/EN, claro/escuro), cenas a1–a3:
  1. Baixe a versão: página da Release, clique no arquivo do sistema; botão "Abrir página de download".
  2. Extraia a pasta: botão direito → Extrair tudo; login e config ficam fora da pasta, pode apagar a antiga.
  3. Abra o novo: dois cliques; no Windows lembra do SmartScreen, no Linux do `chmod +x`.
- Animações desenhadas no estilo Windows; só o texto muda por sistema.

**Fora do escopo:** atualização automática (opção B).
