"""
widgets.py
Componentes visuais personalizados.
"""

from __future__ import annotations

import math
import time
import tkinter as tk

import customtkinter as ctk

from vista import formatar_decimal


class Gauge(ctk.CTkFrame):
    """Anel de progresso com a percentagem ao centro e animação suave."""

    DURACAO = 0.7  # segundos

    def __init__(
        self,
        master,
        *,
        cor_fundo: str,
        cor_pista: str,
        cor_texto: str,
        cor_suave: str,
        tamanho: int = 240,
        espessura: int = 18,
        legenda: str = "SAÚDE",
        fonte: str = "Segoe UI",
    ):
        super().__init__(master, fg_color="transparent")

        # O canvas não é escalado automaticamente pelo customtkinter.
        escala = self._get_widget_scaling()
        self._px = int(round(tamanho * escala))
        self._esp = max(2, int(round(espessura * escala)))
        self._cx = self._cy = self._px / 2
        self._raio = self._px / 2 - (self._esp // 2 + max(2, int(round(3 * escala))))

        self._vazio = "N/D"
        self._atual = 0.0
        self._inicio = 0.0
        self._destino = 0.0
        self._t0 = 0.0
        self._job = None

        self._canvas = tk.Canvas(
            self, width=self._px, height=self._px,
            bg=cor_fundo, highlightthickness=0, bd=0,
        )
        self._canvas.pack()

        c = self._canvas
        caixa = tuple(
            int(round(v)) for v in (
                self._cx - self._raio, self._cy - self._raio,
                self._cx + self._raio, self._cy + self._raio,
            )
        )
        c.create_oval(*caixa, outline=cor_pista, width=self._esp)
        self._arco = c.create_arc(
            *caixa, start=90, extent=0, style="arc",
            outline=cor_texto, width=self._esp, state="hidden",
        )
        self._cap_ini = c.create_oval(0, 0, 0, 0, outline="", state="hidden")
        self._cap_fim = c.create_oval(0, 0, 0, 0, outline="", state="hidden")

        self._texto = c.create_text(
            self._cx, self._cy - int(8 * escala), text="", fill=cor_texto,
            font=(fonte, -int(round(44 * escala)), "bold"),
        )
        self._legenda = c.create_text(
            self._cx, self._cy + int(32 * escala), text=legenda, fill=cor_suave,
            font=(fonte, -int(round(11 * escala)), "bold"),
        )

    # -- API pública -------------------------------------------------------

    def definir(self, valor: float | None, cor: str, vazio: str = "N/D") -> None:
        """Mostra `valor` (0-100) com animação; None mostra o texto `vazio`."""
        self._cancelar()
        self._vazio = vazio
        self._canvas.itemconfigure(self._arco, outline=cor)
        self._canvas.itemconfigure(self._cap_ini, fill=cor)
        self._canvas.itemconfigure(self._cap_fim, fill=cor)

        if valor is None:
            self._atual = 0.0
            self._mostrar(None)
            return

        destino = max(0.0, min(100.0, float(valor)))
        if abs(destino - self._atual) < 0.05:
            self._atual = destino
            self._mostrar(destino)
            return

        self._inicio, self._destino = self._atual, destino
        self._t0 = time.monotonic()
        self._passo()

    def destroy(self) -> None:
        self._cancelar()
        super().destroy()

    # -- Interno -----------------------------------------------------------

    def _cancelar(self) -> None:
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None

    def _passo(self) -> None:
        t = min(1.0, (time.monotonic() - self._t0) / self.DURACAO)
        suave = 1 - (1 - t) ** 3  # ease-out
        self._atual = self._inicio + (self._destino - self._inicio) * suave
        self._mostrar(self._atual)
        self._job = self.after(16, self._passo) if t < 1.0 else None

    def _colocar_cap(self, item, graus: float) -> None:
        rad = math.radians(graus)
        x = self._cx + self._raio * math.cos(rad)
        y = self._cy - self._raio * math.sin(rad)
        k = self._esp / 2
        self._canvas.coords(
            item, int(round(x - k)), int(round(y - k)),
            int(round(x + k)), int(round(y + k)),
        )

    def _mostrar(self, valor: float | None) -> None:
        c = self._canvas
        if valor is None:
            c.itemconfigure(self._arco, state="hidden")
            c.itemconfigure(self._cap_ini, state="hidden")
            c.itemconfigure(self._cap_fim, state="hidden")
            c.itemconfigure(self._texto, text=self._vazio)
            return

        angulo = 360 * valor / 100
        c.itemconfigure(self._texto, text=f"{formatar_decimal(valor)}%")

        if angulo < 1:
            c.itemconfigure(self._arco, state="hidden")
            c.itemconfigure(self._cap_ini, state="hidden")
            c.itemconfigure(self._cap_fim, state="hidden")
            return

        c.itemconfigure(self._arco, state="normal", extent=-min(angulo, 359.9))
        self._colocar_cap(self._cap_ini, 90)
        self._colocar_cap(self._cap_fim, 90 - angulo)
        c.itemconfigure(self._cap_ini, state="normal")
        c.itemconfigure(self._cap_fim, state="normal")
