import io, json
import numpy as np
import pandas as pd
import streamlit as st
from motor import Distribucion, Estacion, simular, estadisticas
st.set_page_config(page_title='LIVI 3D | Ingeniería Industrial',layout='wide')
st.title('LIVI 3D · Laboratorio de Ingeniería Virtual Industrial')
st.caption('v0.3.5 | Simulación, estadística y ciencia de datos | Español')
mod=st.sidebar.radio('Módulos',['Inicio','Comparación de escenarios','Modelador de redes','Modelador visual','Simulación discreta','Estadística','Regresión lineal','Monte Carlo','Integración 3D'])
def dist(label,key,default):
    tipo=st.selectbox(label,['Constante','Exponencial','Uniforme','Triangular','Normal truncada'],index=1,key=key+'tipo')
    if tipo in ['Constante','Exponencial']: return Distribucion(tipo,st.number_input('Valor / media (min)',min_value=.01,value=float(default),key=key+'a'))
    if tipo=='Normal truncada': return Distribucion(tipo,st.number_input('Media original',min_value=.01,value=float(default),key=key+'a'),st.number_input('Desviación original',min_value=.01,value=1.,key=key+'b'))
    a=st.number_input('Mínimo',min_value=.01,value=float(default)*.5,key=key+'a'); b=st.number_input('Moda' if tipo=='Triangular' else 'Máximo',min_value=.01,value=float(default) if tipo=='Triangular' else float(default)*1.5,key=key+'b'); c=st.number_input('Máximo',min_value=.01,value=float(default)*1.5,key=key+'c') if tipo=='Triangular' else 0
    return Distribucion(tipo,a,b,c)
def descargar(df,nombre): st.download_button('Descargar CSV · '+nombre,df.to_csv(index=False,sep=';',decimal=',').encode('utf-8-sig'),nombre+'.csv','text/csv',key='dl'+nombre)
def datos(key):
    disponibles=dict(st.session_state.get('resultado',{})); disponibles.update({'Monte Carlo':st.session_state.mc} if st.session_state.get('mc_compartido',False) and 'mc' in st.session_state else {}); opciones=['Archivo externo']+list(disponibles.keys()); fuente=st.radio('Origen de datos',opciones,key=key+'fuente')
    if fuente!='Archivo externo': return disponibles[fuente]
    f=st.file_uploader('CSV o Excel',type=['csv','xlsx'],key=key+'archivo')
    if f:
        try:
            if f.name.endswith('.xlsx'): return pd.read_excel(f)
            sep=st.selectbox('Separador CSV',[';',',','\t'],key=key+'sep'); decimal=st.selectbox('Separador decimal',[',','.'],key=key+'dec'); return pd.read_csv(f,sep=sep,decimal=decimal)
        except Exception as e: st.error(str(e))
if mod=='Inicio':
    st.markdown('''### Plataforma modular de ingeniería industrial
Cada módulo opera de forma independiente. Simule procesos, genere registros de eventos, analice los datos o importe sus propias bases.

**Versión 0.3.5:** almacenamiento temporal, contadores, comparación de escenarios; decisiones por atributos y registros personalizados; agrupación, separación, sincronización FIFO y asignación de atributos; reproducción animada de eventos; lienzo interactivo con arrastre y conexiones; redes con múltiples fuentes, rutas probabilísticas y retornos; editor visual serial, guardado y apertura JSON, capacidad nominal; además, flujo serial FIFO, recursos paralelos por estación, reproceso hacia la primera estación, réplicas, intervalos de confianza, estadística descriptiva, regresión y Monte Carlo.

**Pendiente:** animación de lotes, integración física con Open Industry Project, optimización y persistencia de proyectos.''')
elif mod=='Comparación de escenarios':
    from escenarios import mostrar
    mostrar()
elif mod=='Modelador de redes':
    from editor_red import mostrar
    mostrar()
elif mod=='Modelador visual':
    from modelador import mostrar
    mostrar()
