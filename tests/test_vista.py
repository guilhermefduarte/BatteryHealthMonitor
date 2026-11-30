import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import battery
import vista
from battery import DadosBateria


class TestFormatacao(unittest.TestCase):
    def test_wh(self):
        self.assertEqual(vista.formatar_wh(43500), "43,5 Wh")
        self.assertEqual(vista.formatar_wh(50000), "50,0 Wh")

    def test_inteiro_com_espaco(self):
        self.assertEqual(vista.formatar_inteiro(43500), "43\u00a0500")
        self.assertEqual(vista.formatar_inteiro(324), "324")

    def test_duracao(self):
        self.assertEqual(vista.formatar_duracao(3 * 3600 + 12 * 60), "3 h 12 min")
        self.assertEqual(vista.formatar_duracao(2 * 3600), "2 h")
        self.assertEqual(vista.formatar_duracao(45 * 60), "45 min")
        self.assertEqual(vista.formatar_duracao(20), "menos de 1 min")


class TestClassificacao(unittest.TestCase):
    def test_limites(self):
        casos = {95: "bom", 90: "bom", 85: "bom", 80: "bom", 79.9: "aviso",
                 60: "aviso", 59.9: "mau", 10: "mau"}
        for saude, cor in casos.items():
            self.assertEqual(vista.classificar_saude(saude)[2], cor, saude)

    def test_titulos(self):
        self.assertEqual(vista.classificar_saude(95)[0], "Excelente")
        self.assertEqual(vista.classificar_saude(85)[0], "Boa condição")
        self.assertEqual(vista.classificar_saude(70)[0], "Desgaste moderado")
        self.assertEqual(vista.classificar_saude(40)[0], "Desgaste elevado")


class TestVistas(unittest.TestCase):
    def test_demo(self):
        v = vista.construir_vista(battery.obter_dados_demo())
        self.assertEqual(v.etiqueta_modo, "DEMO")
        self.assertEqual(v.gauge_valor, 87.0)
        self.assertEqual(v.titulo, "Boa condição")
        self.assertEqual(len(v.cartoes), 6)
        c = {x.titulo: x for x in v.cartoes}
        self.assertEqual(c["Capacidade de projeto"].valor, "50,0 Wh")
        self.assertEqual(c["Capacidade atual"].detalhe, "43\u00a0500 mWh")
        self.assertEqual(c["Desgaste"].valor, "13,0%")
        self.assertEqual(c["Desgaste"].detalhe, "6,5 Wh perdidos")
        self.assertEqual(c["Ciclos de carga"].valor, "324")
        self.assertEqual(c["Carga atual"].valor, "75%")
        self.assertEqual(c["Carga atual"].progresso, 0.75)
        self.assertEqual(c["Alimentação"].valor, "A descarregar")
        self.assertEqual(c["Alimentação"].detalhe, "3 h 12 min restantes")

    def test_sem_bateria(self):
        v = vista.construir_vista(None)
        self.assertTrue(v.pode_ver_demo)
        self.assertIsNone(v.gauge_valor)
        self.assertEqual(v.titulo, "Nenhuma bateria detetada")
        self.assertEqual(len(v.cartoes), 6)

    def test_bateria_sem_capacidades(self):
        d = DadosBateria("REAL", carga=64, ligada=True, fonte="psutil")
        v = vista.construir_vista(d)
        self.assertIsNone(v.gauge_valor)
        self.assertEqual(v.titulo, "Capacidade indisponível")
        c = {x.titulo: x for x in v.cartoes}
        self.assertEqual(c["Desgaste"].valor, "N/D")
        self.assertEqual(c["Carga atual"].valor, "64%")
        self.assertEqual(c["Alimentação"].valor, "A carregar")
        self.assertFalse(v.pode_ver_demo)

    def test_carga_baixa_muda_de_cor(self):
        base = dict(modo="REAL", capacidade_projetada=100, capacidade_atual=90)
        baixa = vista.construir_vista(DadosBateria(carga=10, ligada=False, **base))
        media = vista.construir_vista(DadosBateria(carga=25, ligada=False, **base))
        ligada = vista.construir_vista(DadosBateria(carga=10, ligada=True, **base))
        carga = lambda v: [c for c in v.cartoes if c.titulo == "Carga atual"][0]
        self.assertEqual(carga(baixa).cor, "mau")
        self.assertEqual(carga(media).cor, "aviso")
        self.assertEqual(carga(ligada).cor, "texto")

    def test_carga_completa(self):
        d = DadosBateria("REAL", carga=100, ligada=True,
                         capacidade_projetada=100, capacidade_atual=90)
        v = vista.construir_vista(d)
        alim = [c for c in v.cartoes if c.titulo == "Alimentação"][0]
        self.assertEqual(alim.valor, "Carga completa")

    def test_ciclos_nao_reportados(self):
        d = DadosBateria("REAL", carga=50, ligada=False,
                         capacidade_projetada=100, capacidade_atual=90, ciclos=None)
        ciclos = [c for c in vista.construir_vista(d).cartoes
                  if c.titulo == "Ciclos de carga"][0]
        self.assertEqual(ciclos.valor, "N/D")

    def test_cores_existem(self):
        d = battery.obter_dados_demo()
        for v in (vista.construir_vista(d), vista.construir_vista(None),
                  vista.vista_a_analisar("REAL"), vista.vista_erro("x")):
            for chave in (v.cor_modo, v.gauge_cor, v.cor_titulo, *(c.cor for c in v.cartoes)):
                self.assertIn(chave, vista.CORES)

    def test_rodape(self):
        hora = datetime(2026, 11, 4, 9, 5, 7)
        txt = vista.texto_rodape(battery.obter_dados_demo(), hora)
        self.assertIn("09:05:07", txt)
        self.assertIn("demonstração", txt)


if __name__ == "__main__":
    unittest.main()
