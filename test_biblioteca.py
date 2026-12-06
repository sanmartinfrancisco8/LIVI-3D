import unittest
import json
from motor_red import ejecutar, validar

def nodo(i,t,**kw):
    return dict(id=i,nombre=i,tipo=t,**kw)
def d(a):
    return dict(tipo='Constante',a=a,b=0,c=0)
def modelo(ns,ar,H=10):
    return dict(nombre='Biblioteca',horizonte=H,replicas=2,semilla=1,nodos=ns,aristas=[dict(origen=a,destino=b,peso=1) for a,b in ar])
class PruebasBiblioteca(unittest.TestCase):
    def test_lote_y_separacion(self):
        m=modelo([nodo('g','Generador',tiempo=d(2)),nodo('b','Agrupación',tamano=2),nodo('p','Proceso',capacidad=1,tiempo=d(1)),nodo('x','Separación'),nodo('s','Salida')],[('g','b'),('b','p'),('p','x'),('x','s')])
        r=ejecutar(m)
        self.assertEqual(r['Réplicas'].Llegadas.tolist(),[5,5])
        self.assertEqual(r['Réplicas'].Salidas.tolist(),[4,4])
        self.assertEqual(r['Réplicas'].Pendientes.tolist(),[1,1])
        self.assertEqual(r['Estaciones'].Inicios.tolist(),[2,2])
        self.assertEqual(r['Estaciones']['Utilización %'].tolist(),[20,20])
        self.assertEqual(len(r['Lotes']),8)
        self.assertEqual(r['Réplicas']['Espera media min'].tolist(),[1,1])
    def test_sincronizacion(self):
        m=modelo([nodo('a','Generador',tiempo=d(2)),nodo('b','Generador',tiempo=d(3)),nodo('m','Sincronización'),nodo('s','Salida')],[('a','m'),('b','m'),('m','s')],6)
        r=ejecutar(m)
        self.assertEqual(r['Réplicas'].Llegadas.tolist(),[5,5])
        self.assertEqual(r['Réplicas'].Salidas.tolist(),[4,4])
        self.assertEqual(r['Réplicas'].Pendientes.tolist(),[1,1])
        self.assertEqual(r['Lotes']['Unidades originales'].tolist(),[2,2,2,2])
    def test_asignacion(self):
        m=modelo([nodo('g','Generador',tiempo=d(2)),nodo('a','Asignación',atributo='Prioridad',valor=3),nodo('s','Salida')],[('g','a'),('a','s')])
        r=ejecutar(m)
        self.assertTrue(all(json.loads(x)=={'Prioridad':3} for x in r['Entidades']['Atributos JSON']))
        self.assertEqual(r['Réplicas'].Salidas.tolist(),[5,5])
    def test_lote_invalido(self):
        m=modelo([nodo('g','Generador',tiempo=d(2)),nodo('b','Agrupación',tamano=1),nodo('s','Salida')],[('g','b'),('b','s')])
        with self.assertRaises(ValueError): validar(m)
    def test_match_invalido(self):
        m=modelo([nodo('g','Generador',tiempo=d(2)),nodo('m','Sincronización'),nodo('s','Salida')],[('g','m'),('m','s')])
        with self.assertRaises(ValueError): validar(m)
if __name__=='__main__': unittest.main()
