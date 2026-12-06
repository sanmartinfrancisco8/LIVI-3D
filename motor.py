"""Motor de eventos discretos LIVI 3D. Tiempo en minutos; horizonte finito."""
from dataclasses import dataclass
import heapq, itertools
from collections import deque
import numpy as np
import pandas as pd
from scipy import stats

@dataclass(frozen=True)
class Distribucion:
    tipo: str
    a: float
    b: float = 0
    c: float = 0
    def validar(self):
        if not np.isfinite([self.a,self.b,self.c]).all(): raise ValueError('Parámetros no finitos')
        if self.tipo in ('Constante','Exponencial') and self.a>0: return
        if self.tipo=='Uniforme' and 0<self.a<=self.b: return
        if self.tipo=='Triangular' and 0<self.a<=self.b<=self.c and self.a<self.c: return
        if self.tipo=='Normal truncada' and self.a>0 and self.b>0: return
        raise ValueError(f'Distribución inválida: {self}')
    def muestra(self,rng):
        if self.tipo=='Constante': return self.a
        if self.tipo=='Exponencial': return max(1e-9,rng.exponential(self.a))
        if self.tipo=='Uniforme': return rng.uniform(self.a,self.b)
        if self.tipo=='Triangular': return rng.triangular(self.a,self.b,self.c)
        if self.tipo=='Normal truncada': return max(1e-9,stats.truncnorm.rvs(-self.a/self.b,np.inf,loc=self.a,scale=self.b,random_state=rng))
        raise ValueError(self.tipo)

@dataclass(frozen=True)
class Estacion:
    nombre: str
    capacidad: int
    tiempo: Distribucion

def simular(llegadas, estaciones, horizonte=480, replicas=10, semilla=12345, reproceso=0., max_reprocesos=1):
    llegadas.validar()
    if not estaciones or horizonte<=0 or not 1<=replicas<=1000 or not 0<=reproceso<=1 or not 0<=max_reprocesos<=20 or semilla<0: raise ValueError('Configuración inválida')
    if len({s.nombre for s in estaciones})!=len(estaciones): raise ValueError('Nombres de estaciones duplicados')
    for s in estaciones:
        s.tiempo.validar()
        if not 1<=s.capacidad<=1000: raise ValueError('Capacidad inválida')
    resumen=[]; recursos=[]; eventos=[]; entidades=[]
    for r, child in enumerate(np.random.SeedSequence(semilla).spawn(replicas),1):
        rng=np.random.default_rng(child); agenda=[]; orden=itertools.count(); colas=[deque() for _ in estaciones]; ocup=[0]*len(estaciones); area_q=np.zeros(len(estaciones)); area_b=area_q.copy(); max_q=[0]*len(estaciones); visitas=[0]*len(estaciones); ultimo=0.; info={}; n=0; buenos=0; rechazo=0; vueltas=0; esperas=[]; ciclos=[]
        def agendar(t,tipo,e=0,j=0): heapq.heappush(agenda,(t,0 if tipo=='fin' else 1,next(orden),tipo,e,j))
        def registrar(t,e,j,tipo): eventos.append((r,t,e,estaciones[j].nombre if j>=0 else '',tipo))
        def iniciar(t,j):
            while colas[j] and ocup[j]<estaciones[j].capacidad:
                e,entrada=colas[j].popleft(); ocup[j]+=1; info[e]['espera']+=t-entrada; visitas[j]+=1
                registrar(t,e,j,'Inicio'); agendar(t+estaciones[j].tiempo.muestra(rng),'fin',e,j)
        def entrar(t,e,j):
            registrar(t,e,j,'Entrada a estación'); colas[j].append((e,t)); iniciar(t,j); max_q[j]=max(max_q[j],len(colas[j]))
        agendar(llegadas.muestra(rng),'llegada')
        pasos=0
        while agenda and agenda[0][0]<=horizonte:
            pasos+=1
            if pasos>150000 or len(eventos)>500000: raise ValueError('Límite de eventos; reduzca horizonte, réplicas o frecuencia.')
            t,_,__,tipo,e,j=heapq.heappop(agenda); dt=t-ultimo; area_q+=dt*np.array([len(q) for q in colas]); area_b+=dt*np.array(ocup); ultimo=t
            if tipo=='llegada':
                n+=1; info[n]={'llegada':t,'espera':0.,'reprocesos':0,'estado':'Pendiente','salida':None}; registrar(t,n,-1,'Llegada'); entrar(t,n,0); agendar(t+llegadas.muestra(rng),'llegada')
            else:
                ocup[j]-=1; registrar(t,e,j,'Fin'); iniciar(t,j)
                if j+1<len(estaciones): entrar(t,e,j+1)
                else:
                    if rng.random()<reproceso:
                        if info[e]['reprocesos']<max_reprocesos:
                            info[e]['reprocesos']+=1; vueltas+=1; registrar(t,e,-1,'Reproceso'); entrar(t,e,0); continue
                        rechazo+=1; estado='Rechazado'
                    else: buenos+=1; estado='Conforme'
                    info[e]['estado']=estado; info[e]['salida']=t; esperas.append(info[e]['espera']); ciclos.append(t-info[e]['llegada']); registrar(t,e,-1,estado)
        area_q+=(horizonte-ultimo)*np.array([len(q) for q in colas]); area_b+=(horizonte-ultimo)*np.array(ocup)
        for j,s in enumerate(estaciones): recursos.append((r,s.nombre,100*area_b[j]/(horizonte*s.capacidad),area_q[j]/horizonte,max_q[j],visitas[j]))
        for e,d in info.items(): entidades.append((r,e,d['llegada'],d['salida'],d['estado'],d['reprocesos'],d['espera'] if d['salida'] is not None else None, d['salida']-d['llegada'] if d['salida'] is not None else None))
        resumen.append((r,n,buenos,rechazo,n-buenos-rechazo,vueltas,np.mean(esperas) if esperas else np.nan,np.mean(ciclos) if ciclos else np.nan,buenos/(horizonte/60)))
    return {'Réplicas':pd.DataFrame(resumen,columns=['Réplica','Llegadas','Conformes','Rechazados','Pendientes','Reprocesos','Espera media min','Ciclo medio min','Conformes por hora']), 'Estaciones':pd.DataFrame(recursos,columns=['Réplica','Estación','Utilización %','Cola media','Cola máxima','Inicios']), 'Eventos':pd.DataFrame(eventos,columns=['Réplica','Tiempo min','Entidad','Estación','Evento']), 'Entidades':pd.DataFrame(entidades,columns=['Réplica','Entidad','Llegada min','Salida min','Estado','Reprocesos','Espera min','Ciclo min'])}

def estadisticas(df, confianza=.95):
    filas=[]
    for col in df.select_dtypes(include='number'):
        if col=='Réplica': continue
        x=df[col].replace([np.inf,-np.inf],np.nan).dropna(); n=len(x); m=x.mean(); sd=x.std(ddof=1); ee=sd/np.sqrt(n) if n else np.nan; hw=stats.t.ppf((1+confianza)/2,n-1)*ee if n>1 else np.nan
        filas.append((col,n,m,sd,ee,hw,m-hw,m+hw))
    return pd.DataFrame(filas,columns=['Indicador','n','Media','Desv. estándar','Error estándar','Semiancho IC','IC inferior','IC superior'])
