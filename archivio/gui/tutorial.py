"""Tutorial de 3 passos com as animações desenhadas (mockups Tutorial1-3, renderizadas em assets/tutorial)."""
import os
import re
import time
import tkinter as tk
import webbrowser
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageTk

from .. import atualizacao
from .. import config as cfg
from ..i18n import idioma_do_sistema, t
from . import tema

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SITE_CHAVE = "https://my.telegram.org"


def chave_valida(api_id: str, api_hash: str) -> bool:
    return bool(re.fullmatch(r"\d+", api_id.strip()) and re.fullmatch(r"[0-9a-fA-F]{32}", api_hash.strip()))


def arquivo_animacao(cena, idioma: str, aparencia: str) -> Path:
    """cena: 1-3 (tutorial) ou "a1"-"a3" (guia de atualização); aparencia: ctk.get_appearance_mode()."""
    return ASSETS / "tutorial" / f"{cena}-{idioma}-{'escuro' if aparencia == 'Dark' else 'claro'}.webp"


class _Animacao(tk.Label):
    """Toca um WebP animado seguindo o relógio: cada quadro aparece no seu instante e quadro atrasado é pulado.

    Decodifica um quadro por vez (não guarda centenas de quadros na memória) e reaproveita a mesma imagem do Tk.
    """

    def __init__(self, pai, arquivo: Path, fundo: str, escala: float, relogio=time.perf_counter):
        super().__init__(pai, bd=0, highlightthickness=0, bg=fundo)
        self._img = Image.open(arquivo)
        self._relogio = relogio
        # os quadros são renderizados em 2x; aqui viram o tamanho do mockup na escala (DPI) da janela
        self._tamanho = (round(self._img.width * escala / 2), round(self._img.height * escala / 2))
        self._foto = ImageTk.PhotoImage("RGB", self._tamanho)
        self.configure(image=self._foto)
        self._inicio = relogio()
        self.quadro = self._mostrado = -1
        self.instante_ms = self.duracao_ms = 0
        self._tocar()

    def _carregar(self, i: int) -> None:
        self._img.seek(i)
        self._img.load()  # a duração e o instante do quadro só aparecem em info depois do load
        self.quadro, self.instante_ms = i, self._img.info.get("timestamp", 0)
        self.duracao_ms = self._img.info.get("duration") or 20

    def _tocar(self):
        if not self.winfo_exists():
            return
        decorrido = (self._relogio() - self._inicio) * 1000
        if self.quadro < 0:
            self._carregar(0)
        while self.instante_ms + self.duracao_ms <= decorrido:  # atrasou: pula até o quadro da vez
            if self.quadro + 1 >= self._img.n_frames:  # acabou: recomeça do zero
                self._inicio = self._relogio()
                decorrido = 0
                self._carregar(0)
                break
            self._carregar(self.quadro + 1)
        if self.quadro != self._mostrado:  # o timer às vezes acorda antes da hora: não redesenha o mesmo quadro
            self._mostrado = self.quadro
            # resize bicúbico deixa o texto do desenho nítido
            self._foto.paste(self._img.convert("RGB").resize(self._tamanho, Image.BICUBIC, reducing_gap=2.0))
        espera = self.instante_ms + self.duracao_ms - (self._relogio() - self._inicio) * 1000
        self._proximo = self.after(max(1, round(espera)), self._tocar)

    def destroy(self):
        if hasattr(self, "_proximo"):
            self.after_cancel(self._proximo)
        self._img.close()
        super().destroy()


