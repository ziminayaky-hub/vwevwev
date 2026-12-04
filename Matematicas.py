from datetime import date, datetime
import math
import tkinter as tk
from tkinter import messagebox
import pymysql
import Conexion
import Componentes
import Reportes


COLOR_TARJETA = "#F1F5F9"
COLOR_FRANJA = "#EFF6FF"
COLORES_TARJETAS = ["#004AAD", "#15803D", "#0284C7", "#1F2B3A"]
COLORES_MARKOV = ["#004AAD", "#009FE3", "#D97706", "#DC2626"]


def _parsear_fecha(valor):
    if valor is None:
        return None
    if hasattr(valor, "year") and hasattr(valor, "month") and hasattr(valor, "day"):
        return valor
    if isinstance(valor, str):
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(valor.strip(), fmt).date()
            except ValueError:
                continue
    return None


def _calcular_edad(fnac, referencia):
    f_nac = _parsear_fecha(fnac)
    f_ref = _parsear_fecha(referencia) or date.today()
    if f_nac is None:
        return 0
    return max(0, f_ref.year - f_nac.year - ((f_ref.month, f_ref.day) < (f_nac.month, f_nac.day)))


def _normalizar_fila(pesos):
    total = math.fsum(pesos)
    if total <= 0:
        return [1.0 if i == len(pesos) - 1 else 0.0 for i in range(len(pesos))]
    return [p / total for p in pesos]


def _vec_por_matriz(vector, matriz):
    n = len(matriz)
    cols = len(matriz[0]) if n > 0 else 0
    resultado = []
    for j in range(cols):
        resultado.append(math.fsum(vector[i] * matriz[i][j] for i in range(n)))
    return resultado


def _invertir_matriz(matriz):
    n = len(matriz)
    if n == 0:
        return []
    aug = [
        [float(matriz[i][j]) for j in range(n)] + [1.0 if i == j else 0.0 for j in range(n)]
        for i in range(n)
    ]
    for col in range(n):
        pivote = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivote][col]) < 1e-12:
            raise ValueError("La matriz (I - Q) no es invertible.")
        aug[col], aug[pivote] = aug[pivote], aug[col]
        factor = aug[col][col]
        aug[col] = [val / factor for val in aug[col]]
        for fila in range(n):
            if fila == col:
                continue
            mult = aug[fila][col]
            if mult != 0.0:
                aug[fila] = [aug[fila][k] - mult * aug[col][k] for k in range(2 * n)]
    return [fila[n:] for fila in aug]


