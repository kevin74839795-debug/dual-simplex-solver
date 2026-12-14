from __future__ import annotations

from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog


def normalizar_fraccion(valor: Fraction) -> Fraction:
    """Garantiza simplificación canónica y signo en el numerador."""
    return Fraction(valor.numerator, valor.denominator)


def formatear_fraccion(valor: Fraction | int) -> str:
    """
    Formatea una fracción simplificada:
    - Enteros sin denominador (ej. 1 -> '1', 0 -> '0', -2 -> '-2').
    - Fracciones propias/impropias simplificadas (ej. 1/2, -3/5, 2/3).
    """
    frac = valor if isinstance(valor, Fraction) else Fraction(valor, 1)
    frac = normalizar_fraccion(frac)
    if frac.denominator == 1:
        return str(frac.numerator)
    return f"{frac.numerator}/{frac.denominator}"


def parsear_numero_exacto(texto: str) -> Fraction:
    """
    Convierte una cadena numérica (entero, decimal con '.' o ',', o fracción 'a/b')
    en Fraction conservando la precisión exacta de la entrada sin errores de flotante binario.
    """
    limpio = texto.strip().replace(",", ".")
    if not limpio:
        raise ValueError("Hay una celda numérica vacía.")

    if "/" in limpio:
        partes = limpio.split("/")
        if len(partes) != 2:
            raise ValueError(f"Fracción inválida: '{texto}'.")
        try:
            num_dec = Decimal(partes[0].strip())
            den_dec = Decimal(partes[1].strip())
        except InvalidOperation as exc:
            raise ValueError(f"Fracción no válida: '{texto}'.") from exc

        if not num_dec.is_finite() or not den_dec.is_finite():
            raise ValueError(f"Valor no finito en fracción: '{texto}'.")

        if num_dec != num_dec.to_integral_value() or den_dec != den_dec.to_integral_value():
            f_num = Fraction(str(num_dec))
            f_den = Fraction(str(den_dec))
            if f_den == 0:
                raise ZeroDivisionError("El denominador no puede ser cero.")
            return normalizar_fraccion(f_num / f_den)

        den_int = int(den_dec)
        if den_int == 0:
            raise ZeroDivisionError("El denominador no puede ser cero.")
        return normalizar_fraccion(Fraction(int(num_dec), den_int))

    try:
        dec_val = Decimal(limpio)
    except InvalidOperation as exc:
        raise ValueError(f"Número no válido: '{texto}'.") from exc

    if not dec_val.is_finite():
        raise ValueError(f"Valor no finito: '{texto}'.")

    return normalizar_fraccion(Fraction(str(dec_val)))


def validar_entrada_problema(
    sentido: str,
    coef_fo: list[Fraction],
    matriz_a: list[list[Fraction]],
    signos: list[str],
    rhs: list[Fraction],
) -> tuple[bool, str]:
    """Valida dimensiones, sentido y signos de las restricciones con aritmética exacta."""
    if sentido not in ("MAX", "MIN"):
        return False, "El sentido de optimización debe ser MAX o MIN."

    n_vars = len(coef_fo)
    m_cons = len(matriz_a)

    if n_vars < 1 or m_cons < 1:
        return False, "Debe ingresar al menos 1 variable de decisión y 1 restricción."

    if len(signos) != m_cons or len(rhs) != m_cons:
        return False, "La cantidad de signos y términos independientes debe coincidir con las restricciones."

    for idx_r, fila in enumerate(matriz_a):
        if len(fila) != n_vars:
            return False, f"La restricción {idx_r + 1} no tiene {n_vars} coeficientes."
        if signos[idx_r] not in ("<=", ">=", "="):
            return False, f"Signo inválido en la restricción {idx_r + 1}: {signos[idx_r]}."

    return True, "Entrada válida."


def construir_tabla_inicial(
    sentido: str,
    coef_fo: list[Fraction],
    matriz_a: list[list[Fraction]],
    signos: list[str],
    rhs: list[Fraction],
    nombres_vars: list[str] | None = None,
) -> dict:
    """
    Construye la tabla inicial para el método Dual Simplex usando Fraction exacto.
    """
    n_vars = len(coef_fo)
    m_cons = len(matriz_a)

    if nombres_vars is None or len(nombres_vars) != n_vars:
        nombres_vars = [f"x{j + 1}" for j in range(n_vars)]

    c_min = [normalizar_fraccion(-c if sentido == "MAX" else c) for c in coef_fo]

    columnas = list(nombres_vars)
    costos_col = list(c_min)
    filas_rest = [[normalizar_fraccion(x) for x in fila] for fila in matriz_a]
    rhs_rest = [normalizar_fraccion(val) for val in rhs]
    variables_basicas: list[str] = []
    tipo_restriccion_orig = list(signos)
    info_holguras: list[dict] = []
    cols_holgura_exceso: list[str] = []

    for i in range(m_cons):
        sig = signos[i]
        if sig == "<=":
            nombre_s = f"s{i + 1}"
            columnas.append(nombre_s)
            cols_holgura_exceso.append(nombre_s)
            costos_col.append(Fraction(0))
            for r_idx in range(m_cons):
                filas_rest[r_idx].append(Fraction(1) if r_idx == i else Fraction(0))
            variables_basicas.append(nombre_s)
            info_holguras.append({"fila": i, "var": nombre_s, "signo": "<=", "rhs_orig": rhs[i]})

        elif sig == ">=":
            for c_idx in range(n_vars):
                filas_rest[i][c_idx] = normalizar_fraccion(-filas_rest[i][c_idx])
            rhs_rest[i] = normalizar_fraccion(-rhs_rest[i])

            nombre_e = f"e{i + 1}"
            columnas.append(nombre_e)
            cols_holgura_exceso.append(nombre_e)
            costos_col.append(Fraction(0))
            for r_idx in range(m_cons):
                filas_rest[r_idx].append(Fraction(1) if r_idx == i else Fraction(0))
            variables_basicas.append(nombre_e)
            info_holguras.append({"fila": i, "var": nombre_e, "signo": ">=", "rhs_orig": rhs[i]})

        else:  # "="
            nombre_eq = f"eq{i + 1}"
            columnas.append(nombre_eq)
            cols_holgura_exceso.append(nombre_eq)
            costos_col.append(Fraction(0))
            for r_idx in range(m_cons):
                filas_rest[r_idx].append(Fraction(1) if r_idx == i else Fraction(0))
            variables_basicas.append(nombre_eq)
            info_holguras.append({"fila": i, "var": nombre_eq, "signo": "=", "rhs_orig": rhs[i]})

    n_total_cols = len(columnas)
    costos_basicos = [costos_col[columnas.index(vb)] for vb in variables_basicas]

    fila_objetivo: list[Fraction] = []
    for j in range(n_total_cols):
        proy = sum((costos_basicos[i] * filas_rest[i][j] for i in range(m_cons)), Fraction(0))
        fila_objetivo.append(normalizar_fraccion(costos_col[j] - proy))

    z_bar_rhs = normalizar_fraccion(
        -sum((costos_basicos[i] * rhs_rest[i] for i in range(m_cons)), Fraction(0))
    )

    tabla: list[list[Fraction]] = []
    fila_0 = [normalizar_fraccion(x) for x in (fila_objetivo + [z_bar_rhs])]
    tabla.append(fila_0)

    for i in range(m_cons):
        fila_i = [normalizar_fraccion(x) for x in (filas_rest[i] + [rhs_rest[i]])]
        tabla.append(fila_i)

    es_dual_factible = all(tabla[0][j] >= Fraction(0) for j in range(n_total_cols))

    return {
        "sentido": sentido,
        "coef_fo_orig": [normalizar_fraccion(c) for c in coef_fo],
        "nombres_vars": list(nombres_vars),
        "cols_holgura_exceso": cols_holgura_exceso,
        "n_vars": n_vars,
        "m_cons": m_cons,
        "columnas": columnas,
        "costos_col": costos_col,
        "variables_basicas": variables_basicas,
        "tipo_restriccion_orig": tipo_restriccion_orig,
        "info_holguras": info_holguras,
        "tabla": tabla,
        "es_dual_factible": es_dual_factible,
    }


def realizar_pivoteo_gauss_jordan(
    tabla: list[list[Fraction]],
    fila_pivote: int,
    col_pivote: int,
) -> tuple[bool, str, list[list[Fraction]], Fraction, list[str]]:
    """
    Aplica operaciones elementales exactas de Gauss-Jordan usando Fraction.
    """
    n_filas = len(tabla)
    n_cols = len(tabla[0])
    pivote = normalizar_fraccion(tabla[fila_pivote][col_pivote])

    if pivote == Fraction(0):
        return False, "División entre cero: el elemento pivote es igual a 0.", tabla, pivote, []

    nueva_tabla = [[normalizar_fraccion(x) for x in fila] for fila in tabla]
    operaciones_paso: list[str] = []

    piv_str = formatear_fraccion(pivote)
    operaciones_paso.append(f"Fila {fila_pivote} nueva = Fila {fila_pivote} anterior / ({piv_str})")
    for c in range(n_cols):
        nueva_tabla[fila_pivote][c] = normalizar_fraccion(nueva_tabla[fila_pivote][c] / pivote)

    for r in range(n_filas):
        if r == fila_pivote:
            continue
        factor = normalizar_fraccion(tabla[r][col_pivote])
        if factor != Fraction(0):
            etiqueta = "Fila Z (Fila 0)" if r == 0 else f"Fila {r}"
            fac_str = formatear_fraccion(factor)
            operaciones_paso.append(
                f"{etiqueta} nueva = {etiqueta} anterior - (({fac_str}) × Fila {fila_pivote} nueva)"
            )
            for c in range(n_cols):
                nueva_tabla[r][c] = normalizar_fraccion(
                    nueva_tabla[r][c] - factor * nueva_tabla[fila_pivote][c]
                )

    return True, "Operación Gauss-Jordan completada con fracciones exactas.", nueva_tabla, pivote, operaciones_paso