elif mod=='Simulación discreta':
    st.header('Configuración del modelo'); n=st.slider('Número de estaciones en serie',1,6,3)
    with st.expander('Llegadas',expanded=True): llegada=dist('Distribución entre llegadas','lleg',8)
    estaciones=[]
    for j in range(n):
        with st.expander(f'Estación {j+1}',expanded=j==0):
            nombre=st.text_input('Nombre',f'Estación {j+1}',key=f'n{j}'); cap=st.number_input('Recursos paralelos',1,100,2,key=f'cap{j}'); tiempo=dist('Distribución de procesamiento',f'd{j}',10); estaciones.append(Estacion(nombre,cap,tiempo))
    st.write('**Flujo:** Llegadas → '+' → '.join(s.nombre for s in estaciones)+' → Inspección → Salida / Reproceso')
    c=st.columns(3); H=c[0].number_input('Horizonte (min)',1,10000,480); R=c[1].number_input('Réplicas',2,100,10); seed=c[2].number_input('Semilla',0,2147483647,12345); p=st.number_input('Probabilidad de no conformidad (%)',0.,100.,5.,step=.1)/100; maxr=st.slider('Máximo de reprocesos por entidad',0,5,1); conf=st.selectbox('Confianza',[.90,.95,.99],index=1)
    if st.button('Ejecutar simulación',type='primary'):
        try:
            with st.spinner('Ejecutando modelo...'): resultado=simular(llegada,estaciones,H,R,seed,p,maxr)
            st.session_state.resultado=resultado; st.session_state.serial_resultado=resultado; st.session_state.serial_excel=None; st.session_state.serial_config={'horizonte':H,'replicas':R,'semilla':seed,'llegadas':vars(llegada),'estaciones':[{'nombre':s.nombre,'capacidad':s.capacidad,'tiempo':vars(s.tiempo)} for s in estaciones],'probabilidad_no_conformidad':p,'max_reprocesos':maxr}
        except ValueError as e: st.error(str(e))
    if 'serial_resultado' in st.session_state:
        res=st.session_state.serial_resultado; d=res['Réplicas']; st.caption('Última ejecución guardada en esta sesión. Si modifica parámetros, vuelva a ejecutar.'); st.json(st.session_state.serial_config,expanded=False)
        c=st.columns(4)
        for cc,col in zip(c,['Llegadas','Conformes','Pendientes','Reprocesos']): cc.metric(col,f'{d[col].mean():.2f}')
        st.bar_chart(d.set_index('Réplica')[['Conformes','Rechazados','Pendientes']]); st.dataframe(estadisticas(d,conf)); st.bar_chart(res['Estaciones'].groupby('Estación')['Utilización %'].mean())
        for k,v in res.items():
            with st.expander(k): st.dataframe(v.head(1000)); descargar(v,k)
        if st.button('Preparar archivo Excel'):
            b=io.BytesIO()
            with pd.ExcelWriter(b,engine='openpyxl') as w:
                for k,v in res.items():
                    if len(v)<=1048575: v.to_excel(w,sheet_name=k,index=False)
                estadisticas(d,conf).to_excel(w,sheet_name='Estadística',index=False); pd.DataFrame([{'Configuración':json.dumps(st.session_state.serial_config,ensure_ascii=False)}]).to_excel(w,sheet_name='Parámetros',index=False)
            st.download_button('Exportar resultados a Excel',b.getvalue(),'LIVI_resultados.xlsx')
        st.caption('Sistema inicialmente vacío; no hay calentamiento. Espera y ciclo de entidades finalizadas.')
elif mod=='Estadística':
    st.header('Estadística independiente'); df=datos('est')
    if df is not None:
        st.dataframe(df.head(100)); num=df.select_dtypes(include='number'); conf=st.selectbox('Confianza',[.90,.95,.99],index=1)
        if len(num.columns):
            st.dataframe(num.describe()); r=estadisticas(num,conf); st.dataframe(r); descargar(r,'estadistica'); col=st.selectbox('Variable',list(num.columns)); x=num[col].replace([np.inf,-np.inf],np.nan).dropna()
            if len(x):
                counts,edges=np.histogram(x,bins=15); st.bar_chart(pd.DataFrame({'Frecuencia':counts},index=[f'{v:.2f}' for v in edges[:-1]]))
            st.caption('IC t para la media: requiere observaciones independientes; en simulación usar la tabla de réplicas.')
        else: st.warning('No hay columnas numéricas.')