def obtener_estadisticas_bd(pasos_markov=1):
    """Consulta la BD y calcula matrices M1, C y la cadena de Markov absorbente."""
    k = max(0, int(pasos_markov))
    hoy = date.today()

    hogares_rows = []
    part_rows = []
    egresos_rows = []
    activos_bd = None

    try:
        hogares_rows = Conexion.consultar(
            "SELECT h.id_hogar, h.numero_hogar, h.nombre_hogar, h.capacidad, "
            "(SELECT COUNT(*) FROM asignacion_hogar a "
            "JOIN participantes p ON p.id_participante = a.id_participante "
            "WHERE a.id_hogar = h.id_hogar AND a.fecha_fin IS NULL "
            "AND p.id_participante NOT IN (SELECT id_participante FROM egreso)) "
            "FROM hogar h WHERE h.estado = 'activo' ORDER BY h.numero_hogar"
        )
        part_rows = Conexion.consultar(
            "SELECT a.id_hogar, p.fecha_de_nacimiento "
            "FROM participantes p "
            "JOIN asignacion_hogar a ON a.id_participante = p.id_participante AND a.fecha_fin IS NULL "
            "WHERE p.id_participante NOT IN (SELECT id_participante FROM egreso)"
        )
        egresos_rows = Conexion.consultar(
            "SELECT e.fecha_egreso, p.fecha_de_nacimiento "
            "FROM egreso e "
            "JOIN participantes p ON p.id_participante = e.id_participante"
        )
        activos_res = Conexion.consultar(
            "SELECT COUNT(*) FROM participantes "
            "WHERE id_participante NOT IN (SELECT id_participante FROM egreso)"
        )
        if activos_res and len(activos_res[0]) > 0:
            activos_bd = int(activos_res[0][0])
    except pymysql.MySQLError:
        pass

    # Matriz M1: filas = hogares activos, columnas = [0-5, 6-11, 12-17]
    indice_hogar = {h[0]: idx for idx, h in enumerate(hogares_rows)}
    m1 = [[0, 0, 0] for _ in hogares_rows]
    for id_hog, fnac in part_rows:
        if id_hog not in indice_hogar or fnac is None:
            continue
        edad = _calcular_edad(fnac, hoy)
        col = 0 if edad <= 5 else (1 if edad <= 11 else 2)
        m1[indice_hogar[id_hog]][col] += 1

    totales_rango = [sum(fila[col] for fila in m1) for col in range(3)]

    # Matriz C: filas = hogares activos, columnas = [capacidad, ocupados]
    c = [[int(h[3]), int(h[4])] for h in hogares_rows]
    cap_total = int(math.fsum(fila[0] for fila in c))
    ocu_total = int(math.fsum(fila[1] for fila in c))
    disp_total = max(0, cap_total - ocu_total)
    porc_ocupacion = round((ocu_total / cap_total) * 100, 2) if cap_total > 0 else 0.0
    porc_disponible = round((disp_total / cap_total) * 100, 2) if cap_total > 0 else 0.0

    hogares = [
        (h[1], h[2], int(h[3]), int(h[4]), max(0, int(h[3]) - int(h[4])))
        for h in hogares_rows
    ]

    egresos_rango = [0, 0, 0]
    for f_egreso, fnac in egresos_rows:
        if fnac is not None:
            edad_egr = _calcular_edad(fnac, f_egreso or hoy)
            col = 0 if edad_egr <= 5 else (1 if edad_egr <= 11 else 2)
            egresos_rango[col] += 1
    total_egresos = len(egresos_rows)

    activos_total = activos_bd if activos_bd is not None else sum(totales_rango)

    # Cadena de Markov absorbente: 3 estados transitorios + 1 estado absorbente (Egreso)
    markov_estados = ["0-5 años", "6-11 años", "12-17 años", "Egreso"]
    markov_conteo_v0 = [
        totales_rango[0],
        totales_rango[1],
        totales_rango[2],
        total_egresos,
    ]
    total_cohorte = sum(markov_conteo_v0)
    if total_cohorte > 0:
        markov_v0 = [cnt / total_cohorte for cnt in markov_conteo_v0]
    else:
        markov_v0 = [0.0, 0.0, 0.0, 0.0]

    markov_T = [
        _normalizar_fila([5.0 + totales_rango[0], 1.0, 0.0, 0.25 + egresos_rango[0]]),
        _normalizar_fila([0.0, 5.0 + totales_rango[1], 1.0, 0.35 + egresos_rango[1]]),
        _normalizar_fila([0.0, 0.0, 4.0 + totales_rango[2], 1.0 + egresos_rango[2]]),
        [0.0, 0.0, 0.0, 1.0],
    ]

    markov_serie = [list(markov_v0)]
    actual = list(markov_v0)
    for _ in range(k):
        actual = _vec_por_matriz(actual, markov_T)
        markov_serie.append(list(actual))

    markov_vk = list(markov_serie[-1])
    markov_proyeccion = [v * total_cohorte for v in markov_vk]

    q_mat = [fila[:3] for fila in markov_T[:3]]
    i_menos_q = [
        [(1.0 if i == j else 0.0) - q_mat[i][j] for j in range(3)]
        for i in range(3)
    ]
    markov_N = _invertir_matriz(i_menos_q)
    markov_t_esperado = [math.fsum(fila) for fila in markov_N]

    return {
        "activos": activos_total,
        "hogares_activos": len(hogares_rows),
        "egresos": total_egresos,
        "cap_total": cap_total,
        "ocu_total": ocu_total,
        "disp_total": disp_total,
        "porc_ocupacion": porc_ocupacion,
        "porc_disponible": porc_disponible,
        "m1": m1,
        "c": c,
        "totales_rango": totales_rango,
        "hogares": hogares,
        "markov_T": markov_T,
        "markov_estados": markov_estados,
        "markov_v0": markov_v0,
        "markov_vk": markov_vk,
        "markov_conteo_v0": markov_conteo_v0,
        "markov_k": k,
        "markov_proyeccion": markov_proyeccion,
        "markov_serie": markov_serie,
        "markov_N": markov_N,
        "markov_t_esperado": markov_t_esperado,
    }


