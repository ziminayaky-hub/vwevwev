import csv
from datetime import date, datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pymysql
import Conexion
import Componentes


def _calcular_edad(fnac, referencia=None):
    if fnac is None:
        return "-"
    ref = referencia or date.today()
    return max(0, ref.year - fnac.year - ((ref.month, ref.day) < (fnac.month, fnac.day)))


def _obtener_datos_reporte(tipo, pasos_markov=5, filtro_estado="Todos"):
    """Obtiene encabezados, filas y nombre base para previsualizar y exportar reportes CSV."""
    tipo_norm = (tipo or "").strip().lower()

    if tipo_norm in ("matematicas", "análisis matemático (m₁, c y markov)", "analisis matematico"):
        import Matematicas

        est = Matematicas.obtener_estadisticas_bd(pasos_markov)
        encabezados = ["SECCION", "CONCEPTO", "VALORES / DETALLE"]
        filas = [
            ["RESUMEN", "Participantes activos", est.get("activos", est["ocu_total"])],
            ["RESUMEN", "Hogares activos", est.get("hogares_activos", len(est["hogares"]))],
            ["RESUMEN", "Egresos registrados", est.get("egresos", 0)],
            ["RESUMEN", "Total cupos (1^T * C)", est["cap_total"]],
            ["RESUMEN", "Ocupados totales", est["ocu_total"]],
            ["RESUMEN", "Cupos libres (D)", est["disp_total"]],
            ["RESUMEN", "Porcentaje ocupacion (%)", f"{est['porc_ocupacion']:.2f}%"],
            ["RESUMEN", "Porcentaje disponible (%)", f"{est['porc_disponible']:.2f}%"],
        ]

        for idx, (num, nom, cap, ocu, disp) in enumerate(est["hogares"]):
            fila_m1 = est["m1"][idx] if idx < len(est["m1"]) else [0, 0, 0]
            filas.append([
                "MATRIZ M1 (EDADES)",
                f"{num} - {nom}",
                f"0-5: {fila_m1[0]} | 6-11: {fila_m1[1]} | 12-17: {fila_m1[2]} | Total: {sum(fila_m1)}",
            ])
        tr = est["totales_rango"]
        filas.append([
            "MATRIZ M1 (EDADES)",
            "TOTAL (1^T * M1)",
            f"0-5: {tr[0]} | 6-11: {tr[1]} | 12-17: {tr[2]} | Total: {sum(tr)}",
        ])

        for num, nom, cap, ocu, disp in est["hogares"]:
            pct = (ocu / cap * 100.0) if cap > 0 else 0.0
            filas.append([
                "MATRIZ C (CUPOS)",
                f"{num} - {nom}",
                f"Capacidad: {cap} | Ocupados: {ocu} | Libres (D): {disp} | Ocupacion: {pct:.1f}%",
            ])

        estados = est["markov_estados"]
        for i, estado in enumerate(estados):
            probs = " | ".join(f"{estados[j]}: {est['markov_T'][i][j]:.4f}" for j in range(len(estados)))
            filas.append(["MARKOV T", estado, probs])

        for i, estado in enumerate(estados):
            filas.append([
                f"MARKOV PROYECCION (k={est['markov_k']})",
                estado,
                f"Hoy (conteo): {est['markov_conteo_v0'][i]} | v0: {est['markov_v0'][i]:.4f} | "
                f"Proyeccion t{est['markov_k']}: {est['markov_proyeccion'][i]:.2f} | vk: {est['markov_vk'][i]:.4f}",
            ])

        for i, fila_n in enumerate(est["markov_N"]):
            valores_n = " | ".join(f"{estados[j]}: {fila_n[j]:.4f}" for j in range(len(fila_n)))
            filas.append([
                "MARKOV N (FUNDAMENTAL)",
                estados[i],
                f"{valores_n} | Tiempo esperado: {est['markov_t_esperado'][i]:.2f}",
            ])

        return encabezados, filas, "reporte_matematicas"

    if tipo_norm in ("participantes", "participantes (activos y egresados)"):
        encabezados = ["CI", "NOMBRE COMPLETO", "SEXO", "EDAD", "F. INGRESO", "HOGAR ASIGNADO", "ESTADO"]
        filas = []
        try:
            datos = Conexion.consultar(
                "SELECT p.ci, CONCAT(p.nombre, ' ', p.apellido), p.sexo, p.fecha_de_nacimiento, "
                "p.fecha_de_ingreso, h.numero_hogar, h.nombre_hogar, e.id_egreso "
                "FROM participantes p "
                "LEFT JOIN asignacion_hogar a ON a.id_participante = p.id_participante AND a.fecha_fin IS NULL "
                "LEFT JOIN hogar h ON h.id_hogar = a.id_hogar "
                "LEFT JOIN egreso e ON e.id_participante = p.id_participante "
                "ORDER BY p.id_participante"
            )
            hoy = date.today()
            for ci, nombre_comp, sexo_cod, fnac, fingreso, num_hog, nom_hog, id_egr in datos:
                sexo_txt = "Masc." if sexo_cod == "M" else "Fem."
                edad = _calcular_edad(fnac, hoy)
                hogar_txt = f"{num_hog} - {nom_hog}" if num_hog is not None else "Sin hogar"
                estado_txt = "Activo" if id_egr is None else "Egresado"
                if filtro_estado != "Todos" and estado_txt != filtro_estado:
                    continue
                fecha_txt = fingreso.strftime("%Y-%m-%d") if hasattr(fingreso, "strftime") else str(fingreso)
                filas.append([ci, nombre_comp, sexo_txt, edad, fecha_txt, hogar_txt, estado_txt])
        except pymysql.MySQLError:
            pass
        return encabezados, filas, "reporte_participantes"

    if tipo_norm in ("hogares", "hogares (capacidad y ocupación)"):
        encabezados = ["NÚMERO", "NOMBRE HOGAR", "UBICACIÓN", "CAPACIDAD", "OCUPADOS", "LIBRES", "ESTADO"]
        filas = []
        try:
            datos = Conexion.consultar(
                "SELECT h.numero_hogar, h.nombre_hogar, "
                "CONCAT(d.nombre, ', ', c.nombre, ', ', z.nombre), "
                "h.capacidad, "
                "(SELECT COUNT(*) FROM asignacion_hogar a WHERE a.id_hogar = h.id_hogar AND a.fecha_fin IS NULL), "
                "h.estado "
                "FROM hogar h "
                "JOIN departamentos d ON d.id_departamento = h.id_departamento "
                "JOIN ciudad c ON c.id_ciudad = h.id_ciudad "
                "JOIN zona z ON z.id_zona = h.id_zona "
                "ORDER BY h.numero_hogar"
            )
            for num, nom, ubic, cap, ocu, estado in datos:
                if filtro_estado != "Todos" and estado.lower() != filtro_estado.lower():
                    continue
                disp = max(0, int(cap) - int(ocu))
                filas.append([num, nom, ubic, cap, ocu, disp, estado.capitalize()])
        except pymysql.MySQLError:
            pass
        return encabezados, filas, "reporte_hogares"

    if tipo_norm in ("cuidadoras", "cuidadoras registradas"):
        encabezados = ["CI", "NOMBRE COMPLETO", "TELÉFONO", "HOGAR ASIGNADO", "F. INGRESO", "ESTADO"]
        filas = []
        try:
            datos = Conexion.consultar(
                "SELECT cu.ci, CONCAT(cu.nombres, ' ', cu.apellidos), cu.telefono, "
                "CONCAT(h.numero_hogar, ' - ', h.nombre_hogar), cu.fecha_ingreso, cu.estado "
                "FROM cuidadora cu "
                "JOIN hogar h ON h.id_hogar = cu.id_hogar "
                "ORDER BY cu.apellidos, cu.nombres"
            )
            for ci, nom_comp, tel, hogar_nom, f_ing, estado in datos:
                if filtro_estado != "Todos" and estado.lower() != filtro_estado.lower():
                    continue
                fecha_txt = f_ing.strftime("%Y-%m-%d") if hasattr(f_ing, "strftime") else str(f_ing)
                filas.append([ci, nom_comp, tel, hogar_nom, fecha_txt, estado.capitalize()])
        except pymysql.MySQLError:
            pass
        return encabezados, filas, "reporte_cuidadoras"

    if tipo_norm in ("accesos", "registro de accesos"):
        encabezados = ["ID REGISTRO", "NOMBRE COMPLETO", "USUARIO", "ROL", "FECHA Y HORA", "RESULTADO"]
        filas = []
        try:
            accesos = Conexion.consultar(
                "SELECT r.id_registro, CONCAT(u.nombre, ' ', u.apellido), u.nombre_usuario, "
                "rol.nombre, r.fecha_hora, UPPER(r.resultado) "
                "FROM registro_acceso r "
                "JOIN usuario u ON u.id_usuario = r.id_usuario "
                "JOIN rol ON rol.id_rol = u.id_rol "
                "ORDER BY r.fecha_hora DESC, r.id_registro DESC"
            )
            for id_reg, nombre_comp, usuario, rol, fhora, resultado in accesos:
                if filtro_estado != "Todos" and resultado.upper() != filtro_estado.upper():
                    continue
                fecha_txt = fhora.strftime("%Y-%m-%d %H:%M:%S") if hasattr(fhora, "strftime") else str(fhora)
                filas.append([id_reg, nombre_comp, usuario, rol, fecha_txt, resultado])
        except pymysql.MySQLError:
            pass
        return encabezados, filas, "reporte_accesos"

    raise ValueError(f"Tipo de reporte no reconocido: {tipo}")


