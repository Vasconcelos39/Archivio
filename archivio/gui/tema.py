"""Cores dos mockups aprovados: cada cor é (tema claro, tema escuro); o CustomTkinter escolhe sozinho."""
import customtkinter as ctk

FUNDO = ("#F4F4F5", "#0E1621")
CARTAO = ("#FFFFFF", "#17212B")
TEXTO = ("#0F0F0F", "#F5F5F5")
SECUNDARIO = ("#707579", "#8B98A5")
BORDA = ("#E4E4E7", "#243140")
CAMPO = ("#F1F1F3", "#0E1621")
BOTAO = ("#1F74CC", "#2B6CB0")
BOTAO_HOVER = ("#1A63AE", "#245C97")
SUAVE = ("#EAF3FD", "#1F3247")
SUAVE_HOVER = ("#D9EAFB", "#27405B")
LINK = ("#1C6FC6", "#6AB3F3")
DESTAQUE = "#3390EC"
OK = ("#2E9E5B", "#5FCB8A")

MODOS = {"sistema": "system", "claro": "light", "escuro": "dark"}


def aplicar(tema: str) -> None:
    ctk.set_appearance_mode(MODOS.get(tema, "system"))


def fonte(tamanho=14, peso="normal"):
    return ctk.CTkFont(size=tamanho, weight=peso)
