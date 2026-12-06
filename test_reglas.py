import unittest
from motor_red import ejecutar, validar
from test_biblioteca import nodo,d,modelo
class PruebasReglas(unittest.TestCase):
    def red(self):
        return modelo([nodo('g','Generador',tiempo=d(2)),nodo('a','Asignación',atributo='Costo',valor=3),nodo('d','Decisión',modo='Atributo',atributo='Costo',operador='>=',valor=3,verdadero='r',falso='f'),nodo('r','Registro',indicador='Costo',medida='Atributo numérico',atributo='Costo'),nodo('s','Salida'),nodo('f','Salida')],[('g','a'),('a','d'),('d','r'),('d','f'),('r','s')])
    def test_verdadero(self):
        r=ejecutar(self.red())
        self.assertTrue((r['Entidades'].Destino=='s').all())
        self.assertEqual(r['Registros'].Valor.tolist(),[3]*10)
    def test_falso(self):
        m=self.red(); m['nodos'][2]['valor']=4
        r=ejecutar(m)
        self.assertTrue((r['Entidades'].Destino=='f').all())
        self.assertTrue(r['Registros'].empty)
    def test_rutas_invalidas(self):
        m=self.red(); m['nodos'][2]['falso']='r'
        with self.assertRaises(ValueError): validar(m)
    def test_conteo(self):
        m=self.red(); m['nodos'][3]['medida']='Conteo'
        self.assertEqual(ejecutar(m)['Registros'].Valor.sum(),10)
if __name__=='__main__': unittest.main()
