"""
battery.py
Camada de dados: lê a bateria do computador.

- Estado atual (carga, ligada à corrente, autonomia): psutil. É instantâneo.
- Saúde (capacidade de projeto vs. capacidade atual, ciclos): só no Windows.
  Usa o relatório de bateria do powercfg em XML (independente do idioma do
  Windows) e, se falhar, consulta o WMI através do PowerShell.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace

import psutil

E_WINDOWS = sys.platform == "win32"

# Evita que apareça uma janela de consola a piscar quando a app está empacotada.
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_TIMEOUT = 45  # segundos

_QUIMICAS = {
    "LION": "Li-ion",
    "LIP": "Li-polímero",
    "LIPO": "Li-polímero",
    "NIMH": "NiMH",
    "NICD": "NiCd",
    "PBAC": "Chumbo-ácido",
}


@dataclass(frozen=True)
class DadosBateria:
    modo: str                                # "REAL" ou "DEMO"
    carga: int | None = None                 # % atual
    ligada: bool | None = None               # ligada à corrente?
    segundos_restantes: int | None = None    # autonomia estimada
    capacidade_projetada: int | None = None  # mWh de fábrica
    capacidade_atual: int | None = None      # mWh com carga completa, hoje
    ciclos: int | None = None
    nome: str | None = None
    fabricante: str | None = None
    quimica: str | None = None
    fonte: str = ""                          # "powercfg", "wmi", "psutil" ou "demo"

    @property
    def saude(self) -> float | None:
        """Capacidade atual em relação à de projeto, de 0 a 100."""
        projetada, atual = self.capacidade_projetada, self.capacidade_atual
        if not projetada or projetada <= 0 or atual is None or atual < 0:
            return None
        return min(100.0, round(atual / projetada * 100, 1))

    @property
    def desgaste(self) -> float | None:
        saude = self.saude
        return None if saude is None else round(100.0 - saude, 1)

    @property
    def capacidade_perdida(self) -> int | None:
        if self.saude is None:
            return None
        return max(0, self.capacidade_projetada - self.capacidade_atual)


# --------------------------------------------------------------------------
# Utilitários
# --------------------------------------------------------------------------

def _inteiro(valor) -> int | None:
    try:
        return int(float(str(valor).strip()))
    except (TypeError, ValueError):
        return None


def _texto(valor) -> str | None:
    if valor is None:
        return None
    texto = str(valor).replace("\x00", "").strip()
    return texto or None


def _quimica_legivel(codigo: str | None) -> str | None:
    if not codigo:
        return None
    return _QUIMICAS.get(codigo.upper(), codigo)


def _executar(comando: list[str]) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(
            comando,
            capture_output=True,
            timeout=_TIMEOUT,
            creationflags=_SEM_JANELA,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


# --------------------------------------------------------------------------
# Estado atual (rápido)
# --------------------------------------------------------------------------

def ler_estado_atual() -> dict | None:
    """Carga, ligação à corrente e autonomia. None se não houver bateria."""
    try:
        bateria = psutil.sensors_battery()
    except Exception:  # psutil pode falhar em sistemas sem suporte
        return None

    if bateria is None:
        return None

    segundos = bateria.secsleft
    if segundos is None or segundos < 0:  # desconhecido (-1) ou ilimitado (-2)
        segundos = None

    return {
        "carga": max(0, min(100, round(bateria.percent))),
        "ligada": bateria.power_plugged,
        "segundos_restantes": segundos,
    }


# --------------------------------------------------------------------------
# Saúde (Windows)
# --------------------------------------------------------------------------

def _nome_local(tag: str) -> str:
    """'{namespace}Tag' -> 'Tag'."""
    return tag.rsplit("}", 1)[-1]


def interpretar_xml_powercfg(conteudo: bytes | str) -> dict | None:
    """Extrai capacidades e ciclos do XML de `powercfg /batteryreport /xml`."""
    try:
        raiz = ET.fromstring(conteudo)
    except ET.ParseError:
        return None

    projetada = atual = 0
    ciclos = None
    nome = fabricante = quimica = None
    encontrou = False

    for no in raiz.iter():
        if _nome_local(no.tag) != "Battery":
            continue

        campos = {_nome_local(f.tag): (f.text or "").strip() for f in no}
        capacidade_projeto = _inteiro(campos.get("DesignCapacity"))
        capacidade_cheia = _inteiro(campos.get("FullChargeCapacity"))
        if not capacidade_projeto or capacidade_projeto <= 0:
            continue
        if capacidade_cheia is None or capacidade_cheia < 0:
            continue

        encontrou = True
        # Em portáteis com duas baterias, a saúde é calculada sobre o conjunto.
        projetada += capacidade_projeto
        atual += capacidade_cheia

        # Um contador a 0 significa quase sempre "não reportado".
        n_ciclos = _inteiro(campos.get("CycleCount"))
        if n_ciclos and n_ciclos > 0:
            ciclos = max(ciclos or 0, n_ciclos)

        nome = nome or _texto(campos.get("Id"))
        fabricante = fabricante or _texto(campos.get("Manufacturer"))
        quimica = quimica or _texto(campos.get("Chemistry"))

    if not encontrou:
        return None

    return {
        "capacidade_projetada": projetada,
        "capacidade_atual": atual,
        "ciclos": ciclos,
        "nome": nome,
        "fabricante": fabricante,
        "quimica": _quimica_legivel(quimica),
        "fonte": "powercfg",
    }


def ler_saude_powercfg() -> dict | None:
    if not E_WINDOWS:
        return None

    with tempfile.TemporaryDirectory(prefix="bhm_") as pasta:
        destino = os.path.join(pasta, "battery-report.xml")
        resultado = _executar(["powercfg", "/batteryreport", "/xml", "/output", destino])
        if resultado is None or resultado.returncode != 0:
            return None
        try:
            with open(destino, "rb") as ficheiro:
                return interpretar_xml_powercfg(ficheiro.read())
        except OSError:
            return None


_SCRIPT_WMI = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$s = Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData | Select-Object -First 1
$f = Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity | Select-Object -First 1
$c = Get-CimInstance -Namespace root/wmi -ClassName BatteryCycleCount | Select-Object -First 1
[pscustomobject]@{
    design = $s.DesignedCapacity
    full   = $f.FullChargedCapacity
    cycles = $c.CycleCount
    name   = $s.DeviceName
    maker  = $s.ManufactureName
} | ConvertTo-Json -Compress
"""