def exportar_csv(datos, filas=None, nombre_base="reporte", padre=None):
    """Exporta encabezados y filas (o una tupla (encabezados, filas, nombre_base)) a CSV."""
    if filas is None and isinstance(datos, (tuple, list)) and len(datos) >= 2:
        encabezados = list(datos[0])
        filas_exportar = list(datos[1])
        if len(datos) >= 3 and datos[2]:
            nombre_base = str(datos[2])
    else:
        encabezados = list(datos)
        filas_exportar = list(filas or [])

    if not filas_exportar:
        messagebox.showinfo("Sin registros", "No existen datos para exportar.", parent=padre)
        return None

    nombre_defecto = f"{nombre_base}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    ruta = filedialog.asksaveasfilename(
        parent=padre,
        title="Guardar reporte CSV",
        initialfile=nombre_defecto,
        defaultextension=".csv",
        filetypes=[("Archivo CSV", "*.csv"), ("Todos los archivos", "*.*")],
    )
    if not ruta:
        return None

    try:
        with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
            escritor = csv.writer(archivo)
            escritor.writerow(encabezados)
            for fila in filas_exportar:
                escritor.writerow(fila)
    except OSError as error:
        messagebox.showerror("Error al exportar", f"No se pudo guardar el archivo CSV:\n{error}", parent=padre)
        return None

    messagebox.showinfo(
        "Exportación exitosa",
        f"Se exportaron {len(filas_exportar)} registros en:\n{ruta}",
        parent=padre,
    )
    return ruta


