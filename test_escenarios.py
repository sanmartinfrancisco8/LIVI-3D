import unittest
from motor_red import ejecutar
from escenarios import comparar
from test_biblioteca import nodo,d,modelo
import copy,json
class PruebasEscenarios(unittest.TestCase):
    def base(self):
        return modelo([nodo('g','Generador',tiempo=d(2)),nodo('a','Almacén',capacidad=1,tiempo=d(4)),nodo('s','Salida')],[('g','a'),('a','s')])
    def test_almacen(self):
        r=ejecutar(self.base())
        self.assertEqual(r['Réplicas'].Salidas.tolist(),[2,2])
        self.assertEqual(r['Réplicas'].Pendientes.tolist(),[3,3])
        self.assertEqual(r['Estaciones']['Utilización %'].tolist(),[80,80])
    def test_comparacion(self):
        a=self.base(); b=copy.deepcopy(a); b['nodos'][1]['capacidad']=2
        r=comparar(a,b)['Comparación'].set_index('Indicador')
        self.assertEqual(r.loc['Salidas','Diferencia B-A'],1)
    def test_contador(self):
        m=modelo([nodo('g','Generador',tiempo=d(2)),nodo('a','Asignación',atributo='V',valor=2,operacion='Incrementar'),nodo('b','Asignación',atributo='V',valor=3,operacion='Incrementar'),nodo('s','Salida')],[('g','a'),('a','b'),('b','s')])
        self.assertTrue(all(json.loads(x)=={'V':5} for x in ejecutar(m)['Entidades']['Atributos JSON']))
if __name__=='__main__': unittest.main()
