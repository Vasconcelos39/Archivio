"""Janelinhas: login, erro, confirmação, resumo final e configurações."""
from tkinter import messagebox

import customtkinter as ctk

from ..i18n import t
from . import tema


def erro(janela, texto: str) -> None:
    messagebox.showerror(t("erro.titulo"), texto, parent=janela)


def confirmar(janela, texto: str) -> bool:
    return messagebox.askyesno("Archivio", texto, parent=janela)


class _Modal(ctk.CTkToplevel):
    def __init__(self, janela, titulo: str, largura=420):
        super().__init__(janela, fg_color=tema.CARTAO)
        self.title(titulo)
        self.resizable(False, False)
        self.transient(janela)
        self.geometry(f"{largura}x10+{janela.winfo_rootx() + 120}+{janela.winfo_rooty() + 120}")
        self.corpo = ctk.CTkFrame(self, fg_color="transparent")
        self.corpo.pack(fill="both", expand=True, padx=24, pady=20)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def mostrar(self):
        self.update_idletasks()
        self.geometry(f"{self.winfo_reqwidth()}x{self.winfo_reqheight()}")
        self.grab_set()
        self.focus_force()
        self.wait_window()


def pedir_login(janela, etapa: str) -> str | None:
    """etapa: telefone | codigo | senha. Devolve o texto digitado ou None se a pessoa cancelar."""
    m = _Modal(janela, t("login.titulo"))
    resultado = {"valor": None}
    ctk.CTkLabel(m.corpo, text=t(f"login.{etapa}"), font=tema.fonte(14), text_color=tema.TEXTO,
                 wraplength=360, justify="left").pack(anchor="w")
    campo = ctk.CTkEntry(m.corpo, width=360, height=44, font=tema.fonte(15), fg_color=tema.CAMPO,
                         border_color=tema.BORDA, text_color=tema.TEXTO, show="•" if etapa == "senha" else "")
    campo.pack(pady=(12, 16))

    def ok(_=None):
        if campo.get().strip():
            resultado["valor"] = campo.get()
            m.destroy()

    botoes = ctk.CTkFrame(m.corpo, fg_color="transparent")
    botoes.pack(fill="x")
    ctk.CTkButton(botoes, text=t("login.continuar"), command=ok, height=42, fg_color=tema.BOTAO,
                  hover_color=tema.BOTAO_HOVER, font=tema.fonte(15, "bold")).pack(side="right")
    ctk.CTkButton(botoes, text=t("login.cancelar"), command=m.destroy, height=42, fg_color="transparent",
                  hover_color=tema.SUAVE, text_color=tema.SECUNDARIO, font=tema.fonte(15)).pack(side="right", padx=8)
    campo.bind("<Return>", ok)
    m.after(50, campo.focus_set)
    m.mostrar()
    return resultado["valor"]


def resumo(janela, ok: int, falhas: int, faltando: list[str], abrir_pasta, tentar_de_novo, motivo=None) -> None:
    m = _Modal(janela, t("fim.titulo"), 460)
    ctk.CTkLabel(m.corpo, text=t("fim.titulo"), font=tema.fonte(20, "bold"), text_color=tema.TEXTO).pack(anchor="w")
    linhas = [t("fim.ok", n=ok)]
    if falhas:
        linhas.append(t("fim.falhas", n=falhas) + (f" {motivo}" if motivo else ""))
    if faltando:
        linhas.append(t("fim.faltando", tags=" ".join("#" + x for x in faltando)))
    ctk.CTkLabel(m.corpo, text="\n".join(linhas), font=tema.fonte(14), text_color=tema.SECUNDARIO,
                 wraplength=400, justify="left").pack(anchor="w", pady=(8, 18))
    botoes = ctk.CTkFrame(m.corpo, fg_color="transparent")
    botoes.pack(fill="x")
    ctk.CTkButton(botoes, text=t("fim.fechar"), command=m.destroy, height=42, fg_color=tema.BOTAO,
                  hover_color=tema.BOTAO_HOVER, font=tema.fonte(15, "bold")).pack(side="right")
    ctk.CTkButton(botoes, text=t("fim.abrir_pasta"), command=abrir_pasta, height=42, fg_color=tema.SUAVE,
                  hover_color=tema.SUAVE_HOVER, text_color=tema.LINK, font=tema.fonte(15)).pack(side="right", padx=8)
    if falhas:
        ctk.CTkButton(botoes, text=t("fim.tentar"), command=lambda: (m.destroy(), tentar_de_novo()), height=42,
                      fg_color=tema.SUAVE, hover_color=tema.SUAVE_HOVER, text_color=tema.LINK,
                      font=tema.fonte(15)).pack(side="right")
    m.mostrar()


def configuracoes(janela, idioma: str, tema_atual: str, aplicar, trocar_chave, sair_da_conta) -> None:
    """aplicar(idioma=..., tema=...) salva e redesenha a janela."""
    m = _Modal(janela, t("config.titulo"), 380)
    idiomas = {"Português": "pt", "English": "en"}
    temas = {t("tema.sistema"): "sistema", t("tema.claro"): "claro", t("tema.escuro"): "escuro"}

    def linha(rotulo, opcoes, atual, ao_mudar):
        f = ctk.CTkFrame(m.corpo, fg_color="transparent")
        f.pack(fill="x", pady=6)
        ctk.CTkLabel(f, text=rotulo, font=tema.fonte(14), text_color=tema.TEXTO).pack(side="left")
        menu = ctk.CTkOptionMenu(f, values=list(opcoes), width=150, fg_color=tema.SUAVE, button_color=tema.SUAVE_HOVER,
                                 button_hover_color=tema.SUAVE_HOVER, text_color=tema.LINK, command=ao_mudar)
        menu.set(next(k for k, v in opcoes.items() if v == atual))
        menu.pack(side="right")

    linha(t("config.idioma"), idiomas, idioma, lambda v: (m.destroy(), aplicar(idioma=idiomas[v], tema=tema_atual)))
    linha(t("config.tema"), temas, tema_atual, lambda v: (m.destroy(), aplicar(idioma=idioma, tema=temas[v])))
    for texto, acao in ((t("config.trocar_chave"), trocar_chave), (t("config.sair"), sair_da_conta)):
        ctk.CTkButton(m.corpo, text=texto, command=lambda a=acao: (m.destroy(), a()), height=40, anchor="w",
                      fg_color="transparent", hover_color=tema.SUAVE, text_color=tema.LINK,
                      font=tema.fonte(14)).pack(fill="x", pady=(8, 0))
    m.mostrar()