class Tutorial(ctk.CTkToplevel):
    CENA, TEXTOS = "", "tutorial"  # prefixo das animações e das chaves de texto
    BOTAO_SAIR, BOTAO_FIM = "tutorial.pular", "tutorial.comecar"

    def __init__(self, janela, config: cfg.Config, passo: int = 1, ao_definir_link=None, modal: bool = True):
        super().__init__(janela, fg_color=tema.CARTAO)
        self.janela, self.config_app = janela, config
        self.ao_definir_link = ao_definir_link or getattr(janela, "_link_do_tutorial", None)
        self.idioma = config.idioma or idioma_do_sistema()
        self.title("Archivio")
        self.resizable(False, False)
        self.transient(janela)
        self.geometry(f"640x560+{janela.winfo_rootx() + 160}+{janela.winfo_rooty() + 30}")  # fixo: não pula entre passos
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.corpo = ctk.CTkFrame(self, fg_color="transparent")
        self.corpo.pack(fill="both", expand=True, padx=28, pady=24)
        self.mostrar(passo)
        if modal:
            self.grab_set()
            self.focus_force()

    def mostrar(self, passo: int):
        self.passo = passo
        for filho in self.corpo.winfo_children():
            filho.destroy()
        c = self.corpo
        fundo = tema.CARTAO[1] if ctk.get_appearance_mode() == "Dark" else tema.CARTAO[0]
        _Animacao(c, arquivo_animacao(f"{self.CENA}{passo}", self.idioma, ctk.get_appearance_mode()), fundo,
                  ctk.ScalingTracker.get_widget_scaling(self)).pack()
        ctk.CTkLabel(c, text=t(f"{self.TEXTOS}.{passo}.titulo", **self._valores()), font=tema.fonte(20, "bold"),
                     text_color=tema.TEXTO, anchor="w").pack(fill="x", pady=(18, 6))
        self._conteudo(c, passo)
        self._rodape(c, passo)

    def _valores(self) -> dict:
        return {}

    def _paragrafo(self, c, texto: str):
        ctk.CTkLabel(c, text=texto, font=tema.fonte(14), text_color=tema.SECUNDARIO,
                     wraplength=580, justify="left", anchor="w").pack(fill="x")

    def _conteudo(self, c, passo: int):
        if passo == 1:
            self._texto_com_link(c, t("tutorial.1.texto"), SITE_CHAVE.removeprefix("https://"))
        else:
            self._paragrafo(c, t(f"tutorial.{passo}.texto"))

        if passo == 1:
            linha = ctk.CTkFrame(c, fg_color="transparent")
            linha.pack(fill="x", pady=(14, 0))
            linha.grid_columnconfigure(1, weight=1)
            self.campo_id = self._campo(linha, 0, "api_id", "1234567", str(self.config_app.api_id or ""), 140)
            self.campo_hash = self._campo(linha, 1, "api_hash", t("tutorial.1.hash_dica"), self.config_app.api_hash or "")
            self.rotulo_erro = ctk.CTkLabel(c, text="", font=tema.fonte(13), text_color="#E5484D", anchor="w")
            self.rotulo_erro.pack(fill="x")
        elif passo == 2:
            ctk.CTkLabel(c, text=t("campo.link"), font=tema.fonte(13), text_color=tema.SECUNDARIO,
                         anchor="w").pack(fill="x", pady=(14, 4))
            self.campo_link = self._entrada(c, "https://t.me/c/…")
            if self.config_app.ultimo_link:  # inserir "" apagaria a dica do campo
                self.campo_link.insert(0, self.config_app.ultimo_link)
            self.campo_link.pack(fill="x")
        else:
            ctk.CTkLabel(c, text=t("tutorial.3.dica"), font=tema.fonte(13), text_color=tema.LINK,
                         anchor="w").pack(fill="x", pady=(12, 0))

    def _rodape(self, c, passo: int):
        rodape = ctk.CTkFrame(c, fg_color="transparent")
        rodape.pack(fill="x", side="bottom")
        ctk.CTkButton(rodape, text=t(self.BOTAO_SAIR) if passo == 1 else t("tutorial.voltar"), height=42,
                      fg_color="transparent", hover_color=tema.SUAVE, text_color=tema.SECUNDARIO, font=tema.fonte(15),
                      command=self.destroy if passo == 1 else lambda: self.mostrar(passo - 1)).pack(side="left")
        ctk.CTkButton(rodape, text=t(self.BOTAO_FIM) if passo == 3 else t("tutorial.proximo"), width=130,
                      height=42, corner_radius=10, fg_color=tema.BOTAO, hover_color=tema.BOTAO_HOVER,
                      text_color="#FFFFFF", font=tema.fonte(15, "bold"), command=self.proximo).pack(side="right")
        pontos = ctk.CTkFrame(rodape, fg_color="transparent")
        pontos.place(relx=0.5, rely=0.5, anchor="center")
        for i in (1, 2, 3):
            ctk.CTkFrame(pontos, width=20 if i == passo else 8, height=8, corner_radius=4,
                         fg_color=tema.DESTAQUE if i == passo else tema.BORDA).pack(side="left", padx=3)

    def _texto_com_link(self, pai, texto: str, trecho: str):
        """Parágrafo em que `trecho` é um link de verdade (azul, sublinhado, mãozinha, abre o navegador)."""
        fonte = tema.fonte(14)
        self.texto = ctk.CTkTextbox(pai, font=fonte, text_color=tema.SECUNDARIO, fg_color="transparent", wrap="word",
                                    activate_scrollbars=False, border_width=0, border_spacing=0, corner_radius=0,
                                    height=fonte.metrics("linespace") * 3)
        self.texto.insert("1.0", texto)
        inicio = texto.find(trecho)
        if inicio >= 0:
            self.texto.tag_add("link", f"1.0+{inicio}c", f"1.0+{inicio + len(trecho)}c")
            escuro = ctk.get_appearance_mode() == "Dark"
            self.texto.tag_config("link", foreground=tema.LINK[1 if escuro else 0], underline=True)
            self.texto.tag_bind("link", "<Button-1>", lambda _: self.abrir_site())
            self.texto.tag_bind("link", "<Enter>", lambda _: self.texto.configure(cursor="hand2"))
            self.texto.tag_bind("link", "<Leave>", lambda _: self.texto.configure(cursor=""))
        self.texto.configure(state="disabled")
        self.texto.pack(fill="x")

        def ajustar_altura(_=None):  # a caixa de texto não cresce sozinha como um rótulo; recalcula com a largura real
            if self.texto.winfo_exists() and self.texto.winfo_width() > 50:
                linhas = self.texto._textbox.count("1.0", "end", "displaylines")
                if linhas and self.texto.cget("height") != fonte.metrics("linespace") * linhas[0] + 4:
                    self.texto.configure(height=fonte.metrics("linespace") * linhas[0] + 4)
        self.texto._textbox.bind("<Configure>", ajustar_altura, add="+")

    def abrir_site(self):
        webbrowser.open(SITE_CHAVE)

    def _entrada(self, pai, dica):
        return ctk.CTkEntry(pai, height=44, corner_radius=10, font=tema.fonte(15), fg_color=tema.CAMPO,
                            border_color=tema.BORDA, text_color=tema.TEXTO, placeholder_text=dica)

    def _campo(self, pai, coluna, rotulo, dica, valor, largura=None):
        ctk.CTkLabel(pai, text=rotulo, font=tema.fonte(13, "bold"), text_color=tema.SECUNDARIO,
                     anchor="w").grid(row=0, column=coluna, sticky="w", padx=(0 if coluna == 0 else 12, 0))
        campo = self._entrada(pai, dica)
        if largura:
            campo.configure(width=largura)
        if valor:
            campo.insert(0, valor)
        campo.grid(row=1, column=coluna, sticky="ew", padx=(0 if coluna == 0 else 12, 0), pady=(4, 6))
        return campo

    def proximo(self):
        if self.passo == 1:
            api_id, api_hash = self.campo_id.get().strip(), self.campo_hash.get().strip()
            if not chave_valida(api_id, api_hash):
                self.rotulo_erro.configure(text=t("tutorial.1.erro"))
                return
            if (int(api_id), api_hash) != (self.config_app.api_id, self.config_app.api_hash):
                self.config_app.api_id, self.config_app.api_hash = int(api_id), api_hash
                cfg.salvar(self.config_app)
                self.janela.trabalhador.pedir(("reconectar",))  # a chave nova vale sem reabrir o app
            self.mostrar(2)
        elif self.passo == 2:
            link = self.campo_link.get().strip()
            if link:
                self.config_app.ultimo_link = link
                cfg.salvar(self.config_app)
                if self.ao_definir_link:
                    self.ao_definir_link(link)
            self.mostrar(3)
        else:
            self.destroy()