def extraer_y_verificar_solucion(estado_modelo: dict, tabla_final: list[list[Fraction]]) -> dict:
    """
    Extrae valores exactos de variables, valor óptimo de Z, holguras/excesos
    y comprueba factibilidad primal y optimalidad dual.
    """
    n_vars = estado_modelo["n_vars"]
    m_cons = estado_modelo["m_cons"]
    nombres_vars = estado_modelo["nombres_vars"]
    columnas = estado_modelo["columnas"]
    variables_basicas = estado_modelo["variables_basicas"]
    sentido = estado_modelo["sentido"]
    coef_orig = estado_modelo["coef_fo_orig"]
    matriz_a_orig = estado_modelo["matriz_a_orig"]
    signos_orig = estado_modelo["tipo_restriccion_orig"]
    rhs_orig = estado_modelo["rhs_orig"]

    col_rhs = len(columnas)
    valores_vars = {nombre: Fraction(0) for nombre in columnas}

    for i in range(m_cons):
        vb = variables_basicas[i]
        valores_vars[vb] = normalizar_fraccion(tabla_final[i + 1][col_rhs])

    sol_decision = [normalizar_fraccion(valores_vars[nombre]) for nombre in nombres_vars]

    z_calculado_orig = normalizar_fraccion(
        sum((coef_orig[j] * sol_decision[j] for j in range(n_vars)), Fraction(0))
    )
    z_tabla_sentido = normalizar_fraccion(
        tabla_final[0][col_rhs] if sentido == "MAX" else -tabla_final[0][col_rhs]
    )

    detalles_restricciones = []
    factible_verificado = True
    for i in range(m_cons):
        lhs_val = normalizar_fraccion(
            sum((matriz_a_orig[i][j] * sol_decision[j] for j in range(n_vars)), Fraction(0))
        )
        sig = signos_orig[i]
        b_val = normalizar_fraccion(rhs_orig[i])
        if sig == "<=":
            holgura = normalizar_fraccion(b_val - lhs_val)
            cumple = lhs_val <= b_val
        elif sig == ">=":
            holgura = normalizar_fraccion(lhs_val - b_val)
            cumple = lhs_val >= b_val
        else:
            holgura = normalizar_fraccion(b_val - lhs_val)
            cumple = lhs_val == b_val

        if not cumple:
            factible_verificado = False

        detalles_restricciones.append({
            "indice": i + 1,
            "lhs": lhs_val,
            "signo": sig,
            "rhs": b_val,
            "holgura_o_exceso": holgura,
            "cumple": cumple,
        })

    no_negatividad_ok = all(x >= Fraction(0) for x in sol_decision)
    optimalidad_ok = all(tabla_final[0][j] >= Fraction(0) for j in range(len(columnas))) and all(
        tabla_final[i + 1][col_rhs] >= Fraction(0) for i in range(m_cons)
    )

    return {
        "sol_decision": dict(zip(nombres_vars, sol_decision)),
        "z_directo": z_calculado_orig,
        "z_tabla": z_tabla_sentido,
        "restricciones": detalles_restricciones,
        "no_negatividad_ok": no_negatividad_ok,
        "factible_ok": factible_verificado and no_negatividad_ok,
        "optimalidad_ok": optimalidad_ok,
    }


def ejecutar_dual_simplex(
    sentido: str,
    coef_fo: list[Fraction],
    matriz_a: list[list[Fraction]],
    signos: list[str],
    rhs: list[Fraction],
    nombres_vars: list[str] | None = None,
    max_iteraciones: int = 100,
) -> dict:
    """
    Ejecuta el método Dual Simplex exacto con Fraction y construye una explicación
    matemática detallada de 8 puntos por iteración.
    """
    ok, msg = validar_entrada_problema(sentido, coef_fo, matriz_a, signos, rhs)
    if not ok:
        return {"estado": "ERROR_ENTRADA", "mensaje": msg, "pasos": [], "solucion": None}

    modelo = construir_tabla_inicial(sentido, coef_fo, matriz_a, signos, rhs, nombres_vars)
    modelo["matriz_a_orig"] = [[normalizar_fraccion(x) for x in fila] for fila in matriz_a]
    modelo["rhs_orig"] = [normalizar_fraccion(val) for val in rhs]

    columnas = modelo["columnas"]
    variables_basicas = list(modelo["variables_basicas"])
    tabla = [[normalizar_fraccion(x) for x in fila] for fila in modelo["tabla"]]
    m_cons = modelo["m_cons"]
    n_total_cols = len(columnas)
    col_rhs = n_total_cols

    pasos: list[dict] = []

    costos_negativos = [
        f"{columnas[j]} ({formatear_fraccion(tabla[0][j])})"
        for j in range(n_total_cols)
        if tabla[0][j] < Fraction(0)
    ]

    explicacion_inicial = [
        "1. Fila saliente: Aún no se selecciona fila saliente (Tabla Inicial — Iteración 0).",
        "2. Justificación de fila: El Dual Simplex evalúa primero si la base inicial cumple factibilidad dual.",
        "3. Columna entrante: No aplica en la tabla inicial antes de verificar condiciones.",
        "4. Cálculo de razones: No aplica en la tabla inicial.",
        "5. Elemento pivote: Ninguno en la Iteración 0.",
        "6. Operaciones elementales: Transformación a forma normalizada y cálculo de costos reducidos en fila Z.",
        "7. Nueva tabla simplex: Esta es la tabla inicial (Iteración 0).",
        (
            "8. Comprobación Dual Simplex: Factibilidad dual = "
            + ("CUMPLE (todos los costos reducidos en fila Z son >= 0)."
               if modelo["es_dual_factible"]
               else f"NO CUMPLE (existen costos reducidos negativos: {', '.join(costos_negativos)}).")
        ),
    ]

    pasos.append({
        "iteracion": 0,
        "tabla": [list(fila) for fila in tabla],
        "columnas": list(columnas),
        "variables_basicas": list(variables_basicas),
        "var_entrante": "-",
        "var_saliente": "-",
        "fila_pivote": None,
        "col_pivote": None,
        "elemento_pivote": None,
        "operaciones": ["Construcción de tabla inicial y verificación de factibilidad dual."],
        "explicacion_pasos": explicacion_inicial,
        "estado_paso": "INICIAL",
    })

    if not modelo["es_dual_factible"]:
        return {
            "estado": "NO_FACTIBLE_DUALMENTE",
            "mensaje": (
                "No se puede continuar con Dual Simplex estándar: la tabla inicial no es dualmente factible "
                f"(costos reducidos negativos en: {', '.join(costos_negativos)})."
            ),
            "modelo": modelo,
            "pasos": pasos,
            "solucion": None,
        }

    for it in range(1, max_iteraciones + 1):
        # 1. Fila pivote: variable básica con RHS más negativo (< 0)
        fila_pivote = -1
        menor_rhs = Fraction(0)
        for i in range(m_cons):
            val_rhs = tabla[i + 1][col_rhs]
            if val_rhs < menor_rhs:
                menor_rhs = val_rhs
                fila_pivote = i + 1

        # Si todos los RHS >= 0 y costos reducidos >= 0 -> ÓPTIMO
        if fila_pivote == -1:
            pasos[-1]["estado_paso"] = "OPTIMO"
            pasos[-1]["fila_pivote"] = None
            pasos[-1]["col_pivote"] = None
            sol = extraer_y_verificar_solucion(modelo, tabla)
            if not sol["factible_ok"]:
                return {
                    "estado": "INFACTIBLE",
                    "mensaje": "La solución básica terminal no satisface todas las restricciones originales.",
                    "modelo": modelo,
                    "pasos": pasos,
                    "solucion": sol,
                }
            return {
                "estado": "OPTIMO",
                "mensaje": f"Solución óptima alcanzada en {it - 1} iteración(es).",
                "modelo": modelo,
                "pasos": pasos,
                "solucion": sol,
            }

        var_saliente = variables_basicas[fila_pivote - 1]
        rhs_saliente_str = formatear_fraccion(menor_rhs)

        # 2. Columna pivote: minimizar c_bar_j / |a_{r,j}| para a_{r,j} < 0
        col_pivote = -1
        menor_razon: Fraction | None = None
        razones_detalle: list[str] = []

        for j in range(n_total_cols):
            a_rj = tabla[fila_pivote][j]
            if a_rj < Fraction(0):
                c_j = tabla[0][j]
                abs_a = abs(a_rj)
                razon = normalizar_fraccion(c_j / abs_a)
                razones_detalle.append(
                    f"{columnas[j]}: ({formatear_fraccion(c_j)}) / |{formatear_fraccion(a_rj)}| = {formatear_fraccion(razon)}"
                )
                if menor_razon is None or razon < menor_razon:
                    menor_razon = razon
                    col_pivote = j

        # Sin entradas negativas en la fila pivote -> Problema primal infactible
        if col_pivote == -1 or menor_razon is None:
            expl_inf = [
                f"1. Fila saliente: Fila {fila_pivote} (variable básica '{var_saliente}').",
                f"2. Justificación de fila: '{var_saliente}' tiene RHS = {rhs_saliente_str} < 0 (inviable primal).",
                "3. Columna entrante: Ninguna (no hay coeficientes estrictamente negativos en la fila pivote).",
                "4. Cálculo de razones: No existen candidatos con a_rj < 0.",
                "5. Elemento pivote: No existe elemento pivote válido.",
                "6. Operaciones elementales: Ninguna; el procedimiento se detiene.",
                "7. Nueva tabla simplex: No se genera pivoteo posterior.",
                "8. Comprobación Dual Simplex: Factibilidad dual mantenida, pero inviabilidad primal certificada (problema INFACTIBLE).",
            ]
            pasos.append({
                "iteracion": it,
                "tabla": [list(fila) for fila in tabla],
                "columnas": list(columnas),
                "variables_basicas": list(variables_basicas),
                "var_entrante": "Ninguna",
                "var_saliente": var_saliente,
                "fila_pivote": fila_pivote,
                "col_pivote": None,
                "elemento_pivote": None,
                "operaciones": ["Sin entradas negativas en fila pivote; problema infactible."],
                "explicacion_pasos": expl_inf,
                "estado_paso": "INFACTIBLE",
            })
            return {
                "estado": "INFACTIBLE",
                "mensaje": (
                    f"Problema infactible en la iteración {it}: la variable básica '{var_saliente}' "
                    f"(fila {fila_pivote}) tiene RHS = {rhs_saliente_str} < 0 sin coeficientes negativos en su fila."
                ),
                "modelo": modelo,
                "pasos": pasos,
                "solucion": None,
            }

        var_entrante = columnas[col_pivote]
        ok_piv, msg_piv, nueva_tabla, pivote_val, ops_paso = realizar_pivoteo_gauss_jordan(
            tabla, fila_pivote, col_pivote
        )
        if not ok_piv:
            return {
                "estado": "ERROR_NUMERICO",
                "mensaje": msg_piv,
                "modelo": modelo,
                "pasos": pasos,
                "solucion": None,
            }

        variables_basicas[fila_pivote - 1] = var_entrante
        tabla = nueva_tabla

        rhs_restantes_neg = [
            f"{variables_basicas[i]} ({formatear_fraccion(tabla[i + 1][col_rhs])})"
            for i in range(m_cons)
            if tabla[i + 1][col_rhs] < Fraction(0)
        ]
        dual_ok_despues = all(tabla[0][j] >= Fraction(0) for j in range(n_total_cols))

        expl_iter = [
            f"1. Fila saliente: Fila {fila_pivote} (variable básica saliente '{var_saliente}').",
            f"2. Justificación de fila: '{var_saliente}' presenta el valor RHS más negativo ({rhs_saliente_str}).",
            f"3. Columna entrante: Columna de '{var_entrante}' (columna {col_pivote + 1}).",
            "4. Cálculo de razones: " + ("; ".join(razones_detalle) if razones_detalle else "N/A")
            + f" -> menor razón = {formatear_fraccion(menor_razon)}.",
            f"5. Elemento pivote: {formatear_fraccion(pivote_val)} en posición (Fila {fila_pivote}, Columna {var_entrante}).",
            "6. Operaciones elementales: " + " | ".join(ops_paso),
            f"7. Nueva tabla simplex: La variable '{var_entrante}' reemplaza a '{var_saliente}' en la base de la Fila {fila_pivote}.",
            (
                "8. Comprobación Dual Simplex: Factibilidad dual = "
                + ("OK (costos reducidos >= 0). " if dual_ok_despues else "ALTERADA. ")
                + (
                    f"Aún quedan RHS negativos: {', '.join(rhs_restantes_neg)} (continúa)."
                    if rhs_restantes_neg
                    else "Todos los RHS son >= 0 (factibilidad primal y optimalidad alcanzadas)."
                )
            ),
        ]

        pasos.append({
            "iteracion": it,
            "tabla": [list(fila) for fila in tabla],
            "columnas": list(columnas),
            "variables_basicas": list(variables_basicas),
            "var_entrante": var_entrante,
            "var_saliente": var_saliente,
            "fila_pivote": fila_pivote,
            "col_pivote": col_pivote,
            "elemento_pivote": pivote_val,
            "operaciones": ops_paso,
            "explicacion_pasos": expl_iter,
            "estado_paso": "INTERMEDIA",
        })

    return {
        "estado": "LIMITE_ITERACIONES",
        "mensaje": f"Se alcanzó el límite máximo de {max_iteraciones} iteraciones.",
        "modelo": modelo,
        "pasos": pasos,
        "solucion": None,
    }


