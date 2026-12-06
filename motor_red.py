"""Motor de redes de eventos discretos. Rutas probabilísticas, FIFO y múltiples fuentes."""
import heapq, json, operator, math
from collections import deque
import numpy as np
import pandas as pd
from motor import Distribucion

TIPOS=('Generador','Proceso','Decisión','Salida','Agrupación','Separación','Sincronización','Asignación','Registro','Almacén')
OPS={'==':operator.eq,'!=':operator.ne,'>':operator.gt,'>=':operator.ge,'<':operator.lt,'<=':operator.le}
def ejemplo():
    def d(a): return dict(tipo='Constante',a=a,b=0,c=0)
    return {'nombre':'Tres líneas industriales','horizonte':480,'replicas':10,'semilla':12345,'nodos':[
        {'id':'g','nombre':'Llegadas','tipo':'Generador','tiempo':dict(tipo='Exponencial',a=8,b=0,c=0)},
        {'id':'d','nombre':'Distribución','tipo':'Decisión'},
        *[{'id':f'p{i}','nombre':f'Línea {i}','tipo':'Proceso','capacidad':1,'tiempo':d(10)} for i in range(1,4)],
        {'id':'i','nombre':'Inspección','tipo':'Proceso','capacidad':1,'tiempo':d(4)},
        {'id':'q','nombre':'Calidad','tipo':'Decisión'},
        {'id':'r','nombre':'Reproceso','tipo':'Proceso','capacidad':1,'tiempo':d(6)},
        {'id':'s','nombre':'Productos conformes','tipo':'Salida'}],
        'aristas':[{'origen':a,'destino':b,'peso':w} for a,b,w in [('g','d',1),('d','p1',1),('d','p2',1),('d','p3',1),('p1','i',1),('p2','i',1),('p3','i',1),('i','q',1),('q','s',95),('q','r',5),('r','i',1)]]}