def _crear_tabla_simple(padre, encabezados, filas, fila_total=None):
    contenedor = tk.Frame(padre, bg="White", highlightbackground="#CBD5E1", highlightthickness=1)
    contenedor.pack(fill="both", expand=True)

    n_cols = len(encabezados)
    for col_idx in range(n_cols):
        contenedor.grid_columnconfigure(col_idx, weight=2 if col_idx == 0 else 1)

    for col_idx, texto in enumerate(encabezados):
        lbl = tk.Label(
            contenedor,
            text=texto,
            font=(Componentes.FUENTE, 9, "bold"),
            bg=Componentes.COLOR_SECCION,
            fg=Componentes.COLOR_MENU,
            pady=7,
            padx=6,
            anchor="w" if col_idx == 0 else "center",
        )
        lbl.grid(row=0, column=col_idx, sticky="nsew", padx=(0, 1), pady=(0, 1))

    if not filas:
        tk.Label(
            contenedor,
            text="Sin datos registrados",
            font=(Componentes.FUENTE, 9),
            bg="White",
            fg="#64748B",
            pady=12,
        ).grid(row=1, column=0, columnspan=n_cols, sticky="nsew")
        fila_idx_final = 2
    else:
        for r_idx, fila in enumerate(filas, start=1):
            bg = "#FFFFFF" if r_idx % 2 == 1 else "#F8FAFC"
            for col_idx, val in enumerate(fila):
                tk.Label(
                    contenedor,
                    text=str(val),
                    font=(Componentes.FUENTE, 9),
                    bg=bg,
                    fg=Componentes.COLOR_TEXTO,
                    pady=5,
                    padx=6,
                    anchor="w" if col_idx == 0 else "center",
                ).grid(row=r_idx, column=col_idx, sticky="nsew")
        fila_idx_final = len(filas) + 1

    if fila_total is not None:
        for col_idx, val in enumerate(fila_total):
            tk.Label(
                contenedor,
                text=str(val),
                font=(Componentes.FUENTE, 9, "bold"),
                bg="#E2E8F0",
                fg=Componentes.COLOR_MENU,
                pady=6,
                padx=6,
                anchor="w" if col_idx == 0 else "center",
            ).grid(row=fila_idx_final, column=col_idx, sticky="nsew", pady=(1, 0))


