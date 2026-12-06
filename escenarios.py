"""Comparación reproducible de alternativas de redes."""
import copy, json, io
import numpy as np
import pandas as pd
from scipy.stats import t
from motor_red import ejecutar, validar

METRICAS=['Llegadas','Salidas','Pendientes','Espera media min','Ciclo medio min','Salidas por hora']

def comparar(a,b):
    validar(a); validar(b)
    if any(a[k]!=b[k] for k in ('horizonte','replicas','semilla')): raise ValueError('Ambos escenarios deben compartir horizonte, réplicas y semilla')
    x=ejecutar(a); y=ejecutar(b)
    filas=[]
    for k in METRICAS:
        u=x['Réplicas'][k].to_numpy(float); v=y['Réplicas'][k].to_numpy(float)
        ok=np.isfinite(u)&np.isfinite(v); dif=v[ok]-u[ok]; n=len(dif)
        ma=float(np.mean(u[ok])) if n else np.nan; mb=float(np.mean(v[ok])) if n else np.nan
        delta=float(np.mean(dif)) if n else np.nan
        h=float(t.ppf(.975,n-1)*np.std(dif,ddof=1)/np.sqrt(n)) if n>1 else np.nan
        filas.append((k,n,ma,mb,delta,100*delta/ma if ma!=0 else np.nan,delta-h,delta+h))
    resumen=pd.DataFrame(filas,columns=['Indicador','Pares válidos','Base','Alternativa','Diferencia B-A','Cambio %','IC inferior 95 %','IC superior 95 %'])
    rep=pd.concat([x['Réplicas'].assign(Escenario='Base'),y['Réplicas'].assign(Escenario='Alternativa')],ignore_index=True)
    est=pd.concat([x['Estaciones'].assign(Escenario='Base'),y['Estaciones'].assign(Escenario='Alternativa')],ignore_index=True)
    return {'Comparación':resumen,'Réplicas':rep,'Estaciones':est}

def mostrar():
    import streamlit as st
    from motor_red import ejemplo
    from modelador import editar_dist
    st.header('Comparación de escenarios')
    st.caption('Evalúe cambios de capacidad y distribuciones manteniendo el horizonte, las réplicas y la semilla.')
    if 'esc_base' not in st.session_state: st.session_state.esc_base=ejemplo(); st.session_state.esc_rev=0
    def cargar(m):
        validar(m); st.session_state.esc_base=copy.deepcopy(m); st.session_state.esc_rev+=1; st.session_state.pop('esc_resultado',None)
    a,b=st.columns(2)
    if a.button('Usar red actual',disabled='red' not in st.session_state):
        try: cargar(st.session_state.red); st.rerun()
        except (ValueError,KeyError,TypeError) as e: st.error(str(e))
    f=b.file_uploader('Importar escenario base JSON',type=['json'])
    if f and b.button('Cargar archivo base'):
        try: cargar(json.loads(f.getvalue())); st.rerun()
        except (ValueError,KeyError,TypeError) as e: st.error(str(e))
    base=copy.deepcopy(st.session_state.esc_base); rev=str(st.session_state.esc_rev)
    st.write('**Base:**',base.get('nombre','Red'))
    st.caption(f"Horizonte: {base['horizonte']} min · Réplicas: {base['replicas']} · Semilla: {base['semilla']}")
    alternativa=copy.deepcopy(base)
    candidatos=[n for n in alternativa['nodos'] if n['tipo'] in ('Generador','Proceso','Almacén')]
    seleccion=st.multiselect('Componentes a modificar',[n['id'] for n in candidatos],format_func=lambda i:next(n['nombre'] for n in candidatos if n['id']==i),key='esc_sel'+rev)
    for n in candidatos:
        if n['id'] not in seleccion: continue
        with st.expander(n['nombre'],expanded=True):
            k='esc'+rev+n['id']
            if n['tipo'] in ('Proceso','Almacén'): n['capacidad']=st.number_input('Capacidad en paquetes',1,100,n['capacidad'],key=k+'cap')
            n['tiempo']=editar_dist(n['tiempo'],k)
    alternativa['nombre']=base.get('nombre','Red')+' - alternativa'
    st.download_button('Guardar alternativa JSON',json.dumps(alternativa,ensure_ascii=False,indent=2),'alternativa_livi.json')
    firma=json.dumps([base,alternativa],sort_keys=True,ensure_ascii=False)
    if st.button('Comparar escenarios',type='primary'):
        try:
            with st.spinner('Ejecutando ambas alternativas...'): resultado=comparar(base,alternativa)
            st.session_state.esc_resultado=resultado; st.session_state.esc_firma=firma
        except (ValueError,KeyError,TypeError) as e: st.error(str(e))
    if 'esc_resultado' in st.session_state:
        res=st.session_state.esc_resultado
        if st.session_state.esc_firma!=firma: st.warning('Los parámetros cambiaron; resultados de la última comparación.')
        st.dataframe(res['Comparación'],hide_index=True)
        d=res['Comparación'].set_index('Indicador')
        st.bar_chart(d.loc[['Salidas','Pendientes'],['Base','Alternativa']])
        st.bar_chart(d.loc[['Espera media min','Ciclo medio min'],['Base','Alternativa']])
        if not res['Estaciones'].empty:
            st.dataframe(res['Estaciones'].groupby(['Escenario','Estación'],as_index=False)[['Utilización %','Cola media']].mean(),hide_index=True)
        st.caption('IC t pareado de las diferencias por réplica, sobre pares válidos. Semillas iguales no garantizan números aleatorios comunes por actividad; no se presupone reducción de varianza.')
        b=io.BytesIO()
        with pd.ExcelWriter(b,engine='openpyxl') as w:
            for k,v in res.items(): v.to_excel(w,sheet_name=k,index=False)
            pd.DataFrame([{'Modelos':st.session_state.esc_firma}]).to_excel(w,sheet_name='Parámetros',index=False)
        st.download_button('Exportar comparación Excel',b.getvalue(),'LIVI_escenarios.xlsx')
