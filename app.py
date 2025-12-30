import streamlit as st
import json
import os
from datetime import datetime

# Configuración de la página
st.set_page_config(page_title="Sistema de Cobranzas Pro", layout="wide")

DATA_FILE = "data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return None
    return None

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def init_data():
    default = {
        "configuracion": {
            "nombreEmpresa": "Mi Empresa S.A.S",
            "ubicacion": "Ciudad",
            "telefono": "300-000-0000",
            "email": "contacto@empresa.com",
            "tasaInteres": 5,
            "diasGracia": 5,
            "moneda": "COP"
        },
        "clientes": [],
        "recordatorios": []
    }
    save_data(default)
    return default

def format_money(amount):
    try:
        return f"${int(amount):,}".replace(',', '.')
    except Exception:
        return str(amount)

data = load_data() or init_data()

st.title("Sistema de Cobranzas Pro")

menu = st.sidebar.selectbox("Navegación", ["Dashboard", "Clientes", "Pagos", "Recordatorios", "Reportes", "Configuración"])

config = data["configuracion"]
clientes = data["clientes"]
recordatorios = data["recordatorios"]

if menu == "Dashboard":
    st.header("Dashboard")
    total_por_cobrar = sum(max(0, c.get('totalDeuda',0) - c.get('totalPagado',0)) for c in clientes)
    total_recaudado = sum(c.get('totalPagado',0) for c in clientes)
    clientes_atrasados = sum(1 for c in clientes if c.get('estado') == 'atrasado')

    col1, col2, col3 = st.columns(3)
    col1.metric("Total por Cobrar", format_money(total_por_cobrar))
    col2.metric("Total Recaudado", format_money(total_recaudado))
    col3.metric("Clientes Atrasados", clientes_atrasados)

    st.subheader("Últimos clientes")
    st.table([{"Nombre": c.get('nombre'), "Deuda": format_money(c.get('totalDeuda',0)), "Pagado": format_money(c.get('totalPagado',0)), "Estado": c.get('estado', '')} for c in clientes[-10:][::-1]])

elif menu == "Clientes":
    st.header("Clientes")
    with st.expander("Agregar nuevo cliente"):
        nombre = st.text_input("Nombre")
        telefono = st.text_input("Teléfono")
        direccion = st.text_input("Dirección")
        email = st.text_input("Email")
        totalDeuda = st.number_input("Total Deuda", min_value=0.0, value=0.0, step=1000.0)
        if st.button("Crear cliente"):
            nuevo = {
                "id": int(datetime.utcnow().timestamp()*1000),
                "nombre": nombre,
                "telefono": telefono,
                "direccion": direccion,
                "email": email,
                "totalDeuda": float(totalDeuda),
                "totalPagado": 0.0,
                "fechaInicio": datetime.utcnow().strftime('%Y-%m-%d'),
                "ultimoPago": None,
                "estado": 'pendiente',
                "pagos": [],
                "productos": []
            }
            clientes.append(nuevo)
            save_data(data)
            st.success("Cliente creado")

    st.subheader("Lista de clientes")
    for c in clientes:
        cols = st.columns([3,1,1,1])
        cols[0].write(f"**{c.get('nombre')}**\n{c.get('telefono')} — {c.get('email')}")
        cols[1].write(format_money(c.get('totalDeuda',0)))
        cols[2].write(format_money(c.get('totalPagado',0)))
        if cols[3].button("Eliminar", key=f"del_{c['id']}"):
            clientes.remove(c)
            # limpiar recordatorios
            recordatorios[:] = [r for r in recordatorios if r.get('clienteId') != c['id']]
            save_data(data)
            st.experimental_rerun()

elif menu == "Pagos":
    st.header("Registrar Pago")
    if not clientes:
        st.info("No hay clientes. Agrega uno en la sección 'Clientes'.")
    else:
        client_map = {f"{c['id']} - {c['nombre']}": c['id'] for c in clientes}
        seleccion = st.selectbox("Seleccionar cliente", list(client_map.keys()))
        monto = st.number_input("Monto", min_value=0.0, step=1000.0)
        fecha = st.date_input("Fecha", value=datetime.utcnow().date())
        if st.button("Registrar pago"):
            cid = client_map[seleccion]
            cliente = next((x for x in clientes if x['id'] == cid), None)
            pago = {"id": int(datetime.utcnow().timestamp()*1000), "fecha": fecha.strftime('%Y-%m-%d'), "monto": float(monto)}
            cliente['pagos'].append(pago)
            cliente['totalPagado'] = cliente.get('totalPagado',0) + pago['monto']
            saldo = cliente.get('totalDeuda',0) - cliente['totalPagado']
            cliente['estado'] = 'al_dia' if saldo <= 0 else 'pendiente'
            cliente['ultimoPago'] = pago['fecha']
            save_data(data)
            st.success('Pago registrado')

    st.subheader("Historial de pagos (todos)")
    all_pagos = []
    for c in clientes:
        for p in c.get('pagos',[]):
            all_pagos.append({"cliente": c.get('nombre'), "fecha": p.get('fecha'), "monto": p.get('monto')})
    if all_pagos:
        st.table(sorted(all_pagos, key=lambda x: x['fecha'], reverse=True))
    else:
        st.write("Sin registros de pagos")