def interpretar_json_wmi(texto: str) -> dict | None:
    try:
        bruto = json.loads(texto)
    except (TypeError, ValueError):
        return None
    if not isinstance(bruto, dict):
        return None

    projetada = _inteiro(bruto.get("design"))
    atual = _inteiro(bruto.get("full"))
    if not projetada or projetada <= 0 or atual is None or atual < 0:
        return None

    ciclos = _inteiro(bruto.get("cycles"))
    return {
        "capacidade_projetada": projetada,
        "capacidade_atual": atual,
        "ciclos": ciclos if ciclos and ciclos > 0 else None,
        "nome": _texto(bruto.get("name")),
        "fabricante": _texto(bruto.get("maker")),
        "quimica": None,
        "fonte": "wmi",
    }


def ler_saude_wmi() -> dict | None:
    if not E_WINDOWS:
        return None

    resultado = _executar(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT_WMI]
    )
    if resultado is None or resultado.returncode != 0:
        return None
    return interpretar_json_wmi(resultado.stdout.decode("utf-8-sig", errors="replace"))


def ler_saude_real() -> dict | None:
    """Tenta o powercfg e, se não resultar, o WMI."""
    for leitor in (ler_saude_powercfg, ler_saude_wmi):
        dados = leitor()
        if dados:
            return dados
    return None


# --------------------------------------------------------------------------
# API usada pela interface
# --------------------------------------------------------------------------

def obter_dados_demo() -> DadosBateria:
    return DadosBateria(
        modo="DEMO",
        carga=75,
        ligada=False,
        segundos_restantes=3 * 3600 + 12 * 60,
        capacidade_projetada=50000,
        capacidade_atual=43500,
        ciclos=324,
        nome="Bateria de demonstração",
        quimica="Li-ion",
        fonte="demo",
    )


def obter_dados_reais() -> DadosBateria | None:
    """
    Lê a bateria real. Pode demorar alguns segundos (powercfg), por isso deve
    ser chamada fora da thread da interface.
    Devolve None se o computador não tiver bateria.
    """
    estado = ler_estado_atual()
    if estado is None:
        return None  # PC de secretária: nem vale a pena chamar o powercfg

    saude = ler_saude_real() or {"fonte": "psutil"}
    return DadosBateria(modo="REAL", **estado, **saude)


def atualizar_estado(dados: DadosBateria) -> DadosBateria:
    """Atualiza só a carga/ligação (rápido), mantendo a saúde já lida."""
    if dados.modo != "REAL":
        return dados
    estado = ler_estado_atual()
    return replace(dados, **estado) if estado else dados
