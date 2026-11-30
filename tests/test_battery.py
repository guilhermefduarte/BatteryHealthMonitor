import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import battery
from battery import DadosBateria

# Exemplo escrito à mão com a estrutura do relatório XML do powercfg
# (não foi capturado de um portátil real).
XML_UMA_BATERIA = b"""<?xml version="1.0" encoding="UTF-8"?>
<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012" Version="1.1">
  <ReportInformation><ReportVersion>1.1</ReportVersion></ReportInformation>
  <Batteries>
    <Battery>
      <Id>DELL 8J8D1</Id>
      <Manufacturer>SMP</Manufacturer>
      <Chemistry>LION</Chemistry>
      <DesignCapacity>50000</DesignCapacity>
      <FullChargeCapacity>43500</FullChargeCapacity>
      <CycleCount>324</CycleCount>
    </Battery>
  </Batteries>
</BatteryReport>"""

XML_SEM_BATERIAS = b"""<?xml version="1.0" encoding="UTF-8"?>
<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <Batteries/>
</BatteryReport>"""

XML_DUAS_BATERIAS = b"""<?xml version="1.0"?>
<BatteryReport>
  <Batteries>
    <Battery><DesignCapacity>40000</DesignCapacity><FullChargeCapacity>30000</FullChargeCapacity><CycleCount>100</CycleCount></Battery>
    <Battery><DesignCapacity>20000</DesignCapacity><FullChargeCapacity>20000</FullChargeCapacity><CycleCount>250</CycleCount></Battery>
  </Batteries>
</BatteryReport>"""


class TestSaude(unittest.TestCase):
    def test_saude_normal(self):
        d = DadosBateria("REAL", capacidade_projetada=50000, capacidade_atual=43500)
        self.assertEqual(d.saude, 87.0)
        self.assertEqual(d.desgaste, 13.0)
        self.assertEqual(d.capacidade_perdida, 6500)

    def test_saude_nunca_passa_de_100(self):
        d = DadosBateria("REAL", capacidade_projetada=50000, capacidade_atual=52000)
        self.assertEqual(d.saude, 100.0)
        self.assertEqual(d.capacidade_perdida, 0)

    def test_saude_indisponivel(self):
        for proj, atual in [(None, 1000), (0, 1000), (50000, None), (-5, 10)]:
            d = DadosBateria("REAL", capacidade_projetada=proj, capacidade_atual=atual)
            self.assertIsNone(d.saude)
            self.assertIsNone(d.desgaste)
            self.assertIsNone(d.capacidade_perdida)


class TestXmlPowercfg(unittest.TestCase):
    def test_uma_bateria(self):
        r = battery.interpretar_xml_powercfg(XML_UMA_BATERIA)
        self.assertEqual(r["capacidade_projetada"], 50000)
        self.assertEqual(r["capacidade_atual"], 43500)
        self.assertEqual(r["ciclos"], 324)
        self.assertEqual(r["nome"], "DELL 8J8D1")
        self.assertEqual(r["fabricante"], "SMP")
        self.assertEqual(r["quimica"], "Li-ion")
        self.assertEqual(r["fonte"], "powercfg")

    def test_sem_baterias(self):
        self.assertIsNone(battery.interpretar_xml_powercfg(XML_SEM_BATERIAS))

    def test_xml_invalido(self):
        self.assertIsNone(battery.interpretar_xml_powercfg(b"isto nao e xml"))

    def test_duas_baterias_somam_capacidades(self):
        r = battery.interpretar_xml_powercfg(XML_DUAS_BATERIAS)
        self.assertEqual(r["capacidade_projetada"], 60000)
        self.assertEqual(r["capacidade_atual"], 50000)
        self.assertEqual(r["ciclos"], 250)

    def test_ciclos_zero_conta_como_nao_reportado(self):
        xml = XML_UMA_BATERIA.replace(b"<CycleCount>324", b"<CycleCount>0")
        self.assertIsNone(battery.interpretar_xml_powercfg(xml)["ciclos"])

    def test_capacidade_de_projeto_invalida(self):
        xml = XML_UMA_BATERIA.replace(b"<DesignCapacity>50000", b"<DesignCapacity>0")
        self.assertIsNone(battery.interpretar_xml_powercfg(xml))