elif menu == "Recordatorios":
    st.header("Recordatorios")
    with st.form("nuevo_recordatorio"):
        st.write("Crear recordatorio")
        if clientes:
            opciones = {f"{c['id']} - {c['nombre']}": c['id'] for c in clientes}
            sel = st.selectbox("Cliente", list(opciones.keys()))
            fecha = st.date_input("Fecha")
            tipo = st.selectbox("Tipo", ["Pago Mensual", "Cita", "Llamada"]) 
            mensaje = st.text_area("Mensaje")
            submitted = st.form_submit_button("Agregar")
            if submitted:
                recordatorios.append({"id": int(datetime.utcnow().timestamp()*1000), "clienteId": opciones[sel], "fecha": fecha.strftime('%Y-%m-%d'), "tipo": tipo, "mensaje": mensaje, 'enviado': False})
                save_data(data)
                st.success("Recordatorio agregado")
        else:
            st.info("Agrega clientes primero")

    st.subheader("Próximos recordatorios")
    st.table([{"Cliente": next((c['nombre'] for c in clientes if c['id']==r['clienteId']), ''), "Fecha": r['fecha'], "Tipo": r['tipo'], "Mensaje": r['mensaje']} for r in recordatorios])

elif menu == "Reportes":
    st.header("Reportes simples")
    tipo = st.selectbox("Tipo de reporte", ["Clientes", "Pagos", "Cartera vencida"]) 
    if tipo == 'Clientes':
        st.table([{"Nombre": c['nombre'], "Deuda": format_money(c.get('totalDeuda',0)), "Pagado": format_money(c.get('totalPagado',0)), "Estado": c.get('estado')} for c in clientes])
    elif tipo == 'Pagos':
        pagos = []
        for c in clientes:
            for p in c.get('pagos',[]):
                pagos.append({"Cliente": c['nombre'], "Fecha": p['fecha'], "Monto": format_money(p['monto'])})
        st.table(sorted(pagos, key=lambda x: x['Fecha'], reverse=True))
    else:
        vencidos = [c for c in clientes if c.get('estado') == 'atrasado']
        st.table([{"Nombre": c['nombre'], "Saldo": format_money(c.get('totalDeuda',0)-c.get('totalPagado',0))} for c in vencidos])

    if st.button('Exportar datos (JSON)'):
        st.download_button('Descargar backup', data=json.dumps(data, ensure_ascii=False, indent=2), file_name=f'backup_cobranzas_{datetime.utcnow().date()}.json', mime='application/json')

    uploaded = st.file_uploader('Importar backup (JSON)')
    if uploaded is not None:
        try:
            imported = json.load(uploaded)
            if st.button('Reemplazar datos con importación'):
                data.clear(); data.update(imported)
                save_data(data)
                st.success('Datos reemplazados')
        except Exception as e:
            st.error('Archivo inválido')

elif menu == "Configuración":
    st.header("Configuración")
    with st.form('config_form'):
        nombreEmpresa = st.text_input('Nombre Empresa', value=config.get('nombreEmpresa'))
        ubicacion = st.text_input('Ubicación', value=config.get('ubicacion'))
        telefono = st.text_input('Teléfono', value=config.get('telefono'))
        email = st.text_input('Email', value=config.get('email'))
        tasaInteres = st.number_input('Tasa Interés (%)', value=float(config.get('tasaInteres')), step=0.1)
        diasGracia = st.number_input('Días de Gracia', value=int(config.get('diasGracia')), step=1)
        if st.form_submit_button('Guardar configuración'):
            config.update({'nombreEmpresa': nombreEmpresa, 'ubicacion': ubicacion, 'telefono': telefono, 'email': email, 'tasaInteres': tasaInteres, 'diasGracia': diasGracia})
            save_data(data)
            st.success('Configuración guardada')

    if st.button('Aplicar interés masivo'):
        tasa = float(config.get('tasaInteres', 0))
        for c in clientes:
            saldo = c.get('totalDeuda',0) - c.get('totalPagado',0)
            if saldo > 0 and c.get('estado') != 'al_dia':
                interes = saldo * (tasa/100)
                c['totalDeuda'] = c.get('totalDeuda',0) + interes
        save_data(data)
        st.success('Intereses aplicados')

st.sidebar.markdown('---')
st.sidebar.write(f"{config.get('nombreEmpresa')} — {config.get('telefono')}")
