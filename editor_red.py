"""Interfaz de edición de redes y experimentación."""
import json, io, uuid
import pandas as pd
import streamlit as st
from motor_red import ejemplo, validar, ejecutar, TIPOS
from motor import estadisticas, Distribucion
from modelador import editar_dist

def diagrama(m):
    ids={n['id']:f'n{i}' for i,n in enumerate(m['nodos'])}
    colores={'Generador':'#d9eee1','Proceso':'#dceaf5','Decisión':'#fff0ce','Salida':'#d9eee1'}
    lineas=['digraph G {','rankdir=LR; graph [bgcolor="transparent"]; node [style="filled,rounded",fontname="Arial"];']
    for n in m['nodos']:
        etiqueta=json.dumps(n['nombre']+'\\n'+n['tipo'],ensure_ascii=False)
        forma='diamond' if n['tipo']=='Decisión' else 'box'
        lineas.append(f"{ids[n['id']]} [label={etiqueta},shape={forma},fillcolor=\"{colores.get(n['tipo'],'#e8dff4')}\"];")
    for e in m['aristas']:
        if e['origen'] in ids and e['destino'] in ids:
            lineas.append(f"{ids[e['origen']]} -> {ids[e['destino']]} [label=\"{float(e['peso']):g}\"];")
    return '\n'.join(lineas+['}'])

