import unittest
import pandas as pd
from motor import Distribucion as D, Estacion as E, simular, estadisticas
class Pruebas(unittest.TestCase):
    def test_determinista(self):
        r=simular(D('Constante',5),[E('A',1,D('Constante',2))],20,2,1)
        self.assertEqual(r['Réplicas'].Conformes.tolist(),[3,3]); self.assertEqual(r['Réplicas'].Pendientes.tolist(),[1,1]); self.assertEqual(r['Estaciones']['Utilización %'].tolist(),[30,30]); self.assertEqual(r['Réplicas']['Espera media min'].tolist(),[0,0])
    def test_reproceso(self):
        r=simular(D('Constante',10),[E('A',1,D('Constante',1))],25,2,1,1,1)
        self.assertEqual(r['Réplicas'].Rechazados.tolist(),[2,2]); self.assertEqual(r['Réplicas'].Reprocesos.tolist(),[2,2])
    def test_balance_y_reproducibilidad(self):
        args=(D('Exponencial',8),[E('A',2,D('Triangular',3,5,7)),E('B',1,D('Exponencial',6))],480,10,123,0.1,1)
        a=simular(*args); b=simular(*args); d=a['Réplicas']; self.assertTrue((d.Llegadas==d.Conformes+d.Rechazados+d.Pendientes).all()); self.assertTrue(a['Estaciones']['Utilización %'].between(0,100).all()); pd.testing.assert_frame_equal(a['Eventos'],b['Eventos']); self.assertEqual(len(estadisticas(d)),8)
    def test_cola(self):
        r=simular(D('Constante',2),[E('A',1,D('Constante',5))],10,1,1); self.assertEqual(r['Estaciones']['Cola máxima'].iloc[0],3); self.assertAlmostEqual(r['Estaciones']['Cola media'].iloc[0],0.9)
if __name__=='__main__': unittest.main()