def validar(m):
    if not isinstance(m,dict): raise ValueError('Modelo inválido')
    for k,lo,hi in [('horizonte',1,10000),('replicas',2,100),('semilla',0,2147483647)]:
        if type(m[k]) is not int or not lo<=m[k]<=hi: raise ValueError(f'Parámetro inválido: {k}')
    ns=m['nodos']
    if not 2<=len(ns)<=40: raise ValueError('Se permiten 2 a 40 nodos')
    nodes={n['id']:n for n in ns}
    if len(nodes)!=len(ns) or any(not isinstance(n['id'],str) or not n['id'] or not isinstance(n['nombre'],str) or not n['nombre'].strip() or n['tipo'] not in TIPOS for n in ns): raise ValueError('Nodos inválidos')
    if len({n['nombre'] for n in ns})!=len(ns): raise ValueError('Nombres duplicados')
    out={k:[] for k in nodes}; rev={k:[] for k in nodes}
    if len(m['aristas'])>200: raise ValueError('Demasiadas conexiones')
    seen=set()
    for e in m['aristas']:
        a,b,w=e['origen'],e['destino'],e['peso']
        if a not in nodes or b not in nodes or a==b or (a,b) in seen or not np.isfinite(w) or not 0<w<=100000: raise ValueError('Conexión inválida')
        if nodes[b]['tipo']=='Generador': raise ValueError('No se puede entrar a un generador')
        seen.add((a,b)); out[a].append((b,float(w))); rev[b].append(a)
    fuentes=[k for k,n in nodes.items() if n['tipo']=='Generador']; salidas=[k for k,n in nodes.items() if n['tipo']=='Salida']
    if not fuentes or not salidas: raise ValueError('Se requiere generador y salida')
    for k,n in nodes.items():
        t=n['tipo']
        if t in ('Generador','Proceso','Almacén'): Distribucion(**n['tiempo']).validar()
        if t in ('Proceso','Almacén') and (type(n['capacidad']) is not int or not 1<=n['capacidad']<=100): raise ValueError('Capacidad inválida')
        if t=='Salida' and out[k]: raise ValueError('Una salida no puede tener conexiones salientes')
        if t in ('Generador','Proceso','Agrupación','Separación','Sincronización','Asignación','Registro','Almacén') and len(out[k])!=1: raise ValueError(f"{n['nombre']}: requiere exactamente una conexión saliente; use Decisión para ramificar")
        if t=='Agrupación' and (type(n.get('tamano')) is not int or not 2<=n['tamano']<=100): raise ValueError('Tamaño de lote inválido')
        if t=='Sincronización' and len(rev[k])<2: raise ValueError('Sincronización requiere al menos dos orígenes distintos')
        if t=='Asignación' and (not isinstance(n.get('atributo'),str) or not n['atributo'].strip() or len(n['atributo'])>80 or not isinstance(n.get('valor'),(str,int,float,bool)) or (isinstance(n['valor'],float) and not np.isfinite(n['valor']))): raise ValueError('Atributo o valor inválido')
        if t=='Asignación' and n.get('operacion','Fijar') not in ('Fijar','Incrementar'): raise ValueError('Operación inválida')
        if t=='Asignación' and n.get('operacion')=='Incrementar' and (type(n['valor']) not in (int,float) or not math.isfinite(n['valor'])): raise ValueError('Incremento numérico requerido')
        if t=='Registro':
            if not isinstance(n.get('indicador'),str) or not n['indicador'].strip() or len(n['indicador'])>80 or n.get('medida') not in ('Conteo','Ciclo acumulado','Espera acumulada','Atributo numérico'): raise ValueError('Registro inválido')
            if n['medida']=='Atributo numérico' and (not isinstance(n.get('atributo'),str) or not n['atributo'].strip()): raise ValueError('Registro requiere atributo')
        if t=='Decisión' and n.get('modo','Probabilidad') not in ('Probabilidad','Atributo'): raise ValueError('Modo de decisión inválido')
        if t=='Decisión' and n.get('modo')=='Atributo':
            destinos={b for b,w in out[k]}
            if len(destinos)!=2 or {n.get('verdadero'),n.get('falso')}!=destinos or n.get('operador') not in OPS or not isinstance(n.get('atributo'),str) or not n['atributo'].strip() or not isinstance(n.get('valor'),(str,int,float,bool)) or (isinstance(n['valor'],float) and not np.isfinite(n['valor'])): raise ValueError('Decisión por atributo requiere dos rutas distintas, atributo, operador y valor')
        if t=='Decisión' and not out[k]: raise ValueError('Decisión sin rutas')
    def reach(start,adj):
        visited=set(start); stack=list(start)
        while stack:
            for b in adj[stack.pop()]:
                if b not in visited: visited.add(b); stack.append(b)
        return visited
    if reach(fuentes,{k:[b for b,w in v] for k,v in out.items()})!=set(nodes) or reach(salidas,rev)!=set(nodes): raise ValueError('Todos los nodos deben ser accesibles desde un generador y alcanzar una salida')
    return nodes,out,fuentes

