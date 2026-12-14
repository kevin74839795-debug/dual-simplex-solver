# Dual Simplex Solver

Aplicación de escritorio (Python + Tkinter) que resuelve problemas de **programación lineal** con el **método Dual Simplex**, trabajando con **fracciones exactas** (sin errores de redondeo).

## Características

- Minimizar o maximizar una función objetivo.
- Restricciones con signos `≤`, `≥` e `=`; variables con condición de no negatividad (≥ 0).
- Acepta enteros, decimales o fracciones (`1/2`, `-3/5`).
- Hasta 15 variables y 15 restricciones.
- Muestra la tabla inicial, todas las iteraciones y la tabla óptima, con la explicación matemática de cada iteración.
- Resultados finales con verificación de la solución.
- Exporta los resultados a **Excel (.xlsx)**, **PDF**, **CSV** y **TXT**.

## Descargar (Windows)

1. Ve a la sección **[Releases](../../releases/latest)** de este repositorio.
2. Descarga `DualSimplexSolver.exe`.
3. Ejecútalo con doble clic. No necesita instalar Python.

> Windows Defender o algunos antivirus pueden mostrar una advertencia con ejecutables creados con PyInstaller (falso positivo). El código fuente completo está en este repositorio para que puedas revisarlo o ejecutarlo directamente.

## Ejecutar desde el código fuente

Requiere Python 3.8 o superior (Tkinter viene incluido en Python para Windows y macOS; en Linux: `sudo apt install python3-tk`).

```bash
git clone https://github.com/kevin/dual-simplex-solver.git
cd dual-simplex-solver
pip install -r requirements.txt   # opcional: solo para exportar a Excel y PDF
python dual_simplex.py
```

## Crear el .exe

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name "DualSimplexSolver" dual_simplex.py
```

El ejecutable queda en `dist/DualSimplexSolver.exe`.

## Licencia

Distribuido bajo la licencia MIT. Consulta el archivo [LICENSE](LICENSE).
