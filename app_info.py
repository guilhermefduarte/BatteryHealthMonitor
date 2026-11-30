"""
app_info.py
Informação da aplicação num só sítio. É usada pela janela, pelo .spec do
PyInstaller (versão do .exe) e deve coincidir com o instalador (installer.iss).
"""

NOME = "Battery Health Monitor"
NOME_EXE = "BatteryHealthMonitor"
VERSAO = "1.0.0"
AUTOR = "Guilherme Duarte"
DESCRICAO = "Diagnóstico da saúde da bateria do portátil"

# Identificador usado pelo Windows para agrupar a janela na barra de tarefas
# (sem isto, a barra mostra o ícone do Python em vez do da aplicação).
ID_WINDOWS = "GuilhermeDuarte.BatteryHealthMonitor"
