"""
Battery Health Monitor
Aplicação para ver a saúde da bateria do portátil.
"""
from __future__ import annotations

import queue
import sys
import threading
from datetime import datetime
from pathlib import Path

import customtkinter as ctk

try:  # o Pillow só é preciso para o logótipo no cabeçalho
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

import app_info
import battery
from vista import (
    CORES,
    Cartao,
    Vista,
    construir_vista,
    texto_rodape,
    vista_a_analisar,
    vista_erro,
)
from widgets import Gauge

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

FAMILIA_FONTE = "Segoe UI"
INTERVALO_ESTADO_MS = 15_000   # atualiza a carga atual (leve) a cada 15 s
INTERVALO_FILA_MS = 100        # verifica resultados das leituras em segundo plano


def caminho_recurso(relativo: str) -> Path:
    """
    Caminho para um ficheiro em `assets/`, quer a app corra a partir do código
    (`python main.py`) quer do .exe gerado pelo PyInstaller (pasta _MEIPASS).
    """
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relativo


ICONE = caminho_recurso("assets/icon.ico")
LOGOTIPO = caminho_recurso("assets/logo.png")


def preparar_windows() -> None:
    """Faz a barra de tarefas mostrar o ícone da app (e não o do Python)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_info.ID_WINDOWS)
    except Exception:
        pass


def fonte(tamanho: int, peso: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=FAMILIA_FONTE, size=tamanho, weight=peso)


class CartaoMetrica(ctk.CTkFrame):
    """Cartão com título, valor grande e uma linha de detalhe."""

    def __init__(self, master, com_barra: bool = False):
        super().__init__(
            master,
            fg_color=CORES["cartao"],
            corner_radius=16,
            border_width=1,
            border_color=CORES["borda"],
        )

        self._titulo = ctk.CTkLabel(
            self, text="", anchor="w",
            font=fonte(11, "bold"), text_color=CORES["texto_suave"],
        )
        self._titulo.pack(fill="x", padx=18, pady=(16, 2))

        self._valor = ctk.CTkLabel(
            self, text=" ", anchor="w",
            font=fonte(26, "bold"), text_color=CORES["texto"],
        )
        self._valor.pack(fill="x", padx=18)

        self._detalhe = ctk.CTkLabel(
            self, text=" ", anchor="w",
            font=fonte(12), text_color=CORES["texto_suave"],
        )
        self._detalhe.pack(fill="x", padx=18, pady=(0, 0 if com_barra else 16))

        self._barra = None
        if com_barra:
            self._barra = ctk.CTkProgressBar(
                self, height=6, corner_radius=3,
                fg_color=CORES["borda"], progress_color=CORES["acento"],
            )
            self._barra.set(0)
            self._barra.pack(fill="x", padx=18, pady=(8, 18))

    def atualizar(self, cartao: Cartao) -> None:
        self._titulo.configure(text=cartao.titulo.upper())
        self._valor.configure(text=cartao.valor, text_color=CORES[cartao.cor])
        self._detalhe.configure(text=cartao.detalhe or " ")

        if self._barra is not None:
            self._barra.set(cartao.progresso or 0)
            cor_barra = cartao.cor if cartao.cor in ("aviso", "mau") else "acento"
            self._barra.configure(progress_color=CORES[cor_barra])


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(app_info.NOME)
        self.geometry("940x720")
        self.minsize(860, 680)
        self.configure(fg_color=CORES["fundo"])
        self._definir_icone()

        self.modo = "REAL"
        self.dados: battery.DadosBateria | None = None
        self._a_ler = False
        self._geracao = 0                 # para ignorar leituras que já ficaram antigas
        self._fila: queue.Queue = queue.Queue()

        self._construir()

        self.after(INTERVALO_FILA_MS, self._verificar_fila)
        self.after(INTERVALO_ESTADO_MS, self._atualizar_estado)
        self._diagnosticar()

    # ------------------------------------------------------------------
    # Interface
    # ------------------------------------------------------------------

    def _definir_icone(self) -> None:
        """Ícone da barra de título e da barra de tarefas."""
        if not ICONE.exists():
            return
        try:
            if sys.platform == "win32":
                self.iconbitmap(default=str(ICONE))  # também para janelas filhas
                self.iconbitmap(str(ICONE))
        except Exception:
            pass  # sem ícone não é motivo para a app não abrir

    def _imagem_logotipo(self, tamanho: int) -> ctk.CTkImage | None:
        if Image is None or not LOGOTIPO.exists():
            return None
        try:
            imagem = Image.open(LOGOTIPO)
            return ctk.CTkImage(light_image=imagem, dark_image=imagem, size=(tamanho, tamanho))
        except Exception:
            return None

    def _construir(self) -> None:
        raiz = ctk.CTkFrame(self, fg_color="transparent")
        raiz.pack(fill="both", expand=True, padx=30, pady=26)

        # Cabeçalho
        cabecalho = ctk.CTkFrame(raiz, fg_color="transparent")
        cabecalho.pack(fill="x")

        self._logo = self._imagem_logotipo(56)
        if self._logo is not None:
            ctk.CTkLabel(cabecalho, text="", image=self._logo).pack(
                side="left", padx=(0, 14),
            )

        titulos = ctk.CTkFrame(cabecalho, fg_color="transparent")
        titulos.pack(side="left")
        ctk.CTkLabel(
            titulos, text=app_info.NOME,
            font=fonte(26, "bold"), text_color=CORES["texto"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            titulos, text=f"{app_info.DESCRICAO}   ·   v{app_info.VERSAO}",
            font=fonte(13), text_color=CORES["texto_suave"],
        ).pack(anchor="w")

        self._pilula = ctk.CTkFrame(
            cabecalho, corner_radius=16, fg_color=CORES["cartao"],
            border_width=1, border_color=CORES["borda"],
        )
        self._pilula.pack(side="right", anchor="n")
        self._pilula_texto = ctk.CTkLabel(
            self._pilula, text="", font=fonte(12, "bold"),
        )
        self._pilula_texto.pack(padx=16, pady=6)

        # Cartão principal
        principal = ctk.CTkFrame(
            raiz, corner_radius=22, fg_color=CORES["cartao"],
            border_width=1, border_color=CORES["borda"],
        )
        principal.pack(fill="x", pady=(22, 0))
        principal.grid_columnconfigure(1, weight=1)

        self._gauge = Gauge(
            principal,
            cor_fundo=CORES["cartao"],
            cor_pista=CORES["pista"],
            cor_texto=CORES["texto"],
            cor_suave=CORES["texto_suave"],
            fonte=FAMILIA_FONTE,
        )
        self._gauge.grid(row=0, column=0, padx=(34, 20), pady=28)

        texto = ctk.CTkFrame(principal, fg_color="transparent")
        texto.grid(row=0, column=1, sticky="w", padx=(10, 34), pady=28)

        ctk.CTkLabel(
            texto, text="ESTADO DA BATERIA", anchor="w",
            font=fonte(11, "bold"), text_color=CORES["texto_suave"],
        ).pack(anchor="w")
        self._titulo_estado = ctk.CTkLabel(
            texto, text="", anchor="w",
            font=fonte(32, "bold"), text_color=CORES["texto"],
        )
        self._titulo_estado.pack(anchor="w", pady=(2, 8))
        self._descricao = ctk.CTkLabel(
            texto, text="", anchor="w", justify="left", wraplength=430,
            font=fonte(14), text_color=CORES["texto_suave"],
        )
        self._descricao.pack(anchor="w")
        self._detalhes = ctk.CTkLabel(
            texto, text="", anchor="w",
            font=fonte(12), text_color=CORES["texto_suave"],
        )
        self._detalhes.pack(anchor="w", pady=(12, 0))

        self._botao_demo = ctk.CTkButton(
            texto, text="Ver modo Demo", height=38, width=160, corner_radius=12,
            fg_color=CORES["botao"], hover_color=CORES["botao_hover"], text_color="#ffffff",
            font=fonte(13, "bold"), command=self._ir_para_demo,
        )
        self._botao_demo.pack(anchor="w", pady=(16, 0))
        self._botao_demo.pack_forget()

        # Indicadores
        grelha = ctk.CTkFrame(raiz, fg_color="transparent")
        grelha.pack(fill="both", expand=True, pady=(18, 0))
        for coluna in range(3):
            grelha.grid_columnconfigure(coluna, weight=1, uniform="metricas")
        for linha in range(2):
            grelha.grid_rowconfigure(linha, weight=1, uniform="linhas")

        self._cartoes: list[CartaoMetrica] = []
        for i in range(6):
            linha, coluna = divmod(i, 3)
            cartao = CartaoMetrica(grelha, com_barra=(i == 4))
            cartao.grid(
                row=linha, column=coluna, sticky="nsew",
                padx=(0 if coluna == 0 else 7, 0 if coluna == 2 else 7),
                pady=(0 if linha == 0 else 7, 0 if linha == 1 else 7),
            )
            self._cartoes.append(cartao)

        # Rodapé
        rodape = ctk.CTkFrame(raiz, fg_color="transparent")
        rodape.pack(fill="x", pady=(18, 0))

        self._rodape = ctk.CTkLabel(
            rodape, text="", font=fonte(12), text_color=CORES["texto_suave"],
        )
        self._rodape.pack(side="left")

        self._botao_atualizar = ctk.CTkButton(
            rodape, text="Atualizar diagnóstico", width=190, height=40,
            corner_radius=12, fg_color=CORES["botao"],
            hover_color=CORES["botao_hover"], font=fonte(13, "bold"),
            text_color="#ffffff", text_color_disabled="#cfe9d6",
            command=self._diagnosticar,
        )
        self._botao_atualizar.pack(side="right")

        self._seletor = ctk.CTkSegmentedButton(
            rodape, values=["Real", "Demo"], height=40, corner_radius=12,
            fg_color=CORES["cartao"], selected_color=CORES["botao"],
            selected_hover_color=CORES["botao_hover"],
            unselected_color=CORES["cartao"], unselected_hover_color=CORES["borda"],
            text_color=CORES["texto"], font=fonte(13, "bold"),
            command=self._mudar_modo,
        )
        self._seletor.set("Real")
        self._seletor.pack(side="right", padx=(0, 12))

        self._aplicar(vista_a_analisar(self.modo))

    def _aplicar(self, vista: Vista) -> None:
        self._pilula_texto.configure(
            text=f"●  {vista.etiqueta_modo}", text_color=CORES[vista.cor_modo],
        )
        self._gauge.definir(vista.gauge_valor, CORES[vista.gauge_cor], vista.gauge_vazio)
        self._titulo_estado.configure(text=vista.titulo, text_color=CORES[vista.cor_titulo])
        self._descricao.configure(text=vista.descricao)
        self._detalhes.configure(text=vista.detalhes)

        if vista.pode_ver_demo:
            self._botao_demo.pack(anchor="w", pady=(16, 0))
        else:
            self._botao_demo.pack_forget()

        for cartao_ui, cartao in zip(self._cartoes, vista.cartoes):
            cartao_ui.atualizar(cartao)

    # ------------------------------------------------------------------
    # Ações
    # ------------------------------------------------------------------

    def _mudar_modo(self, valor: str) -> None:
        novo = valor.upper()
        if novo == self.modo:
            return
        self.modo = novo
        self._diagnosticar()

    def _ir_para_demo(self) -> None:
        self._seletor.set("Demo")
        self._mudar_modo("Demo")

    def _diagnosticar(self) -> None:
        """Lê a bateria. No modo real corre numa thread para não bloquear a janela."""
        self._geracao += 1

        if self.modo == "DEMO":
            self._concluir(battery.obter_dados_demo(), None)
            return

        self._a_ler = True
        self._botao_atualizar.configure(state="disabled", text="A analisar…")
        self._aplicar(vista_a_analisar(self.modo))
        threading.Thread(
            target=self._ler_em_segundo_plano, args=(self._geracao,), daemon=True,
        ).start()

    def _ler_em_segundo_plano(self, geracao: int) -> None:
        try:
            self._fila.put((geracao, battery.obter_dados_reais(), None))
        except Exception as erro:  # nunca deixar a thread morrer em silêncio
            self._fila.put((geracao, None, erro))

    def _verificar_fila(self) -> None:
        try:
            while True:
                geracao, dados, erro = self._fila.get_nowait()
                if geracao == self._geracao:  # ignora resultados de leituras antigas
                    self._concluir(dados, erro)
        except queue.Empty:
            pass
        self.after(INTERVALO_FILA_MS, self._verificar_fila)

    def _concluir(self, dados: battery.DadosBateria | None, erro: Exception | None) -> None:
        self._a_ler = False
        self._botao_atualizar.configure(state="normal", text="Atualizar diagnóstico")
        self.dados = dados

        if erro is not None:
            self._aplicar(vista_erro(str(erro)))
            self._rodape.configure(text="Falha na leitura da bateria")
            return

        self._aplicar(construir_vista(dados))
        self._rodape.configure(text=texto_rodape(dados, datetime.now()))

    def _atualizar_estado(self) -> None:
        """Mantém a carga atual em dia sem repetir o diagnóstico completo."""
        if self.modo == "REAL" and self.dados is not None and not self._a_ler:
            self.dados = battery.atualizar_estado(self.dados)
            self._aplicar(construir_vista(self.dados))
        self.after(INTERVALO_ESTADO_MS, self._atualizar_estado)


def main() -> None:
    preparar_windows()
    App().mainloop()


if __name__ == "__main__":
    main()
