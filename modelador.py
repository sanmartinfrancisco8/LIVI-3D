"""Editor visual serial, compatible con el motor original."""
import json, io, math
import streamlit as st
import pandas as pd
from motor import Distribucion, Estacion, simular, estadisticas

def ejemplo():
    return dict(nombre='Planta industrial', horizonte=480, replicas=30, semilla=12345, probabilidad_no_conformidad=.05,max_reprocesos=1,llegadas=dict(tipo='Exponencial',a=8,b=0,c=0),estaciones=[dict(nombre=n,capacidad=k,tiempo=dict(tipo=t,a=a,b=b,c=c)) for n,k,t,a,b,c in [('Fabricación',2,'Triangular',6,10,14),('Inspección',1,'Constante',4,0,0),('Embalaje',2,'Uniforme',3,7,0)]])

def validar(m):
    if not isinstance(m,dict): raise ValueError('Formato de modelo inválido')
    if not 1<=len(m['estaciones'])<=12: raise ValueError('Se admiten de 1 a 12 estaciones')
    if not 1<=m['horizonte']<=10000 or not 2<=m['replicas']<=100 or not 0<=m['semilla']<=2147483647 or not 0<=m['probabilidad_no_conformidad']<=1 or not 0<=m['max_reprocesos']<=5: raise ValueError('Parámetros generales fuera de rango')
    if any(type(m[k]) is not int for k in ['horizonte','replicas','semilla','max_reprocesos']): raise ValueError('Se requieren valores enteros')
    Distribucion(**m['llegadas']).validar()
    nombres=set()
    for e in m['estaciones']:
        if not isinstance(e['nombre'],str) or not e['nombre'].strip() or e['nombre'] in nombres: raise ValueError('Nombres vacíos o duplicados')
        nombres.add(e['nombre'])
        if type(e['capacidad']) is not int or not 1<=e['capacidad']<=100: raise ValueError('Capacidad fuera de rango')
        Distribucion(**e['tiempo']).validar()
    return m

def media(d):
    a,b,c=d['a'],d.get('b',0),d.get('c',0)
    if d['tipo']=='Uniforme': return (a+b)/2
    if d['tipo']=='Triangular': return (a+b+c)/3
    if d['tipo']=='Normal truncada':
        from scipy.stats import truncnorm
        return float(truncnorm.mean(-a/b,math.inf,loc=a,scale=b))
    return a

def dibujar(m):
    def q(s): return json.dumps(str(s).replace('\n',' '),ensure_ascii=False)
    lines=['digraph G {','rankdir=LR; graph [bgcolor="transparent",pad=0.3]; node [shape=box,style="rounded,filled",fontname="Arial",color="#64869a",fillcolor="#e3edf4"]; edge [color="#748899"];','entrada [label="Llegadas",fillcolor="#d9eee1"];']
    prev='entrada'
    for i,e in enumerate(m['estaciones']):
        lines += [f'p{i} [label='+q(e['nombre']+' | '+str(e['capacidad'])+' recurso(s)')+'];',f'{prev} -> p{i};']; prev=f'p{i}'
    lines += ['calidad [shape=diamond,label="¿Conforme?",fillcolor="#fff0ce"];','salida [label="Salida conforme",fillcolor="#d9eee1"];','rechazo [label="Rechazo",fillcolor="#f9e0dc"];',f'{prev} -> calidad;', 'calidad -> salida [label="Sí"];']
    if m['probabilidad_no_conformidad']>0:
        lines += ['calidad -> rechazo [label="Sin retorno"];']
        if m['max_reprocesos']>0: lines += ['calidad -> p0 [label="Reproceso",color="#bb634d",constraint=false];']
    return '\n'.join(lines+['}'])