def ejecutar(m):
    nodes,out,fuentes=validar(m); H=m['horizonte']; R=m['replicas']
    proc=[k for k,n in nodes.items() if n['tipo'] in ('Proceso','Almacén')]
    dist={k:Distribucion(**n['tiempo']) for k,n in nodes.items() if n['tipo'] in ('Generador','Proceso','Almacén')}
    rutas={k:([b for b,w in v],np.array([w for b,w in v])/sum(w for b,w in v)) for k,v in out.items() if v}
    res=[]; est=[]; ev=[]; ents=[]; grupos=[]; registros=[]
    for r,ss in enumerate(np.random.SeedSequence(m['semilla']).spawn(R),1):
        rng=np.random.default_rng(ss); agenda=[]; orden=0; info={}; q={k:deque() for k in proc}; ocup=dict.fromkeys(proc,0); aq=dict.fromkeys(proc,0.); ab=aq.copy(); mq=ocup.copy(); inicios=ocup.copy(); ultimo=0.; terminadas=0
        buffers={k:deque() for k,n in nodes.items() if n['tipo']=='Agrupación'}
        match={k:{a:deque() for a in nodes if any(b==k for b,w in out[a])} for k,n in nodes.items() if n['tipo']=='Sincronización'}
        def agenda_evento(t,tipo,k,e=0):
            nonlocal orden
            orden+=1; heapq.heappush(agenda,(t,0 if tipo=='fin' else 1,orden,tipo,k,e))
        def log(t,k,e,tipo):
            if len(ev)>=500000: raise ValueError('Límite de 500.000 eventos; reduzca el experimento')
            ev.append((r,t,e,nodes[k]['nombre'],tipo))
        def log_paquete(t,k,paquete,tipo):
            for e in paquete: log(t,k,e,tipo)
        def comenzar(t,k):
            while q[k] and ocup[k]<nodes[k]['capacidad']:
                paquete,t0=q[k].popleft(); ocup[k]+=1; inicios[k]+=1
                for e in paquete: info[e]['espera']+=t-t0
                log_paquete(t,k,paquete,'Inicio'); agenda_evento(t+dist[k].muestra(rng),'fin',k,paquete)
        def siguiente(k):
            bs,ps=rutas[k]
            return bs[0] if len(bs)==1 else bs[int(rng.choice(len(bs),p=ps))]
        def entrar(t,k,paquete,origen):
            nonlocal terminadas
            pendientes=deque([(k,paquete,origen,0)])
            while pendientes:
                k,paquete,origen,saltos=pendientes.popleft()
                if saltos>=200: raise ValueError('Ciclo instantáneo; revise las conexiones')
                log_paquete(t,k,paquete,'Entrada')
                tipo=nodes[k]['tipo']; n=nodes[k]
                if tipo=='Salida':
                    for e in paquete:
                        info[e]['salida']=t; info[e]['destino']=n['nombre']; terminadas+=1
                    log_paquete(t,k,paquete,'Salida'); continue
                if tipo in ('Proceso','Almacén'):
                    q[k].append((paquete,t)); comenzar(t,k); mq[k]=max(mq[k],len(q[k])); continue
                if tipo=='Asignación':
                    for e in paquete:
                        attrs=info[e]['atributos']; anterior=attrs.get(n['atributo'],0)
                        if n.get('operacion')=='Incrementar':
                            if type(anterior) not in (int,float): raise ValueError('No se puede incrementar un atributo no numérico')
                            nuevo=anterior+n['valor']
                            if not math.isfinite(nuevo): raise ValueError('Contador fuera de rango')
                            attrs[n['atributo']]=nuevo
                        else: attrs[n['atributo']]=n['valor']
                    log_paquete(t,k,paquete,'Asignación')
                if tipo=='Registro':
                    for e in paquete:
                        u=info[e]; medida=n['medida']
                        v=1 if medida=='Conteo' else t-u['llegada'] if medida=='Ciclo acumulado' else u['espera'] if medida=='Espera acumulada' else u['atributos'].get(n['atributo'])
                        if isinstance(v,(int,float)) and not isinstance(v,bool) and np.isfinite(v): registros.append((r,t,e,n['nombre'],n['indicador'],medida,v))
                        else: registros.append((r,t,e,n['nombre'],n['indicador'],medida,None))
                    log_paquete(t,k,paquete,'Registro')
                if tipo=='Decisión' and n.get('modo')=='Atributo':
                    def cumple(e):
                        attrs=info[e]['atributos']
                        if n['atributo'] not in attrs: return False
                        try: return bool(OPS[n['operador']](attrs[n['atributo']],n['valor']))
                        except TypeError: return False
                    # El paquete permanece unido: todos sus integrantes deben cumplir.
                    destino=n['verdadero'] if all(cumple(e) for e in paquete) else n['falso']
                    pendientes.append((destino,paquete,k,saltos+1)); continue
                if tipo=='Agrupación':
                    buffers[k].append((paquete,t))
                    if len(buffers[k])<n['tamano']: continue
                    lote=[buffers[k].popleft() for _ in range(n['tamano'])]
                    paquete=tuple(e for p,t0 in lote for e in p)
                    for p,t0 in lote:
                        for e in p: info[e]['espera']+=t-t0
                    grupos.append((r,t,n['nombre'],'Agrupación',len(paquete),json.dumps(paquete)))
                    log_paquete(t,k,paquete,'Agrupación')
                if tipo=='Sincronización':
                    match[k][origen].append((paquete,t))
                    if not all(match[k].values()): continue
                    lote=[cola.popleft() for cola in match[k].values()]
                    paquete=tuple(e for p,t0 in lote for e in p)
                    for p,t0 in lote:
                        for e in p: info[e]['espera']+=t-t0
                    grupos.append((r,t,n['nombre'],'Sincronización',len(paquete),json.dumps(paquete)))
                    log_paquete(t,k,paquete,'Sincronización')
                if tipo=='Separación':
                    grupos.append((r,t,n['nombre'],'Separación',len(paquete),json.dumps(paquete)))
                    log_paquete(t,k,paquete,'Separación')
                    for e in paquete: pendientes.append((siguiente(k),(e,),k,saltos+1))
                    continue
                pendientes.append((siguiente(k),paquete,k,saltos+1))
        for k in fuentes: agenda_evento(dist[k].muestra(rng),'llegada',k)
        pasos=0
        while agenda and agenda[0][0]<=H:
            pasos+=1
            if pasos>150000: raise ValueError('Límite de eventos por réplica')
            t,_,__,tipo,k,e=heapq.heappop(agenda); dt=t-ultimo
            for j in proc: aq[j]+=dt*len(q[j]); ab[j]+=dt*ocup[j]
            ultimo=t
            if tipo=='llegada':
                e=len(info)+1; info[e]={'llegada':t,'salida':None,'destino':'Pendiente','espera':0.,'atributos':{}}; log(t,k,e,'Llegada'); agenda_evento(t+dist[k].muestra(rng),'llegada',k); entrar(t,siguiente(k),(e,),k)
            else:
                ocup[k]-=1; log_paquete(t,k,e,'Fin'); comenzar(t,k); entrar(t,siguiente(k),e,k)
        for k in proc:
            aq[k]+=(H-ultimo)*len(q[k]); ab[k]+=(H-ultimo)*ocup[k]
            est.append((r,nodes[k]['nombre'],100*ab[k]/(H*nodes[k]['capacidad']),aq[k]/H,mq[k],inicios[k]))
        fin=[d for d in info.values() if d['salida'] is not None]
        for e,d in info.items(): ents.append((r,e,d['llegada'],d['salida'],d['destino'],d['espera'] if d['salida'] is not None else None,d['salida']-d['llegada'] if d['salida'] is not None else None,json.dumps(d['atributos'],ensure_ascii=False)))
        res.append((r,len(info),terminadas,len(info)-terminadas,np.mean([d['espera'] for d in fin]) if fin else np.nan,np.mean([d['salida']-d['llegada'] for d in fin]) if fin else np.nan,terminadas/(H/60)))
    return {'Réplicas':pd.DataFrame(res,columns=['Réplica','Llegadas','Salidas','Pendientes','Espera media min','Ciclo medio min','Salidas por hora']),'Estaciones':pd.DataFrame(est,columns=['Réplica','Estación','Utilización %','Cola media','Cola máxima','Inicios']),'Eventos':pd.DataFrame(ev,columns=['Réplica','Tiempo min','Entidad','Nodo','Evento']),'Entidades':pd.DataFrame(ents,columns=['Réplica','Entidad','Llegada min','Salida min','Destino','Espera min','Ciclo min','Atributos JSON']), 'Lotes':pd.DataFrame(grupos,columns=['Réplica','Tiempo min','Nodo','Operación','Unidades originales','Entidades JSON']), 'Registros':pd.DataFrame(registros,columns=['Réplica','Tiempo min','Entidad','Nodo','Indicador','Medida','Valor'])}
