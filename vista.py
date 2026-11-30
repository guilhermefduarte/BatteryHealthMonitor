"""
vista.py
Transforma os dados da bateria no que o ecrã mostra (textos, cores, valores).
Não depende de tkinter, por isso é fácil de testar.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from battery import E_WINDOWS, DadosBateria

# Paleta alinhada com o logótipo (grafite + verde).
CORES = {
    "fundo": "#16181d",
    "cartao": "#1f2229",
    "borda": "#2c3039",
    "pista": "#2c3039",
    "texto": "#eef1f4",
    "texto_suave": "#9aa1ad",
    "acento": "#3ccf5c",        # verde do logótipo (texto e barras)
    "botao": "#18803a",         # verde mais escuro: texto branco legível
    "botao_hover": "#146c31",
    "bom": "#4ade80",
    "aviso": "#fbbf24",
    "mau": "#f87171",
    "neutro": "#9aa1ad",
}

TRACO = "—"

_FONTES = {
    "powercfg": "relatório de bateria do Windows",
    "wmi": "WMI do Windows",
    "psutil": "sensor de bateria (sem dados de capacidade)",
    "demo": "dados de demonstração",
}


@dataclass(frozen=True)
class Cartao:
    titulo: str
    valor: str
    detalhe: str = ""
    cor: str = "texto"                # chave de CORES para o valor
    progresso: float | None = None    # 0..1, só para o cartão da carga


@dataclass(frozen=True)
class Vista:
    etiqueta_modo: str
    cor_modo: str
    gauge_valor: float | None
    gauge_cor: str
    gauge_vazio: str
    titulo: str
    cor_titulo: str
    descricao: str
    detalhes: str
    cartoes: tuple[Cartao, ...]
    pode_ver_demo: bool = False


# --------------------------------------------------------------------------
# Formatação (pt-PT)
# --------------------------------------------------------------------------

def formatar_decimal(valor: float, casas: int = 1) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def formatar_inteiro(n: int) -> str:
    return f"{n:,}".replace(",", "\u00a0")  # 43 500


def formatar_wh(mwh: int) -> str:
    return f"{formatar_decimal(mwh / 1000)} Wh"


def formatar_duracao(segundos: int) -> str:
    minutos = int(segundos // 60)
    horas, resto = divmod(minutos, 60)
    if horas and resto:
        return f"{horas} h {resto} min"
    if horas:
        return f"{horas} h"
    if minutos:
        return f"{minutos} min"
    return "menos de 1 min"


# --------------------------------------------------------------------------
# Classificação
# --------------------------------------------------------------------------

def classificar_saude(saude: float) -> tuple[str, str, str]:
    """(título, frase, chave de cor)."""
    if saude >= 90:
        return "Excelente", "A bateria está praticamente como nova.", "bom"
    if saude >= 80:
        return (
            "Boa condição",
            "Perdeu pouca capacidade e não precisa de atenção especial.",
            "bom",
        )
    if saude >= 60:
        return (
            "Desgaste moderado",
            "A autonomia já é visivelmente menor. Vale a pena acompanhar a evolução.",
            "aviso",
        )
    return (
        "Desgaste elevado",
        "A autonomia está muito reduzida. Convém pensar em substituir a bateria.",
        "mau",
    )


# --------------------------------------------------------------------------
# Construção das vistas
# --------------------------------------------------------------------------

def _cartao_capacidade(titulo: str, mwh: int | None) -> Cartao:
    if mwh is None:
        return Cartao(titulo, "N/D", "Não disponível")
    return Cartao(titulo, formatar_wh(mwh), f"{formatar_inteiro(mwh)} mWh")


def _cartao_ciclos(ciclos: int | None) -> Cartao:
    if ciclos is None:
        return Cartao("Ciclos de carga", "N/D", "Não reportado pela bateria")
    return Cartao("Ciclos de carga", formatar_inteiro(ciclos), "ciclos completos")


def _cartao_carga(carga: int | None, ligada: bool | None) -> Cartao:
    if carga is None:
        return Cartao("Carga atual", TRACO)
    cor = "texto"
    if not ligada and carga <= 15:
        cor = "mau"
    elif not ligada and carga <= 30:
        cor = "aviso"
    return Cartao("Carga atual", f"{carga}%", "", cor, carga / 100)


def _cartao_alimentacao(dados: DadosBateria) -> Cartao:
    titulo = "Alimentação"
    if dados.ligada is None:
        return Cartao(titulo, TRACO)
    if dados.ligada:
        if dados.carga is not None and dados.carga >= 100:
            return Cartao(titulo, "Carga completa", "Ligado à corrente", "bom")
        return Cartao(titulo, "A carregar", "Ligado à corrente", "acento")
    if dados.segundos_restantes:
        detalhe = f"{formatar_duracao(dados.segundos_restantes)} restantes"
    else:
        detalhe = "Autonomia a calcular…"
    return Cartao(titulo, "A descarregar", detalhe)


def _cartoes_vazios(texto: str = TRACO) -> tuple[Cartao, ...]:
    titulos = (
        "Capacidade de projeto",
        "Capacidade atual",
        "Desgaste",
        "Ciclos de carga",
        "Carga atual",
        "Alimentação",
    )
    return tuple(Cartao(t, texto) for t in titulos)


def construir_vista(dados: DadosBateria | None) -> Vista:
    if dados is None:
        return Vista(
            etiqueta_modo="SEM BATERIA",
            cor_modo="neutro",
            gauge_valor=None,
            gauge_cor="neutro",
            gauge_vazio=TRACO,
            titulo="Nenhuma bateria detetada",
            cor_titulo="texto",
            descricao=(
                "Este computador não tem uma bateria que o Windows consiga ler "
                "(um PC de secretária, por exemplo). Podes explorar a aplicação "
                "com dados de demonstração."
            ),
            detalhes="",
            cartoes=_cartoes_vazios(),
            pode_ver_demo=True,
        )

    saude = dados.saude
    if saude is None:
        titulo, cor = "Capacidade indisponível", "neutro"
        if E_WINDOWS:
            descricao = (
                "A bateria foi detetada, mas o Windows não devolveu os valores de "
                "capacidade (acontece em máquinas virtuais ou com alguns "
                "controladores genéricos). A carga atual continua disponível."
            )
        else:
            descricao = (
                "A leitura da saúde da bateria só está disponível no Windows. "
                "A carga atual continua disponível."
            )
        cor_titulo = "texto"
    else:
        titulo, frase, cor = classificar_saude(saude)
        cor_titulo = cor
        descricao = (
            f"{frase} Com a carga completa guarda "
            f"{formatar_wh(dados.capacidade_atual)} dos "
            f"{formatar_wh(dados.capacidade_projetada)} de origem."
        )

    if dados.desgaste is None:
        cartao_desgaste = Cartao("Desgaste", "N/D", "Não disponível")
    else:
        cartao_desgaste = Cartao(
            "Desgaste",
            f"{formatar_decimal(dados.desgaste)}%",
            f"{formatar_wh(dados.capacidade_perdida)} perdidos",
            cor,
        )

    return Vista(
        etiqueta_modo=dados.modo,
        cor_modo="bom" if dados.modo == "REAL" else "aviso",
        gauge_valor=saude,
        gauge_cor=cor,
        gauge_vazio="N/D",
        titulo=titulo,
        cor_titulo=cor_titulo,
        descricao=descricao,
        detalhes="  ·  ".join(
            p for p in (dados.nome, dados.fabricante, dados.quimica) if p
        ),
        cartoes=(
            _cartao_capacidade("Capacidade de projeto", dados.capacidade_projetada),
            _cartao_capacidade("Capacidade atual", dados.capacidade_atual),
            cartao_desgaste,
            _cartao_ciclos(dados.ciclos),
            _cartao_carga(dados.carga, dados.ligada),
            _cartao_alimentacao(dados),
        ),
    )


def vista_a_analisar(modo: str) -> Vista:
    return Vista(
        etiqueta_modo=modo,
        cor_modo="bom" if modo == "REAL" else "aviso",
        gauge_valor=None,
        gauge_cor="neutro",
        gauge_vazio="…",
        titulo="A analisar…",
        cor_titulo="texto",
        descricao="A pedir os dados da bateria ao Windows. Pode demorar alguns segundos.",
        detalhes="",
        cartoes=_cartoes_vazios(),
    )


def vista_erro(mensagem: str) -> Vista:
    return Vista(
        etiqueta_modo="ERRO",
        cor_modo="mau",
        gauge_valor=None,
        gauge_cor="neutro",
        gauge_vazio="!",
        titulo="Não foi possível ler a bateria",
        cor_titulo="mau",
        descricao=f"Ocorreu um erro inesperado: {mensagem}"[:260],
        detalhes="",
        cartoes=_cartoes_vazios(),
    )


def texto_rodape(dados: DadosBateria | None, hora: datetime) -> str:
    h = hora.strftime("%H:%M:%S")
    if dados is None:
        return f"Última verificação às {h}"
    fonte = _FONTES.get(dados.fonte, dados.fonte or "desconhecida")
    return f"Última análise às {h}   ·   Fonte: {fonte}"