class TestJsonWmi(unittest.TestCase):
    def test_valido(self):
        txt = '{"design":50000,"full":43500,"cycles":324,"name":"BAT0","maker":"ACME"}'
        r = battery.interpretar_json_wmi(txt)
        self.assertEqual(r["capacidade_projetada"], 50000)
        self.assertEqual(r["capacidade_atual"], 43500)
        self.assertEqual(r["ciclos"], 324)
        self.assertEqual(r["fonte"], "wmi")

    def test_tudo_nulo(self):
        txt = '{"design":null,"full":null,"cycles":null,"name":null,"maker":null}'
        self.assertIsNone(battery.interpretar_json_wmi(txt))

    def test_lixo(self):
        self.assertIsNone(battery.interpretar_json_wmi(""))
        self.assertIsNone(battery.interpretar_json_wmi("[1, 2]"))


class TestLeituraReal(unittest.TestCase):
    def test_sem_bateria_nao_chama_powercfg(self):
        with mock.patch.object(battery, "ler_estado_atual", return_value=None), \
             mock.patch.object(battery, "ler_saude_real") as saude:
            self.assertIsNone(battery.obter_dados_reais())
            saude.assert_not_called()

    def test_bateria_sem_capacidades(self):
        estado = {"carga": 80, "ligada": True, "segundos_restantes": None}
        with mock.patch.object(battery, "ler_estado_atual", return_value=estado), \
             mock.patch.object(battery, "ler_saude_real", return_value=None):
            d = battery.obter_dados_reais()
        self.assertEqual(d.carga, 80)
        self.assertIsNone(d.saude)
        self.assertEqual(d.fonte, "psutil")

    def test_combina_estado_e_saude(self):
        estado = {"carga": 60, "ligada": False, "segundos_restantes": 7200}
        saude = battery.interpretar_xml_powercfg(XML_UMA_BATERIA)
        with mock.patch.object(battery, "ler_estado_atual", return_value=estado), \
             mock.patch.object(battery, "ler_saude_real", return_value=saude):
            d = battery.obter_dados_reais()
        self.assertEqual((d.modo, d.carga, d.saude, d.ciclos), ("REAL", 60, 87.0, 324))

    def test_fallback_para_wmi(self):
        wmi = {"capacidade_projetada": 1, "capacidade_atual": 1, "fonte": "wmi"}
        with mock.patch.object(battery, "ler_saude_powercfg", return_value=None), \
             mock.patch.object(battery, "ler_saude_wmi", return_value=wmi):
            self.assertEqual(battery.ler_saude_real()["fonte"], "wmi")

    def test_atualizar_estado_mantem_saude(self):
        base = DadosBateria("REAL", carga=50, capacidade_projetada=100, capacidade_atual=90)
        novo = {"carga": 49, "ligada": False, "segundos_restantes": 600}
        with mock.patch.object(battery, "ler_estado_atual", return_value=novo):
            d = battery.atualizar_estado(base)
        self.assertEqual((d.carga, d.saude), (49, 90.0))

    def test_estado_atual_traduz_psutil(self):
        fake = mock.Mock(percent=74.6, power_plugged=True, secsleft=-2)
        with mock.patch.object(battery.psutil, "sensors_battery", return_value=fake):
            self.assertEqual(
                battery.ler_estado_atual(),
                {"carga": 75, "ligada": True, "segundos_restantes": None},
            )
        with mock.patch.object(battery.psutil, "sensors_battery", return_value=None):
            self.assertIsNone(battery.ler_estado_atual())

    def test_demo(self):
        d = battery.obter_dados_demo()
        self.assertEqual((d.modo, d.saude, d.ciclos), ("DEMO", 87.0, 324))


if __name__ == "__main__":
    unittest.main()