def _dibujar_serie_markov_canvas(canvas, serie, estados):
    canvas.delete("all")
    ancho = canvas.winfo_width()
    alto = canvas.winfo_height()
    if ancho < 120 or alto < 120:
        return

    pad_izq, pad_der, pad_sup, pad_inf = 46, 20, 32, 46
    area_w = max(40, ancho - pad_izq - pad_der)
    area_h = max(40, alto - pad_sup - pad_inf)

    canvas.create_text(
        ancho / 2,
        14,
        text="Evolución de estados de Markov (% del cohorte)",
        font=(Componentes.FUENTE, 10, "bold"),
        fill=Componentes.COLOR_MENU,
    )

    for paso in range(0, 101, 25):
        y = pad_sup + area_h - (paso / 100.0) * area_h
        canvas.create_line(pad_izq, y, ancho - pad_der, y, fill="#E2E8F0", dash=(3, 3))
        canvas.create_text(
            pad_izq - 6,
            y,
            text=f"{paso}%",
            anchor="e",
            font=(Componentes.FUENTE, 8),
            fill="#64748B",
        )

    canvas.create_line(pad_izq, pad_sup, pad_izq, pad_sup + area_h, fill="#94A3B8", width=1.5)
    canvas.create_line(pad_izq, pad_sup + area_h, ancho - pad_der, pad_sup + area_h, fill="#94A3B8", width=1.5)

    n_pasos = len(serie)
    if n_pasos == 0:
        return

    pasos_x = max(1, n_pasos - 1)
    for t_idx in range(n_pasos):
        x = pad_izq + (t_idx / pasos_x) * area_w if n_pasos > 1 else pad_izq + area_w / 2
        if n_pasos <= 12 or t_idx in (0, n_pasos - 1) or t_idx % max(1, n_pasos // 6) == 0:
            canvas.create_text(
                x,
                pad_sup + area_h + 14,
                text=f"t{t_idx}",
                font=(Componentes.FUENTE, 8, "bold"),
                fill="#475569",
            )

    for est_idx, nombre_est in enumerate(estados):
        color = COLORES_MARKOV[est_idx % len(COLORES_MARKOV)]
        puntos = []
        for t_idx, vec in enumerate(serie):
            x = pad_izq + (t_idx / pasos_x) * area_w if n_pasos > 1 else pad_izq + area_w / 2
            pct = max(0.0, min(100.0, float(vec[est_idx]) * 100.0))
            y = pad_sup + area_h - (pct / 100.0) * area_h
            puntos.append((x, y))

        if len(puntos) >= 2:
            coords = [coord for pt in puntos for coord in pt]
            canvas.create_line(*coords, fill=color, width=2.2, smooth=False)

        for x, y in puntos:
            canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color, outline="White", width=1)

    # Leyenda inferior
    ley_y = alto - 12
    paso_ley = area_w / max(1, len(estados))
    for est_idx, nombre_est in enumerate(estados):
        color = COLORES_MARKOV[est_idx % len(COLORES_MARKOV)]
        lx = pad_izq + paso_ley * est_idx + 6
        canvas.create_rectangle(lx, ley_y - 5, lx + 12, ley_y + 5, fill=color, outline="")
        canvas.create_text(
            lx + 16,
            ley_y,
            text=nombre_est,
            anchor="w",
            font=(Componentes.FUENTE, 8, "bold"),
            fill="#334155",
        )