elif mod=='Regresión lineal':
    st.header('Regresión lineal múltiple'); df=datos('reg')
    if df is not None:
        import statsmodels.api as sm
        cols=list(df.select_dtypes(include='number').columns)
        if len(cols)<2: st.warning('Se requieren dos variables numéricas.')
        else:
            y=st.selectbox('Variable dependiente Y',cols); xs=st.multiselect('Predictores X',[c for c in cols if c!=y]); conf=st.selectbox('Confianza',[.90,.95,.99],index=1)
            if xs:
                d=df[[y]+xs].replace([np.inf,-np.inf],np.nan).dropna(); X=sm.add_constant(d[xs],has_constant='add')
                if len(d)<=len(xs)+1 or np.linalg.matrix_rank(X)<X.shape[1]: st.warning('Datos insuficientes o predictores colineales.')
                else:
                    m=sm.OLS(d[y],X).fit(); st.metric('R²',f'{m.rsquared:.4f}'); st.metric('R² ajustado',f'{m.rsquared_adj:.4f}'); ci=m.conf_int(alpha=1-conf); co=pd.DataFrame({'Coeficiente':m.params,'Error estándar':m.bse,'p-valor':m.pvalues,'IC inferior':ci[0],'IC superior':ci[1]}); st.dataframe(co); st.scatter_chart(pd.DataFrame({'Real':d[y],'Estimado':m.fittedvalues}),x='Real',y='Estimado'); descargar(co.reset_index(),'coeficientes'); st.caption('Ajuste dentro de muestra, no validación predictiva ni evidencia causal.')
elif mod=='Monte Carlo':
    st.header('Monte Carlo · costo total'); st.write('Modelo independiente: cantidad × costo unitario, variables triangulares independientes.')
    q=st.columns(3); qa=q[0].number_input('Cantidad mínima',0.,value=80.); qb=q[1].number_input('Cantidad moda',0.,value=100.); qc=q[2].number_input('Cantidad máxima',0.,value=120.); q=st.columns(3); ca=q[0].number_input('Costo mínimo',0.,value=8.); cb=q[1].number_input('Costo moda',0.,value=10.); cc=q[2].number_input('Costo máximo',0.,value=14.); N=st.number_input('Iteraciones',100,100000,10000); seed=st.number_input('Semilla',0,2147483647,42)
    if st.button('Simular costos'):
        if not (qa<=qb<=qc and qa<qc and ca<=cb<=cc and ca<cc): st.error('Verifique mínimo ≤ moda ≤ máximo y rango positivo.')
        else:
            rng=np.random.default_rng(seed); x=rng.triangular(qa,qb,qc,N); y=rng.triangular(ca,cb,cc,N); st.session_state.mc=pd.DataFrame({'Cantidad':x,'Costo unitario':y,'Costo total':x*y})
    if 'mc' in st.session_state:
        d=st.session_state.mc; st.caption('Última ejecución. Cantidad continua, no redondeada.'); st.dataframe(d.describe(percentiles=[.05,.5,.95])); st.dataframe(estadisticas(d)); descargar(d,'monte_carlo')
        if st.button('Compartir datos con otros módulos'): st.session_state.mc_compartido=True; st.success('Disponible en Estadística y Regresión.')
else:
    st.header('Integración 3D · fase futura'); st.markdown('La conexión con Open Industry Project todavía no está implementada. El motor discreto es independiente. La integración deberá mapear eventos, entidades y tiempos al entorno físico y validar la sincronización.'); st.link_button('Repositorio Open Industry Project','https://github.com/Open-Industry-Project/Open-Industry-Project')
