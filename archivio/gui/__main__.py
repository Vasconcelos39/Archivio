"""Abre a janela do Archivio: py -m archivio.gui (ou o Archivio.exe da pasta portátil)."""
import sys
from pathlib import Path

from dotenv import load_dotenv

from .. import config


def main():
    if not getattr(sys, "frozen", False):  # rodando pelo código: aceita o .env e o login da versão de terminal
        projeto = Path(__file__).resolve().parent.parent.parent
        load_dotenv(projeto / ".env")
        config.migrar_sessao_antiga(projeto)
    from .app import App
    App().mainloop()


if __name__ == "__main__":
    main()