def mostrar():
    st.header('Modelador de redes industriales')
    st.caption('v0.3.5 · almacenamiento temporal y contadores')
    if 'red' not in st.session_state: st.session_state.red=ejemplo(); st.session_state.red_rev=0
    def guardar(m):
        st.session_state.red=m; st.session_state.red_rev+=1
    m=st.session_state.red; rev=str(st.session_state.red_rev)
    a,b,c=st.columns(3)
    if a.button('Ejemplo: tres líneas'): guardar(ejemplo()); st.rerun()
    b.download_button('Guardar red JSON',json.dumps(m,ensure_ascii=False,indent=2),'red_livi.json','application/json')
    f=c.file_uploader('Abrir red JSON',type=['json'],key='red_upload')
    if f and c.button('Importar red'):
        try:
            nuevo=json.loads(f.getvalue()); validar(nuevo); guardar(nuevo); st.rerun()
        except (ValueError,KeyError,TypeError,OverflowError,AttributeError) as e: st.error(str(e))
    st.subheader('Lienzo interactivo')
    st.caption('Mueva los nodos o conecte origen y destino con el ratón. Pulse Aplicar al modelo antes de simular.')
    from pathlib import Path
    import math
    import streamlit.components.v1 as components
    lienzo=components.declare_component('livi_lienzo',path=str(Path(__file__).parent/'lienzo'))
    valor=lienzo(nodes=m['nodos'],edges=m['aristas'],positions=m.get('posiciones',{}),revision=rev,key='livi_lienzo_'+rev,default=None)
    if isinstance(valor,dict) and valor.get('revision')==rev:
        try:
            ids={n['id'] for n in m['nodos']}
            posiciones=valor['positions']; aristas=valor['edges']
            if set(posiciones)!=ids or len(aristas)>200: raise ValueError('Cambios fuera de rango')
            for p in posiciones.values():
                if not all(isinstance(p[k],(int,float)) and math.isfinite(p[k]) for k in ('x','y')): raise ValueError('Posición inválida')
            vistos=set()
            for e in aristas:
                par=(e['origen'],e['destino'])
                if par[0] not in ids or par[1] not in ids or par[0]==par[1] or par in vistos or not 0<e['peso']<=100000: raise ValueError('Conexión inválida')
                vistos.add(par)
            m['posiciones']=posiciones; m['aristas']=aristas; guardar(m); st.rerun()
        except (ValueError,KeyError,TypeError) as e: st.error(str(e))
    with st.expander('Vista automática del flujo'):
        st.graphviz_chart(diagrama(m))
    st.caption('Las etiquetas de las conexiones representan pesos relativos, no porcentajes necesariamente.')
    tab1,tab2,tab3=st.tabs(['Componentes','Conexiones','Experimento'])
    with tab1:
        a,b=st.columns([1,2])
        with a:
            t=st.selectbox('Tipo de nuevo componente',TIPOS,key='red_tipo')
            if st.button('Añadir componente',disabled=len(m['nodos'])>=40):
                ident=uuid.uuid4().hex[:10]; n={'id':ident,'nombre':t+' '+ident[:5],'tipo':t}
                if t in ('Generador','Proceso','Almacén'): n['tiempo']=dict(tipo='Constante',a=5,b=0,c=0)
                if t in ('Proceso','Almacén'): n['capacidad']=1
                if t=='Agrupación': n['tamano']=2
                if t=='Asignación': n.update(atributo='Tipo',valor='Producto')
                if t=='Registro': n.update(indicador='Unidades',medida='Conteo',atributo='')
                m['nodos'].append(n); guardar(m); st.rerun()
            ids=[n['id'] for n in m['nodos']]; nombres={n['id']:n['nombre'] for n in m['nodos']}
            ident=st.selectbox('Seleccionar componente',ids,format_func=lambda i:nombres[i],key='red_sel'+rev)
            if st.button('Eliminar componente',disabled=len(ids)<=2):
                m.get('posiciones',{}).pop(ident,None); m['nodos']=[n for n in m['nodos'] if n['id']!=ident]; m['aristas']=[e for e in m['aristas'] if ident not in (e['origen'],e['destino'])]; guardar(m); st.rerun()
        with b:
            n=next(n for n in m['nodos'] if n['id']==ident); k='red_prop'+rev+ident
            nombre=st.text_input('Nombre',n['nombre'],key=k+'n')
            st.write('Tipo:',n['tipo'])
            cap=st.number_input('Capacidad en paquetes' if n['tipo']=='Almacén' else 'Recursos paralelos',1,100,n['capacidad'],key=k+'cap') if n['tipo'] in ('Proceso','Almacén') else None
            if n['tipo']=='Almacén': st.info('La distribución define el tiempo de permanencia. Si no hay espacio, los paquetes esperan en una cola externa FIFO, sin bloquear la estación anterior.')
            d=editar_dist(n['tiempo'],k) if n['tipo'] in ('Generador','Proceso','Almacén') else None
            tamano=st.number_input('Cantidad de paquetes por lote',2,100,n.get('tamano',2),key=k+'lote') if n['tipo']=='Agrupación' else None
            atributo=valor_atributo=operacion=None
            if n['tipo']=='Asignación':
                operaciones=['Fijar','Incrementar']
                operacion=st.selectbox('Operación',operaciones,index=operaciones.index(n.get('operacion','Fijar')),key=k+'operacion')
                atributo=st.text_input('Nombre del atributo',n.get('atributo','Tipo'),max_chars=80,key=k+'atr')
                valor_atributo=st.text_input('Valor (texto o JSON escalar)',json.dumps(n.get('valor','Producto'),ensure_ascii=False),key=k+'val')
            modo=operador=verdadero=falso=indicador=medida=None
            if n['tipo']=='Decisión':
                modos=['Probabilidad','Atributo']
                modo=st.selectbox('Regla de decisión',modos,index=modos.index(n.get('modo','Probabilidad')),key=k+'modo')
                if modo=='Atributo':
                    atributo=st.text_input('Atributo a evaluar',n.get('atributo','Prioridad'),key=k+'da')
                    ops=['==','!=','>','>=','<','<=']
                    operador=st.selectbox('Operador',ops,index=ops.index(n.get('operador','==')),key=k+'op')
                    valor_atributo=st.text_input('Valor de comparación (JSON escalar o texto)',json.dumps(n.get('valor',1),ensure_ascii=False),key=k+'dv')
                    destinos=[x['destino'] for x in m['aristas'] if x['origen']==ident]
                    if len(destinos)==2:
                        etiquetas={x['id']:x['nombre'] for x in m['nodos']}
                        verdadero=st.selectbox('Destino si cumple',destinos,index=destinos.index(n['verdadero']) if n.get('verdadero') in destinos else 0,format_func=lambda i:etiquetas[i],key=k+'true')
                        falso=next(x for x in destinos if x!=verdadero)
                        st.caption('Destino si no cumple: '+etiquetas[falso])
                    else: st.warning('Cree exactamente dos conexiones salientes antes de guardar esta regla.')
            if n['tipo']=='Registro':
                indicador=st.text_input('Nombre del indicador',n.get('indicador','Unidades'),max_chars=80,key=k+'ind')
                medidas=['Conteo','Ciclo acumulado','Espera acumulada','Atributo numérico']
                medida=st.selectbox('Medida',medidas,index=medidas.index(n.get('medida','Conteo')),key=k+'med')
                if medida=='Atributo numérico': atributo=st.text_input('Atributo numérico',n.get('atributo','Costo'),key=k+'ra')
            if n['tipo']=='Separación': st.info('Libera todas las unidades originales del paquete como entidades individuales.')
            if n['tipo']=='Sincronización': st.info('Espera un paquete FIFO por cada conexión entrante y los combina. No duplica unidades.')
            if st.button('Aplicar propiedades',key='red_aplicar'):
                try:
                    if not nombre.strip() or any(x['id']!=ident and x['nombre']==nombre for x in m['nodos']): raise ValueError('Nombre vacío o duplicado')
                    if d is not None: Distribucion(**d).validar()
                    if atributo is not None and n['tipo']!='Registro':
                        if not atributo.strip(): raise ValueError('Atributo vacío')
                        try: valor=json.loads(valor_atributo)
                        except ValueError: valor=valor_atributo
                        if not isinstance(valor,(str,int,float,bool)) or (isinstance(valor,float) and not math.isfinite(valor)): raise ValueError('Valor escalar inválido')
                        if modo=='Atributo' and verdadero is None: raise ValueError('Configure dos rutas primero')
                        if operacion=='Incrementar' and type(valor) not in (int,float): raise ValueError('El incremento debe ser numérico')
                        n.update(atributo=atributo,valor=valor)
                        if operacion is not None: n['operacion']=operacion
                    if modo is not None:
                        n.update(modo=modo)
                        if modo=='Atributo': n.update(operador=operador,verdadero=verdadero,falso=falso)
                    if indicador is not None:
                        if not indicador.strip() or (medida=='Atributo numérico' and not atributo.strip()): raise ValueError('Indicador o atributo vacío')
                        n.update(indicador=indicador,medida=medida,atributo=atributo or '')
                    if tamano is not None: n['tamano']=tamano
                    n['nombre']=nombre
                    if d is not None: n['tiempo']=d
                    if cap is not None: n['capacidad']=cap
                    guardar(m); st.rerun()
                except ValueError as e: st.error(str(e))
    with tab2:
        ids=[n['id'] for n in m['nodos']]; nombres={n['id']:n['nombre'] for n in m['nodos']}
        a,b,c=st.columns(3); origen=a.selectbox('Origen',ids,format_func=lambda i:nombres[i],key='red_or'+rev); destino=b.selectbox('Destino',[i for i in ids if i!=origen],format_func=lambda i:nombres[i],key='red_de'+rev+origen); peso=c.number_input('Peso relativo',.01,100000.,1.,key='red_peso')
        if st.button('Crear o actualizar conexión'):
            if len(m['aristas'])>=200 and not any(e['origen']==origen and e['destino']==destino for e in m['aristas']): st.error('Límite de conexiones')
            else:
                m['aristas']=[e for e in m['aristas'] if (e['origen'],e['destino'])!=(origen,destino)]+[dict(origen=origen,destino=destino,peso=peso)]; guardar(m); st.rerun()
        if m['aristas']:
            st.dataframe(pd.DataFrame([{'Origen':nombres[e['origen']],'Destino':nombres[e['destino']],'Peso':e['peso'],'Regla': ('Cumple' if e['destino']==next(n for n in m['nodos'] if n['id']==e['origen']).get('verdadero') else 'No cumple') if next(n for n in m['nodos'] if n['id']==e['origen']).get('modo')=='Atributo' else f"{100*e['peso']/sum(x['peso'] for x in m['aristas'] if x['origen']==e['origen']):.2f}%"} for e in m['aristas']]),hide_index=True)
            j=st.selectbox('Conexión a eliminar',range(len(m['aristas'])),format_func=lambda i:nombres[m['aristas'][i]['origen']]+' → '+nombres[m['aristas'][i]['destino']],key='red_del'+rev)
            if st.button('Eliminar conexión'): m['aristas'].pop(j); guardar(m); st.rerun()
    with tab3:
        with st.form('red_general'+rev):
            nombre=st.text_input('Nombre del modelo',m.get('nombre','Red industrial')); a,b,c=st.columns(3)
            H=a.number_input('Horizonte (min)',1,10000,m['horizonte']); R=b.number_input('Réplicas',2,100,m['replicas']); S=c.number_input('Semilla',0,2147483647,m['semilla'])
            if st.form_submit_button('Guardar experimento'): m.update(nombre=nombre,horizonte=H,replicas=R,semilla=S); guardar(m); st.rerun()
        try: validar(m); valido=True; st.success('Red válida para ejecutar.')
        except (ValueError,KeyError,TypeError) as e: valido=False; st.warning(str(e))
        if st.button('Ejecutar red',type='primary',disabled=not valido):
            try:
                with st.spinner('Simulando red...'): res=ejecutar(m)
                st.session_state.red_resultado=res; st.session_state.red_config=json.dumps(m,ensure_ascii=False,sort_keys=True); st.session_state.resultado=res; st.session_state.config=json.loads(st.session_state.red_config); st.session_state.pop('red_excel',None)
            except ValueError as e: st.error(str(e))
    if 'red_resultado' in st.session_state:
        res=st.session_state.red_resultado; d=res['Réplicas']; st.subheader('Resultados de la red')
        if st.session_state.red_config!=json.dumps(m,ensure_ascii=False,sort_keys=True): st.warning('Resultados del modelo anterior. Ejecute nuevamente para actualizarlos.')
        a,b,c=st.columns(3); a.metric('Llegadas',f"{d.Llegadas.mean():.2f}"); b.metric('Salidas',f"{d.Salidas.mean():.2f}"); c.metric('Pendientes',f"{d.Pendientes.mean():.2f}")
        st.bar_chart(d.set_index('Réplica')[['Salidas','Pendientes']]); st.dataframe(estadisticas(d),hide_index=True)
        if not res['Estaciones'].empty:
            st.bar_chart(res['Estaciones'].groupby('Estación')['Utilización %'].mean())
            ranking=res['Estaciones'].groupby('Estación',as_index=False).agg(Utilizacion=('Utilización %','mean'),Cola=('Cola media','mean'),Pico=('Cola máxima','mean')).sort_values(['Cola','Utilizacion'],ascending=False)
            st.subheader('Diagnóstico de congestión')
            st.dataframe(ranking,hide_index=True)
            st.caption('Ordenado por cola media y utilización. Es una señal de congestión, no una prueba causal de cuello de botella.')
        with st.expander('Reproducción animada de la simulación',expanded=True):
            st.caption('Visualización del registro de eventos de una réplica real; no altera los resultados.')
            configuracion=json.loads(st.session_state.red_config)
            replica=st.selectbox('Réplica a reproducir',d['Réplica'].tolist(),key='replica_animacion')
            registro=res['Eventos'].loc[res['Eventos']['Réplica']==replica,['Tiempo min','Entidad','Nodo','Evento']]
            if any(n['tipo'] in ('Agrupación','Separación','Sincronización','Almacén') for n in configuracion['nodos']):
                st.info('La reproducción de recursos para modelos con lotes o almacenes requiere una adaptación adicional. Consulte los eventos y la tabla Lotes.')
            elif len(registro)>40000:
                st.warning('Esta réplica supera el límite de 40.000 eventos para la reproducción web. Reduzca el horizonte.')
            else:
                import hashlib
                identificador=hashlib.sha256((st.session_state.red_config+str(replica)).encode()).hexdigest()
                reproductor=components.declare_component('livi_reproductor',path=str(Path(__file__).parent/'reproductor'))
                reproductor(model=configuracion,events=registro.values.tolist(),revision=identificador,key='reproductor_'+identificador,default=None)
                st.caption('Verde: recurso ocupado; naranja: cola; azul: estación libre. Los puntos representan hasta 8 ocupados y 12 en espera; los contadores muestran los totales.')
        if 'Registros' in res and not res['Registros'].empty:
            st.subheader('Indicadores personalizados')
            reg=res['Registros']
            resumen=reg.groupby(['Réplica','Nodo','Indicador','Medida'],dropna=False)['Valor'].agg(Observaciones='size',Validas='count',Media='mean',Total=lambda x:x.sum(min_count=1)).reset_index()
            st.dataframe(resumen,hide_index=True)
            st.caption('Cada visita registra una observación por unidad original; los valores ausentes no se imputan. El total de conteos incluye visitas repetidas.')
        for k,v in res.items():
            with st.expander(k): st.dataframe(v.head(1000)); st.download_button('Exportar CSV',v.to_csv(index=False,sep=';',decimal=',').encode('utf-8-sig'),k+'.csv',key='red_csv'+k)
        if st.button('Preparar Excel de la red'):
            b=io.BytesIO()
            with pd.ExcelWriter(b,engine='openpyxl') as w:
                for k,v in res.items(): v.to_excel(w,sheet_name=k,index=False)
                estadisticas(d).to_excel(w,sheet_name='Estadística',index=False)
                pd.DataFrame([{'Configuración':st.session_state.red_config}]).to_excel(w,sheet_name='Parámetros',index=False)
            st.session_state.red_excel=b.getvalue()
        if 'red_excel' in st.session_state: st.download_button('Descargar Excel',st.session_state.red_excel,'LIVI_red.xlsx')
        st.caption('Sistema vacío al inicio. Llegadas y salidas cuentan unidades originales; utilización, inicios y colas de procesos cuentan paquetes. Espera y ciclo corresponden a unidades terminadas. Los retornos probabilísticos no tienen máximo individual.')