def abrir_centro_reportes(contenedor):
    """Abre la ventana modal de Centro de Reportes y Exportación con vista previa y filtros."""
    modal = tk.Toplevel(contenedor)
    modal.title("Centro de Reportes - Aldeas SOS")
    modal.config(bg="#FFFFFF")
    modal.minsize(920, 560)
    Componentes.centrar_ventana(modal, 1020, 620)
    modal.transient(contenedor.winfo_toplevel())
    modal.grab_set()
    modal.bind("<Escape>", lambda e: modal.destroy())

    # Encabezado
    tk.Label(
        modal,
        text="CENTRO DE REPORTES Y EXPORTACIÓN",
        font=(Componentes.FUENTE, 14, "bold"),
        bg=Componentes.COLOR_MENU,
        fg="White",
        anchor="w",
        padx=22,
        pady=14,
    ).pack(fill="x")

    # Barra de filtros
    barra_filtros = tk.Frame(
        modal,
        bg=Componentes.COLOR_SECCION,
        highlightbackground=Componentes.COLOR_BORDE_SECCION,
        highlightthickness=1,
    )
    barra_filtros.pack(fill="x", padx=20, pady=(14, 10))

    estilo = ttk.Style()
    estilo.configure("CentroRep.Treeview", font=(Componentes.FUENTE, 9), rowheight=26)
    estilo.configure("CentroRep.Treeview.Heading", font=(Componentes.FUENTE, 9, "bold"))

    reportes_cfg = {
        "Participantes (Activos y Egresados)": {
            "clave": "participantes",
            "etiqueta_total": "participantes",
            "anchos": [90, 210, 75, 65, 105, 175, 95],
        },
        "Hogares (Capacidad y Ocupación)": {
            "clave": "hogares",
            "etiqueta_total": "hogares",
            "anchos": [80, 170, 250, 90, 85, 80, 90],
        },
        "Cuidadoras": {
            "clave": "cuidadoras",
            "etiqueta_total": "cuidadoras",
            "anchos": [95, 220, 115, 185, 105, 90],
        },
        "Registro de Accesos": {
            "clave": "accesos",
            "etiqueta_total": "accesos",
            "anchos": [95, 205, 120, 140, 160, 105],
        },
        "Análisis Matemático (M₁, C y Markov)": {
            "clave": "matematicas",
            "etiqueta_total": "registros matemáticos",
            "anchos": [180, 210, 470],
        },
    }

    tk.Label(
        barra_filtros,
        text="TIPO DE REPORTE:",
        font=(Componentes.FUENTE, 9, "bold"),
        bg=Componentes.COLOR_SECCION,
        fg=Componentes.COLOR_TEXTO,
    ).pack(side="left", padx=(14, 6), pady=10)

    combo_tipo = ttk.Combobox(
        barra_filtros,
        values=list(reportes_cfg.keys()),
        state="readonly",
        font=(Componentes.FUENTE, 10),
        width=32,
    )
    combo_tipo.current(0)
    combo_tipo.pack(side="left", padx=(0, 16), pady=10)

    tk.Label(
        barra_filtros,
        text="FILTRAR:",
        font=(Componentes.FUENTE, 9, "bold"),
        bg=Componentes.COLOR_SECCION,
        fg=Componentes.COLOR_TEXTO,
    ).pack(side="left", padx=(0, 6), pady=10)

    entrada_filtro = tk.Entry(
        barra_filtros,
        font=(Componentes.FUENTE, 10),
        relief="flat",
        bg="#FFFFFF",
        fg=Componentes.COLOR_TEXTO,
        width=20,
        highlightthickness=1,
        highlightbackground=Componentes.COLOR_BORDE_CAMPO,
        highlightcolor=Componentes.COLOR_BOTON,
    )
    entrada_filtro.pack(side="left", padx=(0, 12), pady=10, ipady=3)

    # Pie de ventana fijo (total y botón exportar)
    pie = tk.Frame(modal, bg="#FFFFFF")
    pie.pack(side="bottom", fill="x", padx=20, pady=(10, 16))

    lbl_total = tk.Label(
        pie,
        text="Total participantes mostrados: 0",
        font=(Componentes.FUENTE, 10, "bold"),
        bg="#FFFFFF",
        fg=Componentes.COLOR_MENU,
    )
    lbl_total.pack(side="left")

    datos_actuales = {"encabezados": [], "filas": [], "nombre_base": "reporte"}

    def exportar_vista_actual():
        exportar_csv(
            datos_actuales["encabezados"],
            datos_actuales["filas"],
            datos_actuales["nombre_base"],
            padre=modal,
        )

    btn_exportar = tk.Button(
        pie,
        text="EXPORTAR CSV (EXCEL)",
        font=(Componentes.FUENTE, 10, "bold"),
        bg="#15803D",
        fg="White",
        activebackground="#166534",
        activeforeground="White",
        relief="flat",
        cursor="hand2",
        padx=18,
        pady=9,
        command=exportar_vista_actual,
    )
    btn_exportar.pack(side="right")
    btn_exportar.bind("<Enter>", lambda e: btn_exportar.config(bg="#166534"))
    btn_exportar.bind("<Leave>", lambda e: btn_exportar.config(bg="#15803D"))

    # Tabla central con scrollbars vertical y horizontal
    marco_tabla = tk.Frame(modal, bg="#FFFFFF", highlightbackground="#CBD5E1", highlightthickness=1)
    marco_tabla.pack(fill="both", expand=True, padx=20)
    marco_tabla.grid_rowconfigure(0, weight=1)
    marco_tabla.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(marco_tabla, show="headings", style="CentroRep.Treeview")
    scroll_y = tk.Scrollbar(marco_tabla, orient="vertical", command=tree.yview)
    scroll_x = tk.Scrollbar(marco_tabla, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    tree.grid(row=0, column=0, sticky="nsew")
    scroll_y.grid(row=0, column=1, sticky="ns")
    scroll_x.grid(row=1, column=0, sticky="ew")

    def recargar_tabla(reiniciar_estado=False):
        nombre_tipo = combo_tipo.get()
        cfg = reportes_cfg[nombre_tipo]

        estado_sel = "Todos"
        texto_busqueda = entrada_filtro.get().strip().lower()

        encabezados, filas, nombre_base = _obtener_datos_reporte(cfg["clave"], filtro_estado=estado_sel)

        if texto_busqueda:
            filas = [
                fila for fila in filas
                if any(texto_busqueda in str(celda).lower() for celda in fila)
            ]

        datos_actuales["encabezados"] = encabezados
        datos_actuales["filas"] = filas
        datos_actuales["nombre_base"] = nombre_base

        for item in tree.get_children():
            tree.delete(item)

        tree["columns"] = encabezados
        anchos = cfg["anchos"]
        for idx, col in enumerate(encabezados):
            ancho = anchos[idx] if idx < len(anchos) else 130
            alineacion = "w" if idx in (1, 2, 5) and len(encabezados) >= 5 else "center"
            if cfg["clave"] == "matematicas":
                alineacion = "w"
            tree.heading(col, text=col)
            tree.column(col, width=ancho, minwidth=60, anchor=alineacion)

        for fila in filas:
            tree.insert("", "end", values=fila)

        lbl_total.config(text=f"Total {cfg['etiqueta_total']} mostrados: {len(filas)}")

    combo_tipo.bind("<<ComboboxSelected>>", lambda e: recargar_tabla(reiniciar_estado=True))
    entrada_filtro.bind("<KeyRelease>", lambda e: recargar_tabla(reiniciar_estado=False))

    recargar_tabla(reiniciar_estado=True)