class GuiaAtualizacao(Tutorial):
    """Como instalar a versão nova: mesma janela e mesmo estilo do tutorial, com as cenas a1-a3."""
    CENA, TEXTOS = "a", "atualizar"
    BOTAO_SAIR, BOTAO_FIM = "fim.fechar", "atualizar.entendi"

    def __init__(self, janela, config: cfg.Config, versao: str, modal: bool = True):
        self.versao = versao
        self.sistema = "windows" if os.name == "nt" else "linux"
        super().__init__(janela, config, passo=1, modal=modal)

    def _valores(self) -> dict:
        extensao = "zip" if self.sistema == "windows" else "tar.gz"
        return {"versao": self.versao, "arquivo": f"Archivio-v{self.versao}-{self.sistema}.{extensao}"}

    def _conteudo(self, c, passo: int):
        if passo == 1:
            self._paragrafo(c, t("atualizar.1.texto", **self._valores()))
            ctk.CTkButton(c, text=t("atualizar.1.botao") + "  ↗", height=42, corner_radius=10, fg_color=tema.SUAVE,
                          hover_color=tema.SUAVE_HOVER, text_color=tema.LINK, font=tema.fonte(15, "bold"),
                          command=self.abrir_pagina).pack(anchor="w", pady=(16, 0))
        else:
            self._paragrafo(c, t(f"atualizar.{passo}.texto.{self.sistema}"))

    def abrir_pagina(self):
        webbrowser.open(atualizacao.PAGINA)

    def proximo(self):
        if self.passo < 3:
            self.mostrar(self.passo + 1)
        else:
            self.destroy()