OPCIONES_VARIABLES = {
    "x1, x2, x3, ...": lambda n: [f"x{i + 1}" for i in range(n)],
    "y1, y2, y3, ...": lambda n: [f"y{i + 1}" for i in range(n)],
    "z1, z2, z3, ...": lambda n: [f"z{i + 1}" for i in range(n)],
    "x, y, z, w, ...": lambda n: [
        ["x", "y", "z", "w", "u", "v"][i] if i < 6 else f"x{i + 1}" for i in range(n)
    ],
    "A, B, C, D, ...": lambda n: [
        chr(65 + i) if i < 26 else f"V{i + 1}" for i in range(n)
    ],
}


class DualSimplexSolverApp:
    """DUAL SIMPLEX SOLVER: Interfaz académica profesional con fracciones exactas."""

    PALETA = {
        "bg_app": "#F4F6F9",
        "bg_card": "#FFFFFF",
        "accent": "#1B4965",
        "accent_soft": "#E3EEF5",
        "optimo_soft": "#DCFCE7",
        "optimo_text": "#166534",
        "text_main": "#1E293B",
        "text_muted": "#475569",
        "fila_saliente": "#FDE2E4",
        "col_entrante": "#E0F2FE",
        "pivote": "#FEF08A",
    }

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("DUAL SIMPLEX SOLVER — Sistema de resolución de problemas de programación lineal mediante el método Dual Simplex")
        self.root.geometry("1260x850")
        self.root.minsize(980, 680)
        self.root.configure(bg=self.PALETA["bg_app"])

        self.resultado: dict | None = None
        self.bloques_widgets: list[tk.Frame] = []

        self.var_sentido = tk.StringVar(value="MIN")
        self.var_n_vars = tk.StringVar(value="2")
        self.var_m_cons = tk.StringVar(value="2")
        self.var_estilo_vars = tk.StringVar(value=list(OPCIONES_VARIABLES.keys())[0])
        self.var_historial = tk.StringVar(value="")

        # Listas dinámicas de celdas de entrada
        self.entries_fo: list[ttk.Entry] = []
        self.entries_a: list[list[ttk.Entry]] = []
        self.combos_signo: list[ttk.Combobox] = []
        self.entries_rhs: list[ttk.Entry] = []

        self._configurar_estilos()
        self._construir_interfaz()
        self._generar_celdas_modelo(con_datos_iniciales=True)

    def _configurar_estilos(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("App.TFrame", background=self.PALETA["bg_app"])
        style.configure("Card.TLabelframe", background=self.PALETA["bg_card"], borderwidth=1)
        style.configure(
            "Card.TLabelframe.Label",
            background=self.PALETA["bg_card"],
            foreground=self.PALETA["accent"],
            font=("Segoe UI", 10, "bold"),
        )
        style.configure("TLabel", background=self.PALETA["bg_card"], foreground=self.PALETA["text_main"], font=("Segoe UI", 9))
        style.configure("HeaderTitle.TLabel", background=self.PALETA["accent"], foreground="#FFFFFF", font=("Segoe UI", 13, "bold"))
        style.configure("HeaderSub.TLabel", background=self.PALETA["accent"], foreground="#E2E8F0", font=("Segoe UI", 9))
        style.configure("Primary.TButton", font=("Segoe UI", 9, "bold"), padding=(12, 5))
        style.configure("Nav.TButton", font=("Segoe UI", 9), padding=(8, 4))

    def _construir_interfaz(self) -> None:
        # Encabezado superior
        banner = tk.Frame(self.root, bg=self.PALETA["accent"], padx=14, pady=10)
        banner.pack(fill=tk.X)
        ttk.Label(banner, text="DUAL SIMPLEX SOLVER", style="HeaderTitle.TLabel").pack(anchor=tk.W)
        ttk.Label(
            banner,
            text="Sistema de resolución de problemas de programación lineal mediante el método Dual Simplex (Fracciones Exactas)",
            style="HeaderSub.TLabel",
        ).pack(anchor=tk.W)

        main_frame = ttk.Frame(self.root, style="App.TFrame", padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. PANEL DE ENTRADA POR CELDAS
        panel_entrada = ttk.LabelFrame(
            main_frame,
            text="1. Ingreso del Modelo Matemático (Condición de no negatividad: variables ≥ 0)",
            style="Card.TLabelframe",
            padding=8,
        )
        panel_entrada.pack(fill=tk.X, pady=(0, 8))

        fila_config = tk.Frame(panel_entrada, bg=self.PALETA["bg_card"])
        fila_config.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(fila_config, text="Optimización:").pack(side=tk.LEFT)
        ttk.Radiobutton(fila_config, text="Minimizar", variable=self.var_sentido, value="MIN").pack(side=tk.LEFT, padx=(4, 2))
        ttk.Radiobutton(fila_config, text="Maximizar", variable=self.var_sentido, value="MAX").pack(side=tk.LEFT, padx=(2, 12))

        ttk.Label(fila_config, text="Nombre de variables:").pack(side=tk.LEFT)
        combo_vars = ttk.Combobox(
            fila_config,
            textvariable=self.var_estilo_vars,
            values=list(OPCIONES_VARIABLES.keys()),
            state="readonly",
            width=18,
        )
        combo_vars.pack(side=tk.LEFT, padx=(4, 12))
        combo_vars.bind("<<ComboboxSelected>>", lambda _e: self._actualizar_nombres_variables_en_celdas())

        ttk.Label(fila_config, text="N° Variables:").pack(side=tk.LEFT)
        ttk.Entry(fila_config, textvariable=self.var_n_vars, width=5, justify=tk.CENTER).pack(side=tk.LEFT, padx=(4, 10))

        ttk.Label(fila_config, text="N° Restricciones:").pack(side=tk.LEFT)
        ttk.Entry(fila_config, textvariable=self.var_m_cons, width=5, justify=tk.CENTER).pack(side=tk.LEFT, padx=(4, 8))

        ttk.Button(
            fila_config,
            text="Generar celdas",
            style="Nav.TButton",
            command=lambda: self._generar_celdas_modelo(con_datos_iniciales=False),
        ).pack(side=tk.LEFT, padx=4)

        ttk.Label(
            fila_config,
            text="(Acepta enteros, decimales o fracciones como 1/2, -3/5)",
            foreground=self.PALETA["text_muted"],
        ).pack(side=tk.RIGHT, padx=4)

        # Contenedor de celdas para Función Objetivo
        self.frame_fo_celdas = tk.Frame(panel_entrada, bg=self.PALETA["bg_card"])
        self.frame_fo_celdas.pack(fill=tk.X, pady=(2, 6))

        # Contenedor para la matriz de Restricciones + Signo + RHS
        self.frame_rest_celdas = tk.Frame(panel_entrada, bg=self.PALETA["bg_card"])
        self.frame_rest_celdas.pack(fill=tk.X, pady=2)

        # Barra de acciones principales
        barra_acciones = tk.Frame(main_frame, bg=self.PALETA["bg_app"], pady=4)
        barra_acciones.pack(fill=tk.X)

        ttk.Button(barra_acciones, text="Resolver", style="Primary.TButton", command=self.resolver).pack(side=tk.LEFT, padx=2)
        ttk.Button(barra_acciones, text="Limpiar modelo", style="Nav.TButton", command=self.limpiar_modelo).pack(side=tk.LEFT, padx=2)
        ttk.Button(barra_acciones, text="Reiniciar", style="Nav.TButton", command=self.reiniciar).pack(side=tk.LEFT, padx=2)
        ttk.Button(barra_acciones, text="Exportar resultados", style="Nav.TButton", command=self.exportar_resultados).pack(side=tk.LEFT, padx=(8, 2))

        ttk.Label(barra_acciones, text="Historial de iteraciones:", background=self.PALETA["bg_app"]).pack(side=tk.LEFT, padx=(14, 4))
        self.combo_historial = ttk.Combobox(barra_acciones, textvariable=self.var_historial, state="readonly", width=32)
        self.combo_historial.pack(side=tk.LEFT, padx=2)
        self.combo_historial.bind("<<ComboboxSelected>>", self._desplazar_a_iteracion)

        self.lbl_estado = ttk.Label(
            barra_acciones,
            text="Estado: Listo",
            background=self.PALETA["bg_app"],
            font=("Segoe UI", 9, "bold"),
        )
        self.lbl_estado.pack(side=tk.RIGHT, padx=6)

        # Leyenda de colores
        leyenda = tk.Frame(main_frame, bg=self.PALETA["bg_card"], padx=8, pady=4)
        leyenda.pack(fill=tk.X, pady=(0, 6))
        for texto_leg, color_bg in [
            ("Fila saliente", self.PALETA["fila_saliente"]),
            ("Columna entrante", self.PALETA["col_entrante"]),
            ("Elemento pivote", self.PALETA["pivote"]),
            ("Tabla Óptima / Final", self.PALETA["optimo_soft"]),
        ]:
            chip = tk.Label(
                leyenda,
                text=f"  {texto_leg}  ",
                bg=color_bg,
                fg=self.PALETA["text_main"],
                font=("Segoe UI", 8, "bold"),
                relief=tk.SOLID,
                bd=1,
            )
            chip.pack(side=tk.LEFT, padx=(0, 10))

        # Zona dividida: Procedimiento completo (izquierda) y Resultados finales (derecha)
        paned = ttk.PanedWindow(main_frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        panel_proc = ttk.LabelFrame(
            paned,
            text="2. Todas las Iteraciones (Tabla Inicial, Iteraciones Intermedias y Tabla Óptima / Final)",
            style="Card.TLabelframe",
            padding=8,
        )
        paned.add(panel_proc, weight=3)

        self.canvas_proc = tk.Canvas(panel_proc, bg=self.PALETA["bg_card"], highlightthickness=0)
        scroll_proc_y = ttk.Scrollbar(panel_proc, orient=tk.VERTICAL, command=self.canvas_proc.yview)
        self.canvas_proc.configure(yscrollcommand=scroll_proc_y.set)
        scroll_proc_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas_proc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.frame_iteraciones = tk.Frame(self.canvas_proc, bg=self.PALETA["bg_card"])
        self.win_iteraciones = self.canvas_proc.create_window((0, 0), window=self.frame_iteraciones, anchor="nw")
        self.frame_iteraciones.bind("<Configure>", self._on_frame_iteraciones_configure)
        self.canvas_proc.bind("<Configure>", self._on_canvas_proc_configure)
        self.canvas_proc.bind_all("<MouseWheel>", self._on_mousewheel)

        panel_res = ttk.LabelFrame(
            paned,
            text="3. Resultados Finales y Verificación",
            style="Card.TLabelframe",
            padding=8,
        )
        paned.add(panel_res, weight=2)

        self.txt_resultados = tk.Text(
            panel_res,
            wrap=tk.WORD,
            font=("Consolas", 10),
            bg="#FAFBFD",
            fg=self.PALETA["text_main"],
            relief=tk.SOLID,
            borderwidth=1,
            padx=8,
            pady=8,
        )
        self.txt_resultados.pack(fill=tk.BOTH, expand=True)

    def _on_frame_iteraciones_configure(self, _event=None) -> None:
        self.canvas_proc.configure(scrollregion=self.canvas_proc.bbox("all"))

    def _on_canvas_proc_configure(self, event) -> None:
        self.canvas_proc.itemconfig(self.win_iteraciones, width=event.width)

    def _on_mousewheel(self, event) -> None:
        if self.canvas_proc.winfo_exists():
            self.canvas_proc.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _obtener_nombres_variables(self, n_vars: int) -> list[str]:
        generador = OPCIONES_VARIABLES.get(
            self.var_estilo_vars.get(),
            OPCIONES_VARIABLES["x1, x2, x3, ..."],
        )
        return generador(n_vars)

    def _generar_celdas_modelo(self, con_datos_iniciales: bool = False) -> None:
        try:
            n_vars = int(self.var_n_vars.get().strip())
            m_cons = int(self.var_m_cons.get().strip())
            if n_vars < 1 or m_cons < 1 or n_vars > 15 or m_cons > 15:
                messagebox.showwarning("Rango inválido", "Ingrese un número de variables y restricciones entre 1 y 15.")
                return
        except ValueError:
            messagebox.showerror("Error", "N° Variables y N° Restricciones deben ser números enteros.")
            return

        prev_fo = [e.get() for e in self.entries_fo]
        prev_a = [[cell.get() for cell in fila] for fila in self.entries_a]
        prev_sig = [cb.get() for cb in self.combos_signo]
        prev_rhs = [e.get() for e in self.entries_rhs]

        for w in self.frame_fo_celdas.winfo_children():
            w.destroy()
        for w in self.frame_rest_celdas.winfo_children():
            w.destroy()

        self.entries_fo = []
        self.entries_a = []
        self.combos_signo = []
        self.entries_rhs = []

        nombres_vars = self._obtener_nombres_variables(n_vars)

        # --- Fila de Función Objetivo por celdas ---
        tk.Label(
            self.frame_fo_celdas,
            text="Función Objetivo  Z =",
            bg=self.PALETA["bg_card"],
            fg=self.PALETA["accent"],
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, padx=(2, 8), pady=2, sticky="w")

        for j in range(n_vars):
            col_base = 1 + j * 2
            entry_c = ttk.Entry(self.frame_fo_celdas, width=8, justify=tk.CENTER, font=("Consolas", 10))
            if con_datos_iniciales and n_vars == 2:
                val_def = ["2", "3"][j]
            elif j < len(prev_fo) and prev_fo[j].strip():
                val_def = prev_fo[j]
            else:
                val_def = "0"
            entry_c.insert(0, val_def)
            entry_c.grid(row=0, column=col_base, padx=(2, 2), pady=2)
            self.entries_fo.append(entry_c)

            sufijo = f" {nombres_vars[j]}  +" if j < n_vars - 1 else f" {nombres_vars[j]}"
            lbl_v = tk.Label(
                self.frame_fo_celdas,
                text=sufijo,
                bg=self.PALETA["bg_card"],
                fg=self.PALETA["text_main"],
                font=("Consolas", 10, "bold"),
            )
            lbl_v.grid(row=0, column=col_base + 1, padx=(0, 4), pady=2)

        # --- Matriz de Restricciones por celdas ---
        tk.Label(
            self.frame_rest_celdas,
            text="Restricción",
            bg=self.PALETA["accent_soft"],
            fg=self.PALETA["accent"],
            font=("Segoe UI", 9, "bold"),
            padx=8,
            pady=3,
        ).grid(row=0, column=0, padx=2, pady=2, sticky="nsew")

        for j, nombre_v in enumerate(nombres_vars):
            tk.Label(
                self.frame_rest_celdas,
                text=nombre_v,
                bg=self.PALETA["accent_soft"],
                fg=self.PALETA["accent"],
                font=("Consolas", 9, "bold"),
                padx=8,
                pady=3,
            ).grid(row=0, column=j + 1, padx=2, pady=2, sticky="nsew")

        tk.Label(
            self.frame_rest_celdas,
            text="Signo",
            bg=self.PALETA["accent_soft"],
            fg=self.PALETA["accent"],
            font=("Segoe UI", 9, "bold"),
            padx=6,
            pady=3,
        ).grid(row=0, column=n_vars + 1, padx=2, pady=2, sticky="nsew")

        tk.Label(
            self.frame_rest_celdas,
            text="RHS",
            bg=self.PALETA["accent_soft"],
            fg=self.PALETA["accent"],
            font=("Segoe UI", 9, "bold"),
            padx=8,
            pady=3,
        ).grid(row=0, column=n_vars + 2, padx=2, pady=2, sticky="nsew")

        datos_ej_a = [["1", "2"], ["2", "1"]]
        datos_ej_sig = [">=", ">="]
        datos_ej_rhs = ["4", "5"]

        for i in range(m_cons):
            tk.Label(
                self.frame_rest_celdas,
                text=f"R{i + 1}:",
                bg=self.PALETA["bg_card"],
                fg=self.PALETA["text_muted"],
                font=("Segoe UI", 9, "bold"),
            ).grid(row=i + 1, column=0, padx=4, pady=2)

            fila_entries: list[ttk.Entry] = []
            for j in range(n_vars):
                cell = ttk.Entry(self.frame_rest_celdas, width=8, justify=tk.CENTER, font=("Consolas", 10))
                if con_datos_iniciales and n_vars == 2 and m_cons == 2:
                    val_a = datos_ej_a[i][j]
                elif i < len(prev_a) and j < len(prev_a[i]) and prev_a[i][j].strip():
                    val_a = prev_a[i][j]
                else:
                    val_a = "0"
                cell.insert(0, val_a)
                cell.grid(row=i + 1, column=j + 1, padx=2, pady=2)
                fila_entries.append(cell)
            self.entries_a.append(fila_entries)

            cb_sig = ttk.Combobox(
                self.frame_rest_celdas,
                values=["<=", ">=", "="],
                state="readonly",
                width=4,
                justify=tk.CENTER,
                font=("Consolas", 10),
            )
            if con_datos_iniciales and m_cons == 2:
                cb_sig.set(datos_ej_sig[i])
            elif i < len(prev_sig) and prev_sig[i] in ("<=", ">=", "="):
                cb_sig.set(prev_sig[i])
            else:
                cb_sig.set(">=")
            cb_sig.grid(row=i + 1, column=n_vars + 1, padx=4, pady=2)
            self.combos_signo.append(cb_sig)

            cell_rhs = ttk.Entry(self.frame_rest_celdas, width=9, justify=tk.CENTER, font=("Consolas", 10))
            if con_datos_iniciales and m_cons == 2:
                val_b = datos_ej_rhs[i]
            elif i < len(prev_rhs) and prev_rhs[i].strip():
                val_b = prev_rhs[i]
            else:
                val_b = "0"
            cell_rhs.insert(0, val_b)
            cell_rhs.grid(row=i + 1, column=n_vars + 2, padx=2, pady=2)
            self.entries_rhs.append(cell_rhs)

        self.reiniciar()

    def _actualizar_nombres_variables_en_celdas(self) -> None:
        self._generar_celdas_modelo(con_datos_iniciales=False)

    def limpiar_modelo(self) -> None:
        for e in self.entries_fo:
            e.delete(0, tk.END)
            e.insert(0, "0")
        for fila in self.entries_a:
            for cell in fila:
                cell.delete(0, tk.END)
                cell.insert(0, "0")
        for cb in self.combos_signo:
            cb.set(">=")
        for e_rhs in self.entries_rhs:
            e_rhs.delete(0, tk.END)
            e_rhs.insert(0, "0")
        self.reiniciar()

    def reiniciar(self) -> None:
        self.resultado = None
        self.combo_historial["values"] = ()
        self.var_historial.set("")
        self.lbl_estado.config(text="Estado: Listo")
        self.bloques_widgets = []
        for w in self.frame_iteraciones.winfo_children():
            w.destroy()
        self.txt_resultados.delete("1.0", tk.END)
        self.txt_resultados.insert(
            "1.0",
            "Complete los valores en las celdas y pulse 'Resolver' para visualizar la Tabla Inicial, todas las iteraciones y la Tabla Óptima / Final.",
        )

    def _leer_celdas_modelo(self) -> tuple[bool, str, dict | None]:
        try:
            sentido = self.var_sentido.get().strip().upper()
            n_vars = len(self.entries_fo)
            nombres_vars = self._obtener_nombres_variables(n_vars)
            coef_fo = [parsear_numero_exacto(e.get()) for e in self.entries_fo]

            matriz_a: list[list[Fraction]] = []
            signos: list[str] = []
            rhs: list[Fraction] = []

            for i, fila_entries in enumerate(self.entries_a):
                matriz_a.append([parsear_numero_exacto(cell.get()) for cell in fila_entries])
                signos.append(self.combos_signo[i].get().strip())
                rhs.append(parsear_numero_exacto(self.entries_rhs[i].get()))

            return True, "OK", {
                "sentido": sentido,
                "nombres_vars": nombres_vars,
                "coef_fo": coef_fo,
                "matriz_a": matriz_a,
                "signos": signos,
                "rhs": rhs,
            }
        except ZeroDivisionError:
            return False, "No se permite división entre cero en fracciones ingresadas.", None
        except ValueError as err:
            return False, f"Error en las celdas ingresadas: {err}", None

    def resolver(self) -> None:
        try:
            ok, msg, datos = self._leer_celdas_modelo()
            if not ok or datos is None:
                messagebox.showerror("Error de validación", msg)
                return

            self.resultado = ejecutar_dual_simplex(
                sentido=datos["sentido"],
                coef_fo=datos["coef_fo"],
                matriz_a=datos["matriz_a"],
                signos=datos["signos"],
                rhs=datos["rhs"],
                nombres_vars=datos["nombres_vars"],
            )

            if self.resultado["estado"] == "ERROR_ENTRADA":
                messagebox.showerror("Error de entrada", self.resultado["mensaje"])
                return

            self._renderizar_todas_las_iteraciones()
            self._renderizar_resultados_finales()
        except Exception as exc:
            messagebox.showerror("Error al resolver", f"Ocurrió un error inesperado:\n{type(exc).__name__}: {exc}")

    def _obtener_subtitulo_paso(self, paso: dict, idx: int, total_pasos: int) -> str:
        estado_global = self.resultado["estado"] if self.resultado else ""
        if idx == 0:
            return "TABLA INICIAL — Iteración 0"
        if idx == total_pasos - 1:
            if estado_global == "OPTIMO":
                return f"TABLA ÓPTIMA / FINAL — Iteración {paso['iteracion']}"
            return f"TABLA FINAL ({estado_global}) — Iteración {paso['iteracion']}"
        return f"Iteración {paso['iteracion']}"

    def _renderizar_todas_las_iteraciones(self) -> None:
        for w in self.frame_iteraciones.winfo_children():
            w.destroy()
        self.bloques_widgets = []

        if not self.resultado or not self.resultado["pasos"]:
            return

        pasos = self.resultado["pasos"]
        total_pasos = len(pasos)
        etiquetas_historial = []

        self.lbl_estado.config(
            text=f"Total iteraciones: {max(0, total_pasos - 1)}  |  Estado: {self.resultado['estado']}"
        )

        for idx, p in enumerate(pasos):
            subtitulo = self._obtener_subtitulo_paso(p, idx, total_pasos)
            etiquetas_historial.append(subtitulo)
            es_tabla_optima = (idx == total_pasos - 1 and self.resultado["estado"] == "OPTIMO")
            bloque = self._agregar_bloque_iteracion(p, subtitulo, es_tabla_optima)
            self.bloques_widgets.append(bloque)

        self.combo_historial["values"] = etiquetas_historial
        if etiquetas_historial:
            self.var_historial.set(etiquetas_historial[-1])

        self.canvas_proc.update_idletasks()
        self.canvas_proc.yview_moveto(0.0)

    def _desplazar_a_iteracion(self, _event=None) -> None:
        sel = self.var_historial.get()
        valores = list(self.combo_historial["values"])
        if sel not in valores or not self.bloques_widgets:
            return
        idx = valores.index(sel)
        bloque = self.bloques_widgets[idx]
        self.canvas_proc.update_idletasks()
        altura_total = max(1, self.frame_iteraciones.winfo_height())
        y_pos = bloque.winfo_y() / altura_total
        self.canvas_proc.yview_moveto(y_pos)

    def _agregar_bloque_iteracion(self, paso: dict, subtitulo: str, es_tabla_optima: bool) -> tk.Frame:
        bloque = tk.Frame(
            self.frame_iteraciones,
            bg=self.PALETA["bg_card"],
            relief=tk.GROOVE,
            bd=2 if es_tabla_optima else 1,
            padx=8,
            pady=8,
        )
        bloque.pack(fill=tk.X, pady=(0, 12))

        detalle_pivote = f"  |  Saliente: {paso['var_saliente']}  |  Entrante: {paso['var_entrante']}"
        if paso["elemento_pivote"] is not None:
            detalle_pivote += f"  |  Pivote: {formatear_fraccion(paso['elemento_pivote'])}"

        bg_titulo = self.PALETA["optimo_soft"] if es_tabla_optima else self.PALETA["accent_soft"]
        fg_titulo = self.PALETA["optimo_text"] if es_tabla_optima else self.PALETA["accent"]

        tk.Label(
            bloque,
            text=subtitulo + detalle_pivote,
            bg=bg_titulo,
            fg=fg_titulo,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
            padx=8,
            pady=5,
        ).pack(fill=tk.X, pady=(0, 6))

        encabezados = ["Base"] + paso["columnas"] + ["RHS"]
        tabla = paso["tabla"]
        vb_list = paso["variables_basicas"]
        fila_piv = paso["fila_pivote"]
        col_piv = paso["col_pivote"]

        grid_frame = tk.Frame(bloque, bg="#CBD5E1", bd=1)
        grid_frame.pack(fill=tk.X, pady=(0, 8))

        for c_idx, col_name in enumerate(encabezados):
            bg_h = self.PALETA["accent"]
            if col_piv is not None and c_idx == col_piv + 1:
                bg_h = "#0369A1"
            lbl_h = tk.Label(
                grid_frame,
                text=col_name,
                bg=bg_h,
                fg="#FFFFFF",
                font=("Segoe UI", 9, "bold"),
                padx=8,
                pady=4,
            )
            lbl_h.grid(row=0, column=c_idx, sticky="nsew", padx=1, pady=1)
            grid_frame.columnconfigure(c_idx, weight=1)

        filas_etiquetas = ["Fila Z"] + list(vb_list)
        for r_idx, etiqueta in enumerate(filas_etiquetas, start=1):
            es_fila_saliente = fila_piv is not None and r_idx == fila_piv

            bg_base = self.PALETA["fila_saliente"] if es_fila_saliente else "#F8FAFC"
            tk.Label(
                grid_frame,
                text=etiqueta,
                bg=bg_base,
                fg=self.PALETA["text_main"],
                font=("Consolas", 10, "bold"),
                padx=8,
                pady=4,
                anchor="center",
            ).grid(row=r_idx, column=0, sticky="nsew", padx=1, pady=1)

            for c_data_idx, val_frac in enumerate(tabla[r_idx - 1]):
                col_tree_idx = c_data_idx + 1
                es_col_entrante = col_piv is not None and c_data_idx == col_piv

                if es_fila_saliente and es_col_entrante:
                    bg_celda = self.PALETA["pivote"]
                elif es_fila_saliente:
                    bg_celda = self.PALETA["fila_saliente"]
                elif es_col_entrante:
                    bg_celda = self.PALETA["col_entrante"]
                elif es_tabla_optima and r_idx > 1 and c_data_idx == len(paso["columnas"]):
                    bg_celda = self.PALETA["optimo_soft"]
                else:
                    bg_celda = "#FFFFFF"

                tk.Label(
                    grid_frame,
                    text=formatear_fraccion(val_frac),
                    bg=bg_celda,
                    fg=self.PALETA["text_main"],
                    font=("Consolas", 10, "bold" if bg_celda != "#FFFFFF" else "normal"),
                    padx=8,
                    pady=4,
                    anchor="center",
                ).grid(row=r_idx, column=col_tree_idx, sticky="nsew", padx=1, pady=1)

        tk.Label(
            bloque,
            text="Explicación matemática de la iteración:",
            bg=self.PALETA["bg_card"],
            fg=self.PALETA["text_main"],
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(2, 2))

        for linea_expl in paso["explicacion_pasos"]:
            tk.Label(
                bloque,
                text=linea_expl,
                bg=self.PALETA["bg_card"],
                fg=self.PALETA["text_main"],
                font=("Segoe UI", 9),
                justify=tk.LEFT,
                anchor="w",
                wraplength=680,
            ).pack(fill=tk.X, padx=6, pady=1)

        return bloque

    def _renderizar_resultados_finales(self) -> None:
        self.txt_resultados.delete("1.0", tk.END)
        if not self.resultado:
            return

        estado = self.resultado["estado"]
        pasos = self.resultado["pasos"]
        total_iters = max(0, len(pasos) - 1)
        modelo = self.resultado.get("modelo", {})
        sentido = modelo.get("sentido", "-")

        lineas = [
            "========================================",
            "RESUMEN DE RESULTADOS — DUAL SIMPLEX",
            "========================================",
            f"Estado de la solución : {estado}",
            f"Sentido de FO         : {sentido}",
            f"Total de iteraciones  : {total_iters}",
            f"Diagnóstico          : {self.resultado['mensaje']}",
            "",
        ]

        sol = self.resultado.get("solucion")
        if estado == "OPTIMO" and sol:
            lineas.append("--- VALORES ÓPTIMOS DE VARIABLES ---")
            for var_nombre, val_f in sol["sol_decision"].items():
                lineas.append(f"  {var_nombre} = {formatear_fraccion(val_f)}")

            lineas.append("")
            lineas.append("--- VALOR ÓPTIMO DE LA FUNCIÓN OBJETIVO ---")
            lineas.append(f"  Z ({sentido}) = {formatear_fraccion(sol['z_directo'])}  [Tabla: {formatear_fraccion(sol['z_tabla'])}]")

            lineas.append("")
            lineas.append("--- VERIFICACIÓN DE RESTRICCIONES ---")
            for r in sol["restricciones"]:
                marca = "CUMPLE" if r["cumple"] else "NO CUMPLE"
                lineas.append(
                    f"  R{r['indice']}: {formatear_fraccion(r['lhs'])} {r['signo']} {formatear_fraccion(r['rhs'])} "
                    f"| Holgura/Exceso = {formatear_fraccion(r['holgura_o_exceso'])} | {marca}"
                )

            lineas.append("")
            lineas.append("--- COMPROBACIONES FINALES ---")
            lineas.append(f"  No negatividad (x ≥ 0) : {'VERIFICADA' if sol['no_negatividad_ok'] else 'FALLA'}")
            lineas.append(f"  Factibilidad primal    : {'VERIFICADA' if sol['factible_ok'] else 'FALLA'}")
            lineas.append(f"  Optimalidad           : {'VERIFICADA' if sol['optimalidad_ok'] else 'FALLA'}")
        else:
            lineas.append("--- CONDICIÓN ESPECIAL / SIN ÓPTIMO DIRECTO ---")
            if estado == "INFACTIBLE":
                lineas.append("  El problema es INFACTIBLE: no existe región factible que cumpla simultáneamente todas las restricciones.")
            elif estado == "NO_FACTIBLE_DUALMENTE":
                lineas.append("  La base inicial no cumple factibilidad dual (existen costos reducidos negativos en la fila Z).")
                lineas.append("  Revise la formulación o aplique un método de fase inicial / simplex primal según corresponda.")
            else:
                lineas.append("  No se puede certificar una solución óptima bajo las condiciones actuales.")

        self.txt_resultados.insert("1.0", "\n".join(lineas))

    def _construir_reporte_texto(self) -> str:
        partes = [self.txt_resultados.get("1.0", tk.END).strip(), "\n\n================ DETALLE DE ITERACIONES ================"]
        if self.resultado:
            total = len(self.resultado["pasos"])
            for idx, p in enumerate(self.resultado["pasos"]):
                subt = self._obtener_subtitulo_paso(p, idx, total)
                partes.append(f"\n--- {subt} ---")
                enc = ["Base"] + p["columnas"] + ["RHS"]
                partes.append(" | ".join(enc))
                filas_et = ["Z"] + p["variables_basicas"]
                for idx_f, et in enumerate(filas_et):
                    vals = [formatear_fraccion(x) for x in p["tabla"][idx_f]]
                    partes.append(" | ".join([et] + vals))
                partes.extend(p["explicacion_pasos"])
        return "\n".join(partes)

    def exportar_resultados(self) -> None:
        if not self.resultado:
            messagebox.showwarning("Sin resultados", "Primero resuelva un problema para exportar los resultados.")
            return

        ruta = filedialog.asksaveasfilename(
            title="Exportar resultados de Dual Simplex Solver",
            defaultextension=".xlsx",
            filetypes=[
                ("Libro de Excel (*.xlsx)", "*.xlsx"),
                ("Archivo de texto / reporte (*.txt)", "*.txt"),
                ("Archivo CSV (tablas) (*.csv)", "*.csv"),
                ("Documento PDF (*.pdf)", "*.pdf"),
            ],
        )
        if not ruta:
            return

        destino = Path(ruta)
        ext = destino.suffix.lower()

        try:
            if ext == ".xlsx":
                try:
                    import openpyxl  # noqa: F401
                except ImportError:
                    txt_alt = destino.with_suffix(".txt")
                    txt_alt.write_text(self._construir_reporte_texto(), encoding="utf-8")
                    messagebox.showinfo(
                        "Exportado como TXT",
                        f"'openpyxl' no está instalado; se guardó el reporte completo en:\n{txt_alt}\n\n"
                        "Para habilitar Excel (.xlsx), ejecute en terminal: python -m pip install openpyxl",
                    )
                    return

                self._generar_excel_profesional(destino)
                messagebox.showinfo(
                    "Exportación exitosa",
                    f"Libro de Excel generado con 2 hojas ('Resumen Final' e 'Iteraciones y Explicacion') en:\n{destino}",
                )

            elif ext == ".csv":
                with destino.open("w", newline="", encoding="utf-8") as f_csv:
                    writer = csv.writer(f_csv)
                    total = len(self.resultado["pasos"])
                    for idx, p in enumerate(self.resultado["pasos"]):
                        writer.writerow([self._obtener_subtitulo_paso(p, idx, total)])
                        writer.writerow(["Base"] + p["columnas"] + ["RHS"])
                        filas_et = ["Z"] + p["variables_basicas"]
                        for idx_f, et in enumerate(filas_et):
                            writer.writerow([et] + [formatear_fraccion(x) for x in p["tabla"][idx_f]])
                        writer.writerow([])
                messagebox.showinfo("Exportación exitosa", f"Tablas exportadas en:\n{destino}")

            elif ext == ".pdf":
                try:
                    from reportlab.lib.pagesizes import letter  # type: ignore
                    from reportlab.pdfgen import canvas  # type: ignore
                except ImportError:
                    txt_alt = destino.with_suffix(".txt")
                    txt_alt.write_text(self._construir_reporte_texto(), encoding="utf-8")
                    messagebox.showinfo(
                        "Exportado como TXT",
                        f"'reportlab' no está instalado; se guardó el reporte completo en:\n{txt_alt}",
                    )
                    return

                c = canvas.Canvas(str(destino), pagesize=letter)
                _, height = letter
                y = height - 45
                for linea in self._construir_reporte_texto().splitlines():
                    if y < 45:
                        c.showPage()
                        y = height - 45
                    c.setFont("Helvetica", 9)
                    c.drawString(40, y, linea[:115])
                    y -= 13
                c.save()
                messagebox.showinfo("Exportación exitosa", f"PDF guardado en:\n{destino}")

            else:
                destino.write_text(self._construir_reporte_texto(), encoding="utf-8")
                messagebox.showinfo("Exportación exitosa", f"Reporte guardado en:\n{destino}")

        except OSError as err:
            messagebox.showerror("Error al exportar", f"No se pudo guardar el archivo:\n{err}")

    def _generar_excel_profesional(self, destino: Path) -> None:
        """
        Genera un archivo .xlsx con dos hojas estilizadas:
        1) 'Resumen Final': diagnóstico, variables óptimas, valor Z y verificación de restricciones.
        2) 'Iteraciones y Explicacion': todas las tablas simplex resaltadas y sus 8 pasos explicativos.
        """
        import openpyxl  # type: ignore
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # type: ignore
        from openpyxl.utils import get_column_letter  # type: ignore

        assert self.resultado is not None
        wb = openpyxl.Workbook()

        fill_banner = PatternFill(start_color="1B4965", end_color="1B4965", fill_type="solid")
        fill_subhdr = PatternFill(start_color="2C5E7A", end_color="2C5E7A", fill_type="solid")
        fill_sec = PatternFill(start_color="E3EEF5", end_color="E3EEF5", fill_type="solid")
        fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        fill_saliente = PatternFill(start_color="FDE2E4", end_color="FDE2E4", fill_type="solid")
        fill_entrante = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
        fill_pivote = PatternFill(start_color="FEF08A", end_color="FEF08A", fill_type="solid")
        fill_optimo = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
        fill_alerta = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")

        font_banner = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
        font_subbanner = Font(name="Calibri", size=10, italic=True, color="E2E8F0")
        font_tbl_hdr = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        font_sec = Font(name="Calibri", size=11, bold=True, color="1B4965")
        font_optimo_hdr = Font(name="Calibri", size=11, bold=True, color="166534")
        font_bold = Font(name="Calibri", size=10, bold=True, color="1E293B")
        font_regular = Font(name="Calibri", size=10, bold=False, color="1E293B")
        font_expl = Font(name="Calibri", size=9, bold=False, color="334155")

        thin_side = Side(border_style="thin", color="CBD5E1")
        med_navy = Side(border_style="medium", color="1B4965")
        borde_celda = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
        borde_encabezado = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)

        align_center = Alignment(horizontal="center", vertical="center")
        align_left = Alignment(horizontal="left", vertical="center", wrap_text=True)

        # HOJA 1: RESUMEN FINAL
        ws_res = wb.active
        ws_res.title = "Resumen Final"
        ws_res.views.sheetView[0].showGridLines = True

        ws_res.merge_cells("A1:F1")
        ws_res["A1"] = "DUAL SIMPLEX SOLVER — REPORTE DE RESULTADOS FINALES"
        ws_res["A1"].font = font_banner
        ws_res["A1"].fill = fill_banner
        ws_res["A1"].alignment = align_left
        ws_res.row_dimensions[1].height = 28

        ws_res.merge_cells("A2:F2")
        ws_res["A2"] = "Programación Lineal — Resolución exacta mediante aritmética racional (Fraction)"
        ws_res["A2"].font = font_subbanner
        ws_res["A2"].fill = fill_banner
        ws_res["A2"].alignment = align_left
        ws_res.row_dimensions[2].height = 20

        estado = self.resultado["estado"]
        pasos = self.resultado["pasos"]
        total_iters = max(0, len(pasos) - 1)
        modelo = self.resultado.get("modelo", {})
        sentido = modelo.get("sentido", "-")

        fila = 4
        ws_res.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=6)
        ws_res.cell(fila, 1, "1. DIAGNÓSTICO GENERAL DEL MODELO").font = font_sec
        ws_res.cell(fila, 1).fill = fill_sec
        ws_res.row_dimensions[fila].height = 22
        fila += 1

        datos_diag = [
            ("Estado de la solución", estado),
            ("Tipo de optimización", "Minimización (MIN)" if sentido == "MIN" else "Maximización (MAX)"),
            ("Total de iteraciones", str(total_iters)),
            ("Mensaje del motor", self.resultado["mensaje"]),
        ]
        for etiqueta, valor in datos_diag:
            c_lbl = ws_res.cell(fila, 1, etiqueta)
            c_lbl.font = font_bold
            c_lbl.fill = fill_zebra
            c_lbl.border = borde_celda
            c_lbl.alignment = align_left

            ws_res.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=6)
            c_val = ws_res.cell(fila, 2, valor)
            c_val.font = font_bold if etiqueta == "Estado de la solución" else font_regular
            c_val.alignment = align_left
            for col_i in range(2, 7):
                ws_res.cell(fila, col_i).border = borde_celda
                if etiqueta == "Estado de la solución":
                    ws_res.cell(fila, col_i).fill = fill_optimo if estado == "OPTIMO" else fill_alerta
            ws_res.row_dimensions[fila].height = 22
            fila += 1

        sol = self.resultado.get("solucion")
        fila += 1

        if estado == "OPTIMO" and sol:
            ws_res.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=6)
            ws_res.cell(fila, 1, "2. SOLUCIÓN ÓPTIMA (VARIABLES DE DECISIÓN Y FUNCIÓN OBJETIVO)").font = font_sec
            ws_res.cell(fila, 1).fill = fill_sec
            ws_res.row_dimensions[fila].height = 22
            fila += 1

            enc_vars = ["Elemento", "Valor Exacto (Fracción)", "Aproximación Decimal", "Tipo", "", ""]
            ws_res.merge_cells(start_row=fila, start_column=4, end_row=fila, end_column=6)
            for col_i in range(1, 7):
                cell_h = ws_res.cell(fila, col_i, enc_vars[col_i - 1] if col_i <= 4 else "")
                cell_h.font = font_tbl_hdr
                cell_h.fill = fill_subhdr
                cell_h.alignment = align_center
                cell_h.border = borde_encabezado
            ws_res.row_dimensions[fila].height = 22
            fila += 1

            for nombre_v, val_frac in sol["sol_decision"].items():
                ws_res.merge_cells(start_row=fila, start_column=4, end_row=fila, end_column=6)
                c1 = ws_res.cell(fila, 1, nombre_v)
                c2 = ws_res.cell(fila, 2, formatear_fraccion(val_frac))
                c3 = ws_res.cell(fila, 3, round(float(val_frac), 6))
                c4 = ws_res.cell(fila, 4, "Variable de decisión")
                c1.font = font_bold
                c2.font = font_bold
                c3.font = font_regular
                c4.font = font_regular
                c1.alignment = align_center
                c2.alignment = align_center
                c3.alignment = align_center
                c4.alignment = align_center
                c3.number_format = "0.0000"
                for col_i in range(1, 7):
                    ws_res.cell(fila, col_i).border = borde_celda
                ws_res.row_dimensions[fila].height = 20
                fila += 1

            z_opt = sol["z_directo"]
            ws_res.merge_cells(start_row=fila, start_column=4, end_row=fila, end_column=6)
            ws_res.cell(fila, 1, f"Z óptimo ({sentido})")
            ws_res.cell(fila, 2, formatear_fraccion(z_opt))
            c3_z = ws_res.cell(fila, 3, round(float(z_opt), 6))
            ws_res.cell(fila, 4, "Valor óptimo de la Función Objetivo")
            c3_z.number_format = "0.0000"
            for col_i in range(1, 7):
                cell_z = ws_res.cell(fila, col_i)
                cell_z.font = font_bold
                cell_z.fill = fill_optimo
                cell_z.border = borde_celda
                cell_z.alignment = align_center
            ws_res.row_dimensions[fila].height = 22
            fila += 2

            ws_res.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=6)
            ws_res.cell(fila, 1, "3. VERIFICACIÓN MATEMÁTICA DE RESTRICCIONES Y CONDICIONES").font = font_sec
            ws_res.cell(fila, 1).fill = fill_sec
            ws_res.row_dimensions[fila].height = 22
            fila += 1

            enc_rest = ["Restricción", "Lado Izquierdo (LHS)", "Signo", "Lado Derecho (RHS)", "Holgura / Exceso", "Estado"]
            for col_i, txt_h in enumerate(enc_rest, start=1):
                ch = ws_res.cell(fila, col_i, txt_h)
                ch.font = font_tbl_hdr
                ch.fill = fill_subhdr
                ch.alignment = align_center
                ch.border = borde_encabezado
            ws_res.row_dimensions[fila].height = 22
            fila += 1

            for r_info in sol["restricciones"]:
                cumple_txt = "CUMPLE" if r_info["cumple"] else "NO CUMPLE"
                valores_r = [
                    f"R{r_info['indice']}",
                    formatear_fraccion(r_info["lhs"]),
                    r_info["signo"],
                    formatear_fraccion(r_info["rhs"]),
                    formatear_fraccion(r_info["holgura_o_exceso"]),
                    cumple_txt,
                ]
                for col_i, val_cell in enumerate(valores_r, start=1):
                    c_r = ws_res.cell(fila, col_i, val_cell)
                    c_r.font = font_bold if col_i in (1, 6) else font_regular
                    c_r.alignment = align_center
                    c_r.border = borde_celda
                    if col_i == 6:
                        c_r.fill = fill_optimo if r_info["cumple"] else fill_alerta
                ws_res.row_dimensions[fila].height = 20
                fila += 1

            fila += 1
            checks = [
                ("No negatividad (variables >= 0)", sol["no_negatividad_ok"]),
                ("Factibilidad primal", sol["factible_ok"]),
                ("Optimalidad dual y primal", sol["optimalidad_ok"]),
            ]
            for nombre_chk, ok_chk in checks:
                ws_res.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=4)
                c_chk = ws_res.cell(fila, 1, nombre_chk)
                c_chk.font = font_bold
                c_chk.fill = fill_zebra
                c_chk.alignment = align_left
                for col_i in range(1, 5):
                    ws_res.cell(fila, col_i).border = borde_celda

                ws_res.merge_cells(start_row=fila, start_column=5, end_row=fila, end_column=6)
                c_st = ws_res.cell(fila, 5, "VERIFICADA" if ok_chk else "NO CUMPLE")
                c_st.font = font_bold
                c_st.alignment = align_center
                for col_i in range(5, 7):
                    ws_res.cell(fila, col_i).fill = fill_optimo if ok_chk else fill_alerta
                    ws_res.cell(fila, col_i).border = borde_celda
                ws_res.row_dimensions[fila].height = 20
                fila += 1
        else:
            ws_res.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=6)
            ws_res.cell(fila, 1, "2. CONDICIÓN ESPECIAL DETECTADA").font = font_sec
            ws_res.cell(fila, 1).fill = fill_alerta
            ws_res.row_dimensions[fila].height = 22
            fila += 1

            ws_res.merge_cells(start_row=fila, start_column=1, end_row=fila + 1, end_column=6)
            c_esp = ws_res.cell(
                fila,
                1,
                "El algoritmo no declaró una solución óptima porque no se cumplen las condiciones matemáticas "
                "de factibilidad primal o dual. Revise el detalle paso a paso en la pestaña 'Iteraciones y Explicacion'.",
            )
            c_esp.font = font_regular
            c_esp.alignment = align_left
            for r_i in range(fila, fila + 2):
                for c_i in range(1, 7):
                    ws_res.cell(r_i, c_i).border = borde_celda

        anchos_h1 = {1: 26, 2: 24, 3: 22, 4: 22, 5: 20, 6: 18}
        for col_idx, ancho in anchos_h1.items():
            ws_res.column_dimensions[get_column_letter(col_idx)].width = ancho

        # HOJA 2: ITERACIONES Y EXPLICACIÓN MATEMÁTICA
        ws_it = wb.create_sheet(title="Iteraciones y Explicacion")
        ws_it.views.sheetView[0].showGridLines = True

        max_cols_tabla = len(pasos[0]["columnas"]) + 2 if pasos else 6
        span_cols = max(max_cols_tabla, 7)

        ws_it.merge_cells(start_row=1, start_column=1, end_row=1, end_column=span_cols)
        ws_it["A1"] = "PROCEDIMIENTO PASO A PASO — TABLAS SIMPLEX Y EXPLICACIÓN MATEMÁTICA"
        ws_it["A1"].font = font_banner
        ws_it["A1"].fill = fill_banner
        ws_it["A1"].alignment = align_left
        ws_it.row_dimensions[1].height = 28

        leyenda_items = [
            (1, "Fila saliente", fill_saliente),
            (2, "Columna entrante", fill_entrante),
            (3, "Elemento pivote", fill_pivote),
            (4, "RHS óptimo", fill_optimo),
        ]
        for col_l, txt_l, fill_l in leyenda_items:
            cl = ws_it.cell(2, col_l, txt_l)
            cl.font = font_bold
            cl.fill = fill_l
            cl.alignment = align_center
            cl.border = borde_celda
        ws_it.row_dimensions[2].height = 20

        fila_it = 4
        total_pasos = len(pasos)

        for idx, p in enumerate(pasos):
            subtitulo = self._obtener_subtitulo_paso(p, idx, total_pasos)
            es_optima = (idx == total_pasos - 1 and estado == "OPTIMO")
            info_piv = f" | Saliente: {p['var_saliente']} | Entrante: {p['var_entrante']}"
            if p["elemento_pivote"] is not None:
                info_piv += f" | Pivote: {formatear_fraccion(p['elemento_pivote'])}"

            ws_it.merge_cells(start_row=fila_it, start_column=1, end_row=fila_it, end_column=span_cols)
            c_sub = ws_it.cell(fila_it, 1, subtitulo + info_piv)
            c_sub.font = font_optimo_hdr if es_optima else font_sec
            c_sub.fill = fill_optimo if es_optima else fill_sec
            c_sub.alignment = align_left
            for c_i in range(1, span_cols + 1):
                ws_it.cell(fila_it, c_i).border = borde_encabezado
            ws_it.row_dimensions[fila_it].height = 23
            fila_it += 1

            encabezados = ["Base"] + p["columnas"] + ["RHS"]
            fila_piv = p["fila_pivote"]
            col_piv = p["col_pivote"]

            for c_idx, col_name in enumerate(encabezados, start=1):
                ch = ws_it.cell(fila_it, c_idx, col_name)
                ch.font = font_tbl_hdr
                ch.fill = fill_subhdr if (col_piv is not None and c_idx == col_piv + 2) else fill_banner
                ch.alignment = align_center
                ch.border = borde_encabezado
            ws_it.row_dimensions[fila_it].height = 21
            fila_it += 1

            filas_etiquetas = ["Fila Z"] + list(p["variables_basicas"])
            tabla_p = p["tabla"]

            for r_idx, etiqueta in enumerate(filas_etiquetas, start=1):
                es_fila_sal = fila_piv is not None and r_idx == fila_piv

                c_base = ws_it.cell(fila_it, 1, etiqueta)
                c_base.font = font_bold
                c_base.fill = fill_saliente if es_fila_sal else fill_zebra
                c_base.alignment = align_center
                c_base.border = borde_celda

                for c_data_idx, val_frac in enumerate(tabla_p[r_idx - 1]):
                    col_excel = c_data_idx + 2
                    es_col_ent = col_piv is not None and c_data_idx == col_piv

                    c_val = ws_it.cell(fila_it, col_excel, formatear_fraccion(val_frac))
                    c_val.alignment = align_center
                    c_val.border = borde_celda

                    if es_fila_sal and es_col_ent:
                        c_val.fill = fill_pivote
                        c_val.font = font_bold
                    elif es_fila_sal:
                        c_val.fill = fill_saliente
                        c_val.font = font_bold
                    elif es_col_ent:
                        c_val.fill = fill_entrante
                        c_val.font = font_bold
                    elif es_optima and r_idx > 1 and c_data_idx == len(p["columnas"]):
                        c_val.fill = fill_optimo
                        c_val.font = font_bold
                    else:
                        c_val.font = font_regular

                ws_it.row_dimensions[fila_it].height = 20
                fila_it += 1

            ws_it.merge_cells(start_row=fila_it, start_column=1, end_row=fila_it, end_column=span_cols)
            c_tit_ex = ws_it.cell(fila_it, 1, "Explicación matemática de la iteración:")
            c_tit_ex.font = font_bold
            c_tit_ex.fill = fill_zebra
            c_tit_ex.alignment = align_left
            for c_i in range(1, span_cols + 1):
                ws_it.cell(fila_it, c_i).border = borde_celda
            ws_it.row_dimensions[fila_it].height = 19
            fila_it += 1

            for linea_expl in p["explicacion_pasos"]:
                ws_it.merge_cells(start_row=fila_it, start_column=1, end_row=fila_it, end_column=span_cols)
                c_ex = ws_it.cell(fila_it, 1, linea_expl)
                c_ex.font = font_expl
                c_ex.alignment = align_left
                for c_i in range(1, span_cols + 1):
                    ws_it.cell(fila_it, c_i).border = borde_celda
                ws_it.row_dimensions[fila_it].height = 24 if len(linea_expl) > 95 else 18
                fila_it += 1

            fila_it += 1

        for col_i in range(1, span_cols + 1):
            ws_it.column_dimensions[get_column_letter(col_i)].width = 16

        wb.save(destino)


def main() -> None:
    root = tk.Tk()
    DualSimplexSolverApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()