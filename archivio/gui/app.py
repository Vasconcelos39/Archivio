"""Tela principal do Archivio (mockups Main = tema claro, Escuro = tema escuro)."""
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image

from .. import __version__, atualizacao
from .. import config as cfg
from ..i18n import definir_idioma, idioma_do_sistema, t
from . import dialogos, tema

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def _gb(n: int) -> str:
    texto = f"{n / 2**30:.1f}"
    return texto.replace(".", ",") if t("botao.baixar") == "Baixar" else texto


def _restante(segundos: float) -> str:
    minutos = int(segundos // 60)
    if minutos < 1:
        return t("tempo.menos_de_1")
    if minutos < 60:
        return t("tempo.min", min=minutos)
    return t("tempo.h_min", h=minutos // 60, min=minutos % 60)


class _Linha:
    """Uma linha da lista: caixinha com o nome do curso, aulas/tamanho e estado."""

    def __init__(self, pai, curso, ao_mudar):
        self.curso = curso
        self.var = ctk.BooleanVar(value=True)
        self.quadro = ctk.CTkFrame(pai, fg_color="transparent", height=44)
        self.quadro.pack(fill="x", padx=8)
        ctk.CTkCheckBox(self.quadro, text=curso.nome, variable=self.var, command=ao_mudar, font=tema.fonte(15),
                        text_color=tema.TEXTO, fg_color=tema.DESTAQUE, hover_color=tema.DESTAQUE,
                        border_color=tema.SECUNDARIO, checkbox_width=20, checkbox_height=20).pack(side="left", pady=8)
        self.estado = ctk.CTkLabel(self.quadro, text="", width=90, anchor="e", font=tema.fonte(13, "bold"),
                                   text_color=tema.OK)
        self.estado.pack(side="right")
        ctk.CTkLabel(self.quadro, text=t("curso.info", aulas=curso.aulas, gb=_gb(curso.tamanho)), width=150,
                     anchor="e", font=tema.fonte(13), text_color=tema.SECUNDARIO).pack(side="right")


class App(ctk.CTk):
    def __init__(self, config: cfg.Config | None = None, trabalhador=None, abrir_tutorial=True, buscar_versao=True):
        super().__init__(fg_color=tema.FUNDO)
        self.config_app = config or cfg.carregar()
        definir_idioma(self.config_app.idioma or idioma_do_sistema())
        tema.aplicar(self.config_app.tema)
        if trabalhador is None:
            from .trabalhador import Trabalhador
            trabalhador = Trabalhador()
        self.trabalhador = trabalhador
        self.trabalhador.start()

        self.title("Archivio")
        self.geometry("1000x700")
        self.minsize(820, 600)
        icone = ASSETS / "icone.png"
        if icone.exists():
            self._icone = ctk.CTkImage(Image.open(icone), size=(26, 26))
            if os.name == "nt" and (ASSETS / "icone.ico").exists():
                self.iconbitmap(str(ASSETS / "icone.ico"))
        else:
            self._icone = None

        # estado que sobrevive a trocar idioma/tema (a tela é redesenhada)
        self.nome_conta = None
        self.analise = None
        self.cursos = []
        self.marcados: dict[str, bool] = {}
        self.modo = "baixar"  # baixar | pausar | continuar
        self.progresso = None
        self.feitos_por_curso: dict[str, int] = {}
        self.falhas_por_curso: dict[str, int] = {}
        self.ok_total = 0
        self.motivo_falha = None  # texto do primeiro erro de arquivo, para o resumo do fim

        self.montar()
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        self.after(100, self.ler_eventos)
        if self.config_app.api_id and cfg.caminho_sessao().exists():
            self.trabalhador.pedir(("conectar",))
        if abrir_tutorial and not self.config_app.api_id:
            self.after(400, self.abrir_tutorial)
        if buscar_versao and atualizacao.precisa_buscar(self.config_app, time.time()):
            # rede fora da janela; a resposta volta pela mesma fila dos eventos do Telegram
            threading.Thread(target=lambda: self.trabalhador.eventos.put(("versao", atualizacao.buscar())),
                             daemon=True, name="versao").start()

    # ---------- montagem da tela ----------
    def montar(self):
        for filho in self.winfo_children():
            if not isinstance(filho, ctk.CTkToplevel):
                filho.destroy()
        self.linhas = []

        topo = ctk.CTkFrame(self, fg_color=tema.CARTAO, corner_radius=0, height=52)
        self.topo = topo
        topo.pack(fill="x")
        ctk.CTkLabel(topo, text="", image=self._icone, width=26).pack(side="left", padx=(20, 10), pady=12)
        ctk.CTkLabel(topo, text="Archivio", font=tema.fonte(18, "bold"), text_color=tema.TEXTO).pack(side="left")
        ctk.CTkButton(topo, text="⚙", width=32, height=32, corner_radius=16, fg_color="transparent",
                      hover_color=tema.SUAVE, text_color=tema.SECUNDARIO, font=tema.fonte(17),
                      command=self.abrir_configuracoes).pack(side="right", padx=(4, 16))
        ctk.CTkButton(topo, text="?", width=30, height=30, corner_radius=15, border_width=2, fg_color="transparent",
                      border_color=tema.SECUNDARIO, hover_color=tema.SUAVE, text_color=tema.SECUNDARIO,
                      font=tema.fonte(14, "bold"), command=self.abrir_tutorial).pack(side="right", padx=4)
        self.rotulo_conta = ctk.CTkLabel(topo, text="", font=tema.fonte(13), text_color=tema.SECUNDARIO)
        self.rotulo_conta.pack(side="right", padx=10)
        self._atualizar_conta()
        self._montar_faixa()

        corpo = ctk.CTkFrame(self, fg_color="transparent")
        corpo.pack(fill="both", expand=True, padx=24, pady=20)

        # cartão 1: link e destino
        c1 = ctk.CTkFrame(corpo, fg_color=tema.CARTAO, corner_radius=12)
        c1.pack(fill="x")
        c1.grid_columnconfigure(1, weight=1)
        self.campo_link = self._campo_linha(c1, 0, t("campo.link"), t("botao.ver_curso"), self.ver_curso)
        self.campo_destino = self._campo_linha(c1, 1, t("campo.destino"), t("botao.escolher"), self.escolher_destino)
        self.campo_link.insert(0, self.config_app.ultimo_link)
        self.campo_destino.insert(0, self.config_app.destino or str(Path.home() / "Downloads"))
        self.campo_link.bind("<Return>", lambda _: self.ver_curso())

        # cartão 3 (rodapé) antes do 2 para o 2 ocupar o resto
        c3 = ctk.CTkFrame(corpo, fg_color=tema.CARTAO, corner_radius=12)
        c3.pack(fill="x", side="bottom")
        self.var_extras = ctk.BooleanVar(value=self.config_app.extras)
        ctk.CTkCheckBox(c3, text=t("opcao.extras"), variable=self.var_extras, font=tema.fonte(14), text_color=tema.TEXTO,
                        fg_color=tema.DESTAQUE, hover_color=tema.DESTAQUE, border_color=tema.SECUNDARIO,
                        checkbox_width=18, checkbox_height=18).pack(side="left", padx=(20, 16), pady=14)
        ctk.CTkLabel(c3, text=t("opcao.paralelo"), font=tema.fonte(14), text_color=tema.SECUNDARIO).pack(side="left")
        self.menu_paralelo = ctk.CTkOptionMenu(c3, values=[str(i) for i in range(1, 9)], width=64, fg_color=tema.CAMPO,
                                               button_color=tema.BORDA, button_hover_color=tema.BORDA,
                                               text_color=tema.TEXTO)
        self.menu_paralelo.set(str(self.config_app.paralelo))
        self.menu_paralelo.pack(side="left", padx=(8, 20))
        self.botao_principal = ctk.CTkButton(c3, text="", width=130, height=44, corner_radius=10, fg_color=tema.BOTAO,
                                             hover_color=tema.BOTAO_HOVER, text_color="#FFFFFF",
                                             font=tema.fonte(15, "bold"), command=self.acao_principal)
        self.botao_principal.pack(side="right", padx=20)
        meio = ctk.CTkFrame(c3, fg_color="transparent")
        meio.pack(side="left", fill="x", expand=True)
        self.barra = ctk.CTkProgressBar(meio, height=6, progress_color=tema.DESTAQUE, fg_color=tema.BORDA)
        self.barra.pack(fill="x", pady=(4, 6))
        self.barra.set(0)
        self.rotulo_progresso = ctk.CTkLabel(meio, text="", font=tema.fonte(12), text_color=tema.SECUNDARIO, anchor="w")
        self.rotulo_progresso.pack(fill="x")

        # cartão 2: lista de cursos
        c2 = ctk.CTkFrame(corpo, fg_color=tema.CARTAO, corner_radius=12)
        c2.pack(fill="both", expand=True, pady=14)
        cab = ctk.CTkFrame(c2, fg_color="transparent")
        cab.pack(fill="x", padx=20, pady=(12, 6))
        self.rotulo_chat = ctk.CTkLabel(cab, text="", font=tema.fonte(16, "bold"), text_color=tema.TEXTO)
        self.rotulo_chat.pack(side="left")
        self.rotulo_resumo = ctk.CTkLabel(cab, text="", font=tema.fonte(13), text_color=tema.SECUNDARIO)
        self.rotulo_resumo.pack(side="left", padx=10)
        for texto, valor in ((t("lista.desmarcar_todos"), False), (t("lista.marcar_todos"), True)):
            ctk.CTkButton(cab, text=texto, width=10, height=28, fg_color="transparent", hover_color=tema.SUAVE,
                          text_color=tema.LINK, font=tema.fonte(13),
                          command=lambda v=valor: self.marcar_todos(v)).pack(side="right")
        self.lista = ctk.CTkScrollableFrame(c2, fg_color="transparent")
        self.lista.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.rotulo_vazio = ctk.CTkLabel(self.lista, text=t("lista.vazia"), font=tema.fonte(14),
                                         text_color=tema.SECUNDARIO)
        self._preencher_lista()
        self._atualizar_botao()
        self._mostrar_progresso()

    def _montar_faixa(self):
        """Faixa discreta abaixo do topo quando há versão nova (some com o ×)."""
        self.faixa = None
        versao = atualizacao.aviso(self.config_app, __version__)
        if not versao:
            return
        self.faixa = ctk.CTkFrame(self, fg_color=tema.SUAVE, corner_radius=0, height=40)
        self.faixa.pack(fill="x")
        self.rotulo_faixa = ctk.CTkLabel(self.faixa, text=t("atualizar.faixa", versao=versao), font=tema.fonte(13),
                                         text_color=tema.TEXTO)
        self.rotulo_faixa.pack(side="left", padx=(24, 10), pady=6)
        ctk.CTkButton(self.faixa, text=t("atualizar.como"), width=10, height=28, corner_radius=8,
                      fg_color="transparent", hover_color=tema.SUAVE_HOVER, text_color=tema.LINK,
                      font=tema.fonte(13, "bold"), command=self.abrir_guia_atualizacao).pack(side="left")
        ctk.CTkButton(self.faixa, text="×", width=28, height=28, corner_radius=14, fg_color="transparent",
                      hover_color=tema.SUAVE_HOVER, text_color=tema.SECUNDARIO, font=tema.fonte(16),
                      command=self.ignorar_versao).pack(side="right", padx=16)

    def ignorar_versao(self):
        self.config_app.versao_ignorada = self.config_app.versao_disponivel
        cfg.salvar(self.config_app)
        if self.faixa is not None:
            self.faixa.destroy()
            self.faixa = None

    def abrir_guia_atualizacao(self):
        from .tutorial import GuiaAtualizacao
        GuiaAtualizacao(self, self.config_app, self.config_app.versao_disponivel)

    def _campo_linha(self, pai, linha, rotulo, botao, acao):
        ctk.CTkLabel(pai, text=rotulo, font=tema.fonte(14), text_color=tema.SECUNDARIO, width=120,
                     anchor="w").grid(row=linha, column=0, padx=(20, 12), pady=(16 if linha == 0 else 6, 6 if linha == 0 else 16))
        campo = ctk.CTkEntry(pai, height=42, corner_radius=10, font=tema.fonte(15), fg_color=tema.CAMPO,
                             border_color=tema.BORDA, text_color=tema.TEXTO)
        campo.grid(row=linha, column=1, sticky="ew", pady=(16 if linha == 0 else 6, 6 if linha == 0 else 16))
        ctk.CTkButton(pai, text=botao, width=130, height=42, corner_radius=10, fg_color=tema.SUAVE,
                      hover_color=tema.SUAVE_HOVER, text_color=tema.LINK, font=tema.fonte(15, "bold"),
                      command=acao).grid(row=linha, column=2, padx=20, pady=(16 if linha == 0 else 6, 6 if linha == 0 else 16))
        return campo

    def _preencher_lista(self):
        for linha in self.linhas:
            linha.quadro.destroy()
        self.linhas = []
        if not self.cursos:
            self.rotulo_vazio.pack(pady=40)
            self.rotulo_chat.configure(text="")
            self.rotulo_resumo.configure(text="")
            return
        self.rotulo_vazio.pack_forget()
        for curso in self.cursos:
            linha = _Linha(self.lista, curso, self._ao_marcar)
            linha.var.set(self.marcados.get(curso.nome, True))
            self.linhas.append(linha)
        self._atualizar_estados()
        self.rotulo_chat.configure(text=self.analise.nome_chat)
        self._ao_marcar()

    def _atualizar_conta(self):
        self.rotulo_conta.configure(text=t("app.conectado", nome=self.nome_conta) if self.nome_conta else "")

    def _atualizar_estados(self):
        for linha in self.linhas:
            nome = linha.curso.nome
            if self.modo == "baixar" and self.progresso and nome in self.feitos_por_curso and not self.falhas_por_curso.get(nome):
                linha.estado.configure(text=t("curso.pronto"))
            elif self.feitos_por_curso.get(nome):
                linha.estado.configure(text=f"+{self.feitos_por_curso[nome]}")
            else:
                linha.estado.configure(text="")

    def _atualizar_botao(self):
        texto = {"baixar": t("botao.baixar"), "pausar": t("botao.pausar"), "continuar": t("botao.continuar")}[self.modo]
        pode = self.modo == "pausar" or (self.analise is not None and any(l.var.get() for l in self.linhas))
        self.botao_principal.configure(text=texto, state="normal" if pode else "disabled")

    def _mostrar_progresso(self):
        p = self.progresso
        # sem download, a barra fica toda cinza (o CTk desenharia uma bolinha azul no 0)
        self.barra.configure(progress_color=tema.BORDA if p is None else tema.DESTAQUE)
        if p is None:
            self.barra.set(0)
            self.rotulo_progresso.configure(text="")
            return
        if not p.bytes_total:
            self.barra.set(1 if self.modo == "baixar" else 0)
            self.rotulo_progresso.configure(text=t("progresso.inicio") if self.modo == "pausar" else "")
            return
        self.barra.set(p.bytes / p.bytes_total)
        restante = (p.bytes_total - p.bytes) / p.velocidade if p.velocidade > 0 else 0
        self.rotulo_progresso.configure(text=t("progresso", feitos=p.feitos, total=p.total, gb=_gb(p.bytes),
                                               gb_total=_gb(p.bytes_total),
                                               velocidade=f"{p.velocidade / 2**20:.1f}",
                                               restante=_restante(restante)))

    # ---------- ações ----------
    def _ao_marcar(self):
        self.marcados = {l.curso.nome: l.var.get() for l in self.linhas}
        escolhidos = [l.curso for l in self.linhas if l.var.get()]
        self.rotulo_resumo.configure(text=t("lista.resumo", cursos=len(escolhidos), aulas=sum(c.aulas for c in escolhidos),
                                            gb=_gb(sum(c.tamanho for c in escolhidos))))
        self._atualizar_botao()

    def marcar_todos(self, valor: bool):
        for linha in self.linhas:
            linha.var.set(valor)
        self._ao_marcar()

    def ver_curso(self):
        link = self.campo_link.get().strip()
        if not link or self.modo == "pausar":
            return
        self._salvar_preferencias()
        self.analise, self.cursos, self.progresso = None, [], None
        self.feitos_por_curso, self.falhas_por_curso = {}, {}
        self._preencher_lista()
        self.rotulo_vazio.configure(text=t("lista.analisando", n=0))
        self._atualizar_botao()
        self.trabalhador.pedir(("analisar", link, self.var_extras.get()))

    def escolher_destino(self):
        pasta = filedialog.askdirectory(parent=self, title=t("destino.dialogo"),
                                        initialdir=self.campo_destino.get() or str(Path.home()))
        if pasta:
            self.campo_destino.delete(0, "end")
            self.campo_destino.insert(0, pasta)
            self._salvar_preferencias()

    def acao_principal(self):
        if self.modo == "pausar":
            self.trabalhador.pedir(("pausar",))
            return
        escolhidos = {l.curso.nome for l in self.linhas if l.var.get()}
        if not escolhidos or self.analise is None:
            return
        if not self.campo_destino.get().strip():  # vazio baixaria na pasta em que o app foi aberto
            self.campo_destino.insert(0, str(Path.home() / "Downloads"))
        self._salvar_preferencias()
        self.feitos_por_curso, self.falhas_por_curso, self.ok_total = {}, {}, 0
        self.trabalhador.pedir(("baixar", escolhidos, self.campo_destino.get().strip(), int(self.menu_paralelo.get())))

    def _salvar_preferencias(self):
        c = self.config_app
        c.ultimo_link, c.destino = self.campo_link.get().strip(), self.campo_destino.get().strip()
        c.paralelo, c.extras = int(self.menu_paralelo.get()), self.var_extras.get()
        cfg.salvar(c)

    def aplicar_preferencias(self, idioma: str, tema: str):
        self._salvar_preferencias()
        self.config_app.idioma, self.config_app.tema = idioma, tema
        cfg.salvar(self.config_app)
        definir_idioma(idioma)
        globals()["tema"].aplicar(tema)
        self.montar()

    def abrir_configuracoes(self):
        dialogos.configuracoes(self, self.config_app.idioma or idioma_do_sistema(), self.config_app.tema,
                               self.aplicar_preferencias, self.trocar_chave, self.sair_da_conta)

    def _baixando(self) -> bool:
        """Trocar a chave ou sair desconecta o cliente: no meio do download, todos os arquivos falhariam."""
        if self.modo == "pausar":
            dialogos.erro(self, t("config.durante_download"))
            return True
        return False

    def trocar_chave(self):
        if not self._baixando():
            self.abrir_tutorial(passo=1)

    def sair_da_conta(self):
        if not self._baixando() and dialogos.confirmar(self, t("config.sair_confirma")):
            self.trabalhador.pedir(("sair_da_conta",))

    def abrir_tutorial(self, passo: int = 1):
        try:
            from .tutorial import Tutorial
        except ImportError:  # o tutorial chega na etapa 6
            return
        Tutorial(self, self.config_app, passo=passo, ao_definir_link=self._link_do_tutorial)

    def _link_do_tutorial(self, link: str):
        self.campo_link.delete(0, "end")
        self.campo_link.insert(0, link)

    def abrir_pasta(self):
        if self.analise is None:
            return
        destino = Path(self.campo_destino.get().strip())
        pasta = destino / self.analise.nome_chat
        if not pasta.exists():  # nada chegou a ser baixado: abre ao menos o destino
            pasta = destino
        try:
            self._abrir_no_sistema(pasta)
        except OSError:
            dialogos.erro(self, t("erro.pasta_nao_abre", pasta=pasta))

    def _abrir_no_sistema(self, pasta: Path):
        if os.name == "nt":
            os.startfile(pasta)
        else:
            subprocess.Popen(["xdg-open", str(pasta)])

    def fechar(self):
        if self.modo == "pausar" and not dialogos.confirmar(self, t("fechar.confirma")):
            return
        self.trabalhador.pedir(("encerrar",))
        self.trabalhador.join(5)
        self.destroy()

    # ---------- eventos do trabalhador ----------
    def ler_eventos(self, reagendar=True):
        try:
            while True:
                self._tratar(*self.trabalhador.eventos.get_nowait())
        except queue.Empty:
            pass
        if reagendar:
            self.after(100, self.ler_eventos)

    def _tratar(self, tipo, *dados):
        if tipo == "versao":
            atualizacao.registrar(self.config_app, dados[0], time.time())
            cfg.salvar(self.config_app)
            if self.faixa is None and atualizacao.aviso(self.config_app, __version__):
                self._montar_faixa()
                self.faixa.pack_configure(after=self.topo)  # logo abaixo do topo
        elif tipo == "precisa_login":
            self.trabalhador.responder_login(dialogos.pedir_login(self, dados[0]))
        elif tipo == "conectado":
            self.nome_conta = dados[0]
            self._atualizar_conta()
        elif tipo == "desconectado":
            self.nome_conta = None
            self._atualizar_conta()
        elif tipo == "lendo":
            self.rotulo_vazio.configure(text=t("lista.analisando", n=dados[0]))
        elif tipo == "analise":
            self.analise, self.cursos = dados
            self.marcados = {}
            self._preencher_lista()
        elif tipo == "baixando":
            self.modo, self.progresso = "pausar", None
            self._atualizar_botao()
            self.rotulo_progresso.configure(text=t("progresso.inicio"))
        elif tipo == "progresso":
            self.progresso = dados[0]
            self._mostrar_progresso()
        elif tipo == "arquivo":
            alvo, erro = dados
            curso = alvo.caminho.parts[0]
            alvo_dict = self.falhas_por_curso if erro else self.feitos_por_curso
            alvo_dict[curso] = alvo_dict.get(curso, 0) + 1
            if erro and self.motivo_falha is None:
                from .trabalhador import erro_para_chave
                chave, valores = erro_para_chave(erro)
                self.motivo_falha = t(chave, **valores)
            self.ok_total += 0 if erro else 1
            self._atualizar_estados()
        elif tipo == "pausado":
            self.modo = "continuar"
            self._atualizar_botao()
        elif tipo == "fim":
            falhas, faltando, _avisos = dados
            self.modo = "baixar"
            for linha in self.linhas:  # curso marcado sem falha = pronto (inclui o que já estava baixado)
                if linha.var.get() and not self.falhas_por_curso.get(linha.curso.nome):
                    self.feitos_por_curso.setdefault(linha.curso.nome, 0)
            self._atualizar_estados()
            self._atualizar_botao()
            self._mostrar_progresso()
            motivo, self.motivo_falha = self.motivo_falha, None
            dialogos.resumo(self, self.ok_total, falhas, faltando, self.abrir_pasta, self.acao_principal, motivo=motivo)
        elif tipo == "erro":
            chave, valores = dados
            if self.analise is None:
                self.rotulo_vazio.configure(text=t("lista.vazia"))
            if self.modo == "pausar":
                self.modo = "continuar"
                self._atualizar_botao()
            dialogos.erro(self, t(chave, **valores))
            if chave == "erro.sem_credenciais":
                self.abrir_tutorial(passo=1)
