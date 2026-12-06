import unittest
import pandas as pd
from motor_red import ejemplo, ejecutar, validar

def simple():
    d=lambda a:dict(tipo='Constante',a=a,b=0,c=0)
    return dict(nombre='Prueba',horizonte=20,replicas=2,semilla=1,nodos=[dict(id='g',nombre='Llegadas',tipo='Generador',tiempo=d(5)),dict(id='p',nombre='Proceso',tipo='Proceso',capacidad=1,tiempo=d(2)),dict(id='s',nombre='Salida',tipo='Salida')],aristas=[dict(origen='g',destino='p',peso=1),dict(origen='p',destino='s',peso=1)])

class PruebasRed(unittest.TestCase):
    def test_determinista(self):
        r=ejecutar(simple())
        self.assertEqual(r['Réplicas'].Salidas.tolist(),[3,3])
        self.assertEqual(r['Réplicas'].Pendientes.tolist(),[1,1])
        self.assertEqual(r['Estaciones']['Utilización %'].tolist(),[30,30])
    def test_red_y_balance(self):
        m=ejemplo(); m['replicas']=3
        a=ejecutar(m); b=ejecutar(m)
        d=a['Réplicas']
        self.assertTrue((d.Llegadas==d.Salidas+d.Pendientes).all())
        self.assertTrue(a['Estaciones']['Utilización %'].between(0,100).all())
        self.assertEqual(len(a['Estaciones']),15)
        pd.testing.assert_frame_equal(a['Eventos'],b['Eventos'])
    def test_ruta_invalida(self):
        m=simple(); m['aristas'].pop()
        with self.assertRaises(ValueError): validar(m)
    def test_rutas_paralelas(self):
        m=ejemplo(); m['replicas']=2
        r=ejecutar(m)
        for linea in ('Línea 1','Línea 2','Línea 3'):
            self.assertTrue((r['Eventos'].Nodo==linea).any())
    def test_retornos(self):
        m=ejemplo(); m['replicas']=2
        m['horizonte']=960
        for e in m['aristas']:
            if e['origen']=='q': e['peso']=1
        r=ejecutar(m)
        self.assertTrue((r['Eventos'].Nodo=='Reproceso').any())
        self.assertTrue((r['Réplicas'].Llegadas==r['Réplicas'].Salidas+r['Réplicas'].Pendientes).all())
if __name__=='__main__': unittest.main()
