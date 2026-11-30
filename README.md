# Battery Health Monitor

[![Testes](https://github.com/guilhermefduarte/BatteryHealthMonitor/actions/workflows/testes.yml/badge.svg)](https://github.com/guilhermefduarte/BatteryHealthMonitor/actions/workflows/testes.yml)

Aplicação de secretária (Windows) que mostra a **saúde real da bateria** do portátil:
capacidade de projeto vs. capacidade atual, desgaste, ciclos de carga, carga atual e
estado da alimentação.

## Descarregar

Descarrega o instalador mais recente em
[**Releases**](https://github.com/guilhermefduarte/BatteryHealthMonitor/releases/latest)
(`BatteryHealthMonitor-Setup-<versão>.exe`). Requer Windows 10 ou 11 (64 bits).

> O instalador não tem assinatura digital, por isso o Windows SmartScreen pode
> mostrar um aviso. Carrega em **Mais informações → Executar mesmo assim**.

## Como funciona

| Dado | Origem |
| --- | --- |
| Carga atual, ligada à corrente, autonomia | `psutil` (atualiza sozinho a cada 15 s) |
| Capacidade de projeto, capacidade atual, ciclos, fabricante | `powercfg /batteryreport /xml` |
| Alternativa se o `powercfg` falhar | WMI (`root\wmi`) através do PowerShell |

**Saúde (%) = capacidade atual ÷ capacidade de projeto.**

A leitura do `powercfg` demora alguns segundos, por isso corre em segundo plano e a
janela nunca bloqueia. Em PCs de secretária (sem bateria) a app diz isso mesmo e
oferece o **modo Demo**.

## Executar

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Gerar o .exe e o instalador

A forma mais simples é fazer duplo clique em **`build.bat`**. O script:

1. cria o ambiente virtual (se ainda não existir) e instala as dependências;
2. corre os testes;
3. gera `dist\BatteryHealthMonitor.exe` (com ícone, sem consola e com versão nas Propriedades);
4. se o [Inno Setup 7](https://jrsoftware.org/isdl.php) (ou 6) estiver instalado, gera também
   `installer\BatteryHealthMonitor-Setup-<versão>.exe`, que cria atalhos no menu Iniciar
   e (opcionalmente) no Ambiente de Trabalho e aparece em *Adicionar/remover programas*.

Manualmente:

```bash
pip install -r requirements-dev.txt
pyinstaller BatteryHealthMonitor.spec --noconfirm --clean
```

### Lançar uma nova versão

1. Muda só `VERSAO` em `app_info.py` (ex.: `1.0.1`) e faz commit.
2. Cria e envia a tag correspondente:

   ```bash
   git tag v1.0.1
   git push origin v1.0.1
   ```

O GitHub Actions corre os testes, gera o .exe e o instalador em Windows e publica-os
automaticamente em **Releases**. Para gerar localmente, basta o `build.bat`.

## Testes

```bash
python -m unittest discover -s tests -v
```

## Estrutura

- `battery.py` — leitura dos dados (psutil, powercfg, WMI) e modelo `DadosBateria`
- `vista.py` — transforma os dados em textos, cores e valores para o ecrã
- `widgets.py` — anel de progresso animado
- `main.py` — janela principal
- `app_info.py` — nome, versão e autor da aplicação
- `assets/` — logótipo (`logo.png`) e ícone (`icon.ico`)
- `BatteryHealthMonitor.spec` — configuração do PyInstaller
- `installer.iss` — instalador (Inno Setup)
- `build.bat` — gera tudo de uma vez
- `.github/workflows/` — testes automáticos e publicação de Releases