def editar_dist(d,k):
    tipos=['Constante','Exponencial','Uniforme','Triangular','Normal truncada']
    t=st.selectbox('Distribución',tipos,index=tipos.index(d['tipo']),key=k+'t')
    a=st.number_input('Valor / mínimo / media',min_value=.01,value=max(.01,float(d['a'])),key=k+'a')
    b=st.number_input('Máximo / moda / desviación',min_value=.01,value=max(.01,float(d.get('b',0) or a*1.5)),key=k+'b') if t in tipos[2:] else 0
    c=st.number_input('Máximo triangular',min_value=.01,value=max(.01,float(d.get('c',0) or b*1.5)),key=k+'c') if t=='Triangular' else 0
    return dict(tipo=t,a=a,b=b,c=c)

def mostrar():
    st.header('Modelador visual de procesos')
    st.caption('Editor de flujo serial · estaciones con recursos paralelos · decisión final y retorno a la primera estación')
    if 'modelo_visual' not in st.session_state: st.session_state.modelo_visual=ejemplo(); st.session_state.rev_visual=0
    def guardar(m):
        st.session_state.modelo_visual=m; st.session_state.rev_visual+=1
    m=st.session_state.modelo_visual
    rev=str(st.session_state.rev_visual)
    a,b,c=st.columns(3)
    if a.button('Cargar ejemplo industrial'): guardar(ejemplo()); st.rerun()
    b.download_button('Guardar modelo JSON',json.dumps(m,ensure_ascii=False,indent=2),'modelo_livi.json','application/json')
    f=c.file_uploader('Abrir modelo JSON',type=['json'])
    if f is not None and c.button('Importar modelo'):
        try: guardar(validar(json.loads(f.getvalue()))); st.rerun()
        except (ValueError,TypeError,KeyError,OverflowError) as e: st.error(str(e))
    st.graphviz_chart(dibujar(m))
    izquierda,derecha=st.columns([1,2])
    with izquierda:
        st.subheader('Biblioteca y orden')
        opciones=['Llegadas']+[str(i+1)+'. '+e['nombre'] for i,e in enumerate(m['estaciones'])]
        idx=st.selectbox('Seleccionar componente',range(len(opciones)),format_func=lambda i:opciones[i],key='sel'+rev)
        if st.button('Añadir estación',disabled=len(m['estaciones'])>=12):
            nombres={e['nombre'] for e in m['estaciones']}; n=1
            while f'Estación {n}' in nombres: n+=1
            m['estaciones'].append(dict(nombre=f'Estación {n}',capacidad=1,tiempo=dict(tipo='Constante',a=5,b=0,c=0))); guardar(m); st.rerun()
        if idx>0:
            j=idx-1; x,y,z=st.columns(3)
            if x.button('↑',disabled=j==0): m['estaciones'][j-1],m['estaciones'][j]=m['estaciones'][j],m['estaciones'][j-1]; guardar(m); st.rerun()
            if y.button('↓',disabled=j==len(m['estaciones'])-1): m['estaciones'][j+1],m['estaciones'][j]=m['estaciones'][j],m['estaciones'][j+1]; guardar(m); st.rerun()
            if z.button('Eliminar',disabled=len(m['estaciones'])==1): m['estaciones'].pop(j); guardar(m); st.rerun()
    with derecha:
        st.subheader('Propiedades del componente')
        k='prop'+rev+str(idx)
        if idx==0:
            d=editar_dist(m['llegadas'],k)
            if st.button('Aplicar propiedades'):
                try: Distribucion(**d).validar(); m['llegadas']=d; guardar(m); st.rerun()
                except ValueError as e: st.error(str(e))
        else:
            e=m['estaciones'][idx-1]; nombre=st.text_input('Nombre',e['nombre'],key=k+'n'); cap=st.number_input('Recursos paralelos',1,100,e['capacidad'],key=k+'r'); d=editar_dist(e['tiempo'],k)
            if st.button('Aplicar propiedades'):
                try:
                    Distribucion(**d).validar()
                    if not nombre.strip() or any(i!=idx-1 and x['nombre']==nombre for i,x in enumerate(m['estaciones'])): raise ValueError('Nombre vacío o duplicado')
                    m['estaciones'][idx-1]=dict(nombre=nombre,capacidad=cap,tiempo=d); guardar(m); st.rerun()
                except ValueError as e: st.error(str(e))
    with st.form('general'+rev):
        st.subheader('Parámetros del experimento')
        nombre=st.text_input('Nombre del modelo',m.get('nombre','Modelo'))
        a,b,c=st.columns(3); H=a.number_input('Horizonte (min)',1,10000,m['horizonte']); R=b.number_input('Réplicas',2,100,m['replicas']); seed=c.number_input('Semilla',0,2147483647,m['semilla'])
        a,b=st.columns(2); p=a.number_input('No conformidad (%)',0.,100.,float(m['probabilidad_no_conformidad']*100),step=.1); ret=b.number_input('Reprocesos máximos',0,5,m['max_reprocesos'])
        if st.form_submit_button('Guardar parámetros'):
            m.update(nombre=nombre,horizonte=H,replicas=R,semilla=seed,probabilidad_no_conformidad=p/100,max_reprocesos=ret); guardar(m); st.rerun()
    st.subheader('Capacidad nominal')
    demanda=60/media(m['llegadas']); filas=[]
    for e in m['estaciones']:
        cap=60*e['capacidad']/media(e['tiempo']); filas.append({'Estación':e['nombre'],'Capacidad u/h':cap,'Demanda u/h':demanda,'Carga nominal %':100*demanda/cap})
    st.dataframe(pd.DataFrame(filas),hide_index=True); st.caption('Estimación sin reprocesos ni variabilidad. Guarde los cambios antes de ejecutar.')
    if st.button('Ejecutar modelo visual',type='primary'):
        try:
            validar(m)
            res=simular(Distribucion(**m['llegadas']),[Estacion(e['nombre'],e['capacidad'],Distribucion(**e['tiempo'])) for e in m['estaciones']],m['horizonte'],m['replicas'],m['semilla'],m['probabilidad_no_conformidad'],m['max_reprocesos'])
            st.session_state.resultado=res; st.session_state.config=json.loads(json.dumps(m)); st.session_state.visual_resultado=res; st.session_state.visual_config=json.dumps(m,sort_keys=True)
        except ValueError as e: st.error(str(e))
    if 'visual_resultado' in st.session_state:
        res=st.session_state.visual_resultado; d=res['Réplicas']
        if st.session_state.visual_config!=json.dumps(m,sort_keys=True): st.warning('El modelo cambió; se muestran los resultados de la ejecución anterior.')
        a,b,c=st.columns(3); a.metric('Conformes',f"{d.Conformes.mean():.2f}"); b.metric('Pendientes',f"{d.Pendientes.mean():.2f}"); c.metric('Ciclo medio (min)',f"{d['Ciclo medio min'].mean():.2f}")
        st.bar_chart(res['Estaciones'].groupby('Estación')['Utilización %'].mean()); st.dataframe(estadisticas(d),hide_index=True)
        for k,v in res.items():
            with st.expander(k): st.dataframe(v.head(1000)); st.download_button('Exportar CSV',v.to_csv(index=False,sep=';',decimal=',').encode('utf-8-sig'),k+'.csv',key='visual'+k)
        if st.button('Preparar Excel del modelo'):
            b=io.BytesIO()
            with pd.ExcelWriter(b,engine='openpyxl') as w:
                for k,v in res.items(): v.to_excel(w,sheet_name=k,index=False)
                estadisticas(d).to_excel(w,sheet_name='Estadística',index=False)
                pd.DataFrame([{'Configuración':st.session_state.visual_config}]).to_excel(w,sheet_name='Parámetros',index=False)
            st.session_state.visual_excel=b.getvalue()
        if 'visual_excel' in st.session_state: st.download_button('Descargar Excel preparado (última preparación)',st.session_state.visual_excel,'LIVI_visual.xlsx')