def mostrar(contenedor, al_volver=None):
    Componentes.limpiar_contenedor(contenedor)
    estado = {"k": 5}

    # Encabezado superior
    encabezado = tk.Frame(contenedor, bg=Componentes.COLOR_FONDO)
    encabezado.pack(fill="x", padx=20, pady=(16, 8))

    tk.Label(
        encabezado,
        text="APARTADO MATEMÁTICO",
        font=(Componentes.FUENTE, 20, "bold"),
        bg=Componentes.COLOR_FONDO,
        fg=Componentes.COLOR_MENU,
    ).pack(side="left")

    marco_acciones = tk.Frame(encabezado, bg=Componentes.COLOR_FONDO)
    marco_acciones.pack(side="right")

    if al_volver is not None:
        btn_volver = tk.Button(
            marco_acciones,
            text="← PANEL INICIAL",
            font=(Componentes.FUENTE, 9, "bold"),
            bg=Componentes.COLOR_MENU,
            fg="White",
            activebackground="#2B3B4E",
            activeforeground="White",
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=6,
            command=al_volver,
        )
        btn_volver.pack(side="left", padx=(0, 8))

    # Barra inferior fija de creación de reportes
    barra_reportes = tk.Frame(
        contenedor,
        bg=Componentes.COLOR_SECCION,
        highlightbackground=Componentes.COLOR_BORDE_SECCION,
        highlightthickness=1,
    )
    barra_reportes.pack(side="bottom", fill="x", padx=20, pady=(6, 12))

    info_reporte = tk.Frame(barra_reportes, bg=Componentes.COLOR_SECCION)
    info_reporte.pack(side="left", fill="x", expand=True, padx=14, pady=10)

    tk.Label(
        info_reporte,
        text="CREACIÓN DE REPORTES:",
        font=(Componentes.FUENTE, 10, "bold"),
        bg=Componentes.COLOR_SECCION,
        fg=Componentes.COLOR_MENU,
        anchor="w",
    ).pack(anchor="w")

    tk.Label(
        info_reporte,
        text="Exporta las matrices M₁, C y las proyecciones de Markov a un archivo CSV.",
        font=(Componentes.FUENTE, 9),
        bg=Componentes.COLOR_SECCION,
        fg=Componentes.COLOR_TEXTO,
        anchor="w",
    ).pack(anchor="w")

    def exportar_matematicas_csv():
        datos = Reportes._obtener_datos_reporte("matematicas", estado["k"])
        Reportes.exportar_csv(datos, padre=contenedor)

    btn_exportar_csv = tk.Button(
        barra_reportes,
        text="EXPORTAR MATEMÁTICA (CSV)",
        font=(Componentes.FUENTE, 10, "bold"),
        bg=Componentes.COLOR_BOTON,
        fg="White",
        activebackground=Componentes.COLOR_BOTON_HOVER,
        activeforeground="White",
        relief="flat",
        cursor="hand2",
        padx=16,
        pady=9,
        command=exportar_matematicas_csv,
    )
    btn_exportar_csv.pack(side="right", padx=14, pady=10)
    btn_exportar_csv.bind("<Enter>", lambda e: btn_exportar_csv.config(bg=Componentes.COLOR_BOTON_HOVER))
    btn_exportar_csv.bind("<Leave>", lambda e: btn_exportar_csv.config(bg=Componentes.COLOR_BOTON))

    cuerpo = Componentes.crear_contenedor_desplazable(contenedor)

    def renderizar(pasos=None):
        if pasos is not None:
            estado["k"] = max(1, int(pasos))
        Componentes.limpiar_contenedor(cuerpo)

        est = obtener_estadisticas_bd(estado["k"])
        k = est["markov_k"]
        en_hogar_hoy = sum(est["markov_conteo_v0"][:-1])
        proy_en_hogar = sum(est["markov_proyeccion"][:-1])

        # Franja sincronizada con el panel inicial
        franja = tk.Frame(
            cuerpo,
            bg=COLOR_FRANJA,
            highlightbackground=Componentes.COLOR_BORDE_SECCION,
            highlightthickness=1,
        )
        franja.pack(fill="x", padx=20, pady=(0, 10))
        texto_franja = (
            f"Sincronizado con Panel Inicial   |   "
            f"Activos: {est['activos']}   |   "
            f"Hogares activos: {est['hogares_activos']}   |   "
            f"Egresos: {est['egresos']}   |   "
            f"Ocupación (1ᵀ·C): {est['ocu_total']}/{est['cap_total']} ({est['porc_ocupacion']:.1f}%)"
        )
        tk.Label(
            franja,
            text=texto_franja,
            font=(Componentes.FUENTE, 9, "bold"),
            bg=COLOR_FRANJA,
            fg=Componentes.COLOR_MENU,
            pady=8,
            padx=12,
            anchor="w",
        ).pack(fill="x")

        # 4 tarjetas resumen
        marco_tarjetas = tk.Frame(cuerpo, bg=Componentes.COLOR_FONDO)
        marco_tarjetas.pack(fill="x", padx=12, pady=(0, 12))
        for i in range(4):
            marco_tarjetas.grid_columnconfigure(i, weight=1, uniform="tarj_mat")

        tarjetas_info = [
            ("TOTAL CUPOS (1ᵀ·C)", str(est["cap_total"]), f"Ocupados: {est['ocu_total']} ({est['porc_ocupacion']:.1f}%)"),
            ("CUPOS LIBRES (D)", str(est["disp_total"]), f"Disponible: {est['porc_disponible']:.1f}%"),
            ("EN HOGAR HOY (t₀)", str(en_hogar_hoy), f"Egresos hoy: {est['markov_conteo_v0'][-1]}"),
            (f"PROYECCIÓN (t{k})", f"{proy_en_hogar:.2f}", f"Egreso est.: {est['markov_proyeccion'][-1]:.2f}"),
        ]

        for idx, (titulo_t, valor_t, sub_t) in enumerate(tarjetas_info):
            tarjeta = tk.Frame(
                marco_tarjetas,
                bg=COLOR_TARJETA,
                height=118,
                highlightbackground="#CBD5E1",
                highlightthickness=1,
            )
            tarjeta.pack_propagate(False)
            tarjeta.grid(row=0, column=idx, padx=8, pady=4, sticky="nsew")

            tk.Frame(tarjeta, bg=COLORES_TARJETAS[idx], height=4).pack(fill="x")
            tk.Label(
                tarjeta,
                text=titulo_t,
                font=(Componentes.FUENTE, 9, "bold"),
                bg=COLOR_TARJETA,
                fg="#1E293B",
            ).pack(pady=(10, 2))
            tk.Label(
                tarjeta,
                text=valor_t,
                font=(Componentes.FUENTE, 24, "bold"),
                bg=COLOR_TARJETA,
                fg=COLORES_TARJETAS[idx],
            ).pack()
            tk.Label(
                tarjeta,
                text=sub_t,
                font=(Componentes.FUENTE, 8),
                bg=COLOR_TARJETA,
                fg="#475569",
            ).pack(pady=(0, 6))

        # SECCIÓN 1: Matrices M1 y C
        tk.Label(
            cuerpo,
            text="SECCIÓN 1: MATRICES M₁ (EDADES POR HOGAR) Y C (CAPACIDAD / OCUPADOS / LIBRES)",
            font=(Componentes.FUENTE, 12, "bold"),
            bg=Componentes.COLOR_FONDO,
            fg=Componentes.COLOR_BOTON,
        ).pack(anchor="w", padx=20, pady=(4, 6))

        sec1 = tk.Frame(cuerpo, bg=Componentes.COLOR_FONDO)
        sec1.pack(fill="x", padx=20, pady=(0, 14))
        sec1.grid_columnconfigure(0, weight=1, uniform="sec1")
        sec1.grid_columnconfigure(1, weight=1, uniform="sec1")

        # Tabla M1
        col_m1 = tk.Frame(sec1, bg=Componentes.COLOR_FONDO)
        col_m1.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(
            col_m1,
            text="Matriz M₁ — Edades por Hogar",
            font=(Componentes.FUENTE, 10, "bold"),
            bg=Componentes.COLOR_FONDO,
            fg=Componentes.COLOR_MENU,
        ).pack(anchor="w", pady=(0, 4))

        filas_m1 = []
        for idx, (num, nom, _cap, _ocu, _disp) in enumerate(est["hogares"]):
            f_m1 = est["m1"][idx] if idx < len(est["m1"]) else [0, 0, 0]
            filas_m1.append([f"{num} - {nom}", f_m1[0], f_m1[1], f_m1[2], sum(f_m1)])
        tr = est["totales_rango"]
        _crear_tabla_simple(
            col_m1,
            ["HOGAR", "0-5", "6-11", "12-17", "TOTAL"],
            filas_m1,
            fila_total=["TOTAL (1ᵀ·M₁)", tr[0], tr[1], tr[2], sum(tr)],
        )

        # Tabla C
        col_c = tk.Frame(sec1, bg=Componentes.COLOR_FONDO)
        col_c.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(
            col_c,
            text="Matriz C — Capacidad, Ocupados y Libres",
            font=(Componentes.FUENTE, 10, "bold"),
            bg=Componentes.COLOR_FONDO,
            fg=Componentes.COLOR_MENU,
        ).pack(anchor="w", pady=(0, 4))

        filas_c = []
        for num, nom, cap, ocu, disp in est["hogares"]:
            pct = (ocu / cap * 100.0) if cap > 0 else 0.0
            filas_c.append([f"{num} - {nom}", cap, ocu, disp, f"{pct:.1f}%"])
        _crear_tabla_simple(
            col_c,
            ["HOGAR", "CAPACIDAD", "OCUPADOS", "LIBRES (D)", "% OCUP."],
            filas_c,
            fila_total=[
                "TOTAL (1ᵀ·C)",
                est["cap_total"],
                est["ocu_total"],
                est["disp_total"],
                f"{est['porc_ocupacion']:.1f}%",
            ],
        )

        # SECCIÓN 2: Cadena de Markov
        tk.Label(
            cuerpo,
            text="SECCIÓN 2: CADENA DE MARKOV Y PROYECCIÓN",
            font=(Componentes.FUENTE, 12, "bold"),
            bg=Componentes.COLOR_FONDO,
            fg=Componentes.COLOR_BOTON,
        ).pack(anchor="w", padx=20, pady=(4, 6))

        barra_markov = tk.Frame(
            cuerpo,
            bg=COLOR_TARJETA,
            highlightbackground="#CBD5E1",
            highlightthickness=1,
        )
        barra_markov.pack(fill="x", padx=20, pady=(0, 10))

        tk.Label(
            barra_markov,
            text="Períodos a proyectar (k):",
            font=(Componentes.FUENTE, 10, "bold"),
            bg=COLOR_TARJETA,
            fg=Componentes.COLOR_TEXTO,
        ).pack(side="left", padx=(12, 8), pady=8)

        var_k = tk.StringVar(value=str(k))
        spin_k = tk.Spinbox(
            barra_markov,
            from_=1,
            to=30,
            width=6,
            textvariable=var_k,
            font=(Componentes.FUENTE, 10),
        )
        spin_k.pack(side="left", padx=(0, 10), pady=8)

        def aplicar_proyeccion():
            txt = var_k.get().strip()
            if not txt.isdigit() or int(txt) < 1:
                messagebox.showwarning("Valor inválido", "Ingresa un número entero positivo de períodos (k >= 1).", parent=contenedor)
                return
            renderizar(int(txt))

        btn_proyectar = tk.Button(
            barra_markov,
            text="PROYECTAR",
            font=(Componentes.FUENTE, 9, "bold"),
            bg=Componentes.COLOR_BOTON,
            fg="White",
            activebackground=Componentes.COLOR_BOTON_HOVER,
            activeforeground="White",
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=5,
            command=aplicar_proyeccion,
        )
        btn_proyectar.pack(side="left", pady=8)

        sec2_top = tk.Frame(cuerpo, bg=Componentes.COLOR_FONDO)
        sec2_top.pack(fill="x", padx=20, pady=(0, 10))
        sec2_top.grid_columnconfigure(0, weight=1, uniform="sec2t")
        sec2_top.grid_columnconfigure(1, weight=1, uniform="sec2t")

        # Matriz T
        col_t = tk.Frame(sec2_top, bg=Componentes.COLOR_FONDO)
        col_t.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(
            col_t,
            text="Matriz de Transición T",
            font=(Componentes.FUENTE, 10, "bold"),
            bg=Componentes.COLOR_FONDO,
            fg=Componentes.COLOR_MENU,
        ).pack(anchor="w", pady=(0, 4))

        estados = est["markov_estados"]
        filas_t = []
        for i, nombre_est in enumerate(estados):
            filas_t.append([nombre_est] + [f"{est['markov_T'][i][j]:.4f}" for j in range(len(estados))])
        _crear_tabla_simple(col_t, ["ORIGEN \\ DESTINO"] + estados, filas_t)

        # Estado hoy vs Proyección
        col_comp = tk.Frame(sec2_top, bg=Componentes.COLOR_FONDO)
        col_comp.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(
            col_comp,
            text=f"Estado Hoy (t₀) vs Proyección (t{k})",
            font=(Componentes.FUENTE, 10, "bold"),
            bg=Componentes.COLOR_FONDO,
            fg=Componentes.COLOR_MENU,
        ).pack(anchor="w", pady=(0, 4))

        filas_comp = []
        for i, nombre_est in enumerate(estados):
            filas_comp.append([
                nombre_est,
                est["markov_conteo_v0"][i],
                f"{est['markov_v0'][i] * 100:.1f}%",
                f"{est['markov_proyeccion'][i]:.2f}",
                f"{est['markov_vk'][i] * 100:.1f}%",
            ])
        _crear_tabla_simple(
            col_comp,
            ["ESTADO", "HOY", "HOY %", f"PROY. t{k}", f"PROY. t{k} %"],
            filas_comp,
            fila_total=[
                "TOTAL",
                sum(est["markov_conteo_v0"]),
                f"{sum(est['markov_v0']) * 100:.1f}%",
                f"{sum(est['markov_proyeccion']):.2f}",
                f"{sum(est['markov_vk']) * 100:.1f}%",
            ],
        )

        # Fila inferior de Sección 2: Matriz fundamental N y Canvas
        sec2_bot = tk.Frame(cuerpo, bg=Componentes.COLOR_FONDO)
        sec2_bot.pack(fill="x", padx=20, pady=(0, 16))
        sec2_bot.grid_columnconfigure(0, weight=1, uniform="sec2b")
        sec2_bot.grid_columnconfigure(1, weight=1, uniform="sec2b")

        col_n = tk.Frame(sec2_bot, bg=Componentes.COLOR_FONDO)
        col_n.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(
            col_n,
            text="Matriz Fundamental N = (I - Q)⁻¹ y Tiempo Esperado",
            font=(Componentes.FUENTE, 10, "bold"),
            bg=Componentes.COLOR_FONDO,
            fg=Componentes.COLOR_MENU,
        ).pack(anchor="w", pady=(0, 4))

        estados_trans = estados[:3]
        filas_n = []
        for i, nombre_est in enumerate(estados_trans):
            filas_n.append(
                [nombre_est]
                + [f"{est['markov_N'][i][j]:.3f}" for j in range(len(estados_trans))]
                + [f"{est['markov_t_esperado'][i]:.2f}"]
            )
        _crear_tabla_simple(
            col_n,
            ["ESTADO INICIAL"] + estados_trans + ["t ESPERADO"],
            filas_n,
        )

        col_graf = tk.Frame(
            sec2_bot,
            bg="#F8FAFC",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
        )
        col_graf.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        canvas_markov = tk.Canvas(col_graf, bg="#F8FAFC", highlightthickness=0, height=230)
        canvas_markov.pack(fill="both", expand=True, padx=6, pady=6)
        canvas_markov.bind(
            "<Configure>",
            lambda e, cv=canvas_markov, sr=est["markov_serie"], es=estados: _dibujar_serie_markov_canvas(cv, sr, es),
        )

    btn_actualizar = tk.Button(
        marco_acciones,
        text="ACTUALIZAR",
        font=(Componentes.FUENTE, 9, "bold"),
        bg=Componentes.COLOR_BOTON,
        fg="White",
        activebackground=Componentes.COLOR_BOTON_HOVER,
        activeforeground="White",
        relief="flat",
        cursor="hand2",
        padx=14,
        pady=6,
        command=lambda: renderizar(estado["k"]),
    )
    btn_actualizar.pack(side="left")
    btn_actualizar.bind("<Enter>", lambda e: btn_actualizar.config(bg=Componentes.COLOR_BOTON_HOVER))
    btn_actualizar.bind("<Leave>", lambda e: btn_actualizar.config(bg=Componentes.COLOR_BOTON))

    renderizar(estado["k"])
