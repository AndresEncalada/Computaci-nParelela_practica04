# Simulación de distribución urbana con multiprocessing

Simulación Monte Carlo de una operación de reparto en Cuenca: dos vehículos salen
del depósito a las 08:00 y cada uno visita seis restaurantes. La aplicación simula
miles de jornadas para estimar:

- el porcentaje de entregas puntuales (hasta las 12:00, inclusive);
- el porcentaje de jornadas con las 12 entregas a tiempo;
- el retraso promedio por entrega y el costo promedio diario;
- si se alcanza la meta del 95 % de jornadas completamente puntuales.

La misma simulación se ejecuta en modo **secuencial** (referencia) y en modo
**multiproceso** con `multiprocessing` (contexto `spawn`, `Process`, colas de tareas
y resultados, `Event` para la cancelación cooperativa), y ambos modos producen
exactamente los mismos totales.

Práctica 04 de Computación Paralela (415184), Universidad Politécnica Salesiana.

## Requisitos

- **Python:** 3.11 o superior (probado en Python 3.14.10 sobre Fedora Linux 44 y Python 3.11.9 en Windows 11).
- **Interfaz gráfica:** Tkinter 9.0 / `ttk` (incluida en la biblioteca estándar de Python).
- **Dependencias de pruebas y análisis** (`requirements.txt`): `pytest==9.0.3`, `pytest-cov==6.1.1`, `ruff==0.11.6`, `bandit==1.8.3`.
- **Opcional (cuaderno de gráficas `docs/analisis_resultados.ipynb`):** `matplotlib==3.11.2`.

## Instalación

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Linux o macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Ejecución desde la terminal

Desde la raíz del repositorio:

### Interfaz gráfica (Tkinter / ttk)

```bash
python -m distribucion.gui
```

Desde la ventana se pueden configurar los parámetros permitidos (sección 6), ejecutar en modo secuencial o multiproceso sin congelar la interfaz, cancelar cooperativamente, comparar tiempos y ejecutar la batería de **18 experimentos** exportando el CSV a `resultados/experimentos_18_ejecuciones.csv`.

### Modo consola

```bash
python -m distribucion.consola                         # ambos modos con los valores del JSON
python -m distribucion.consola --modo secuencial
python -m distribucion.consola --modo multiproceso --trabajadores 2 --lote 100
python -m distribucion.consola --dias 100000 --semilla 2026 --probabilidad 0.1 --demora 20
```

| Opción | Significado | Valor por defecto |
|---|---|---|
| `--modo` | `secuencial`, `multiproceso` o `ambos` | `ambos` |
| `--dias` | jornadas a simular (≥ 1) | `dias` del JSON |
| `--semilla` | semilla base (≥ 0) | `semilla_base` del JSON |
| `--trabajadores` | procesos trabajadores (≥ 1) | `trabajadores` del JSON |
| `--lote` | días por lote (≥ 1) | `tamano_lote` del JSON |
| `--probabilidad` | probabilidad de incidente por tramo (0 a 1) | `probabilidad_incidente` del JSON |
| `--demora` | minutos que agrega un incidente (≥ 0) | `demora_incidente_minutos` del JSON |
| `--caso` | ruta del archivo del caso | `caso_distribucion.json` |

Con `--modo ambos` se comprueba además que los totales de los dos modos sean idénticos.
Códigos de salida: `0` completada, `1` fallida, `2` datos inválidos, `130` interrumpida.

Ejemplo con la configuración inicial (10 000 días, semilla 2026):

```text
=== Modo: multiproceso ===
Estado: completada
Días completados: 10000 de 10000
Trabajadores: 2
...
Jornadas completamente puntuales: 85.00 %
Meta del 95 %: no se alcanza
Totales idénticos en ambos modos: sí
```

## Pruebas

```bash
python -m pytest            # toda la suite
python -m pytest -v tests/test_simulador.py tests/test_equivalencia.py tests/test_multiproceso.py
```

| Validación | Archivo | Qué comprueba |
|---|---|---|
| 1. Jornada calculada a mano | `tests/test_simulador.py` | reloj, entrega exactamente a las 12:00 (puntual), entrega tardía, retraso y penalización, con valores controlados |
| 2. Equivalencia entre modos | `tests/test_equivalencia.py` | secuencial vs. multiproceso con 1 y 2 trabajadores: conteos idénticos y medias dentro de una tolerancia de 1e-9 |
| 3. Lotes sin duplicados ni faltantes | `tests/test_multiproceso.py` | 23 días con lote 10 → 3 lotes, 23 jornadas y 276 entregas |
| Cancelación, errores y cierre | `tests/test_multiproceso.py` | cancelación cooperativa, error en un trabajador, caída inesperada, lotes duplicados y cierre sin procesos vivos |
| Datos de entrada | `tests/test_configuracion.py`, `tests/test_parametros.py` | archivo ausente, JSON inválido, campos faltantes y valores fuera de rango |

## Estructura

```text
caso_distribucion.json     datos del caso (rutas, horarios, costos y valores iniciales)
distribucion/
  configuracion.py         carga y validación del JSON (ConfiguracionCaso, Ruta, Parada)
  parametros.py            parámetros de una ejecución (ParametrosEjecucion)
  simulador.py             simulación de una jornada (SimuladorJornada, ResultadoJornada)
  acumulador.py            totales enteros e indicadores (Acumulador, Indicadores)
  secuencial.py            ejecución secuencial por bloques (EjecutorSecuencial)
  multiproceso.py          coordinación de los trabajadores (CoordinadorMultiproceso, Progreso)
  trabajador.py            función de entrada de cada proceso trabajador
  mensajes.py              mensajes que viajan por las colas
  estado.py                estados de una ejecución
  errores.py               excepciones de la aplicación
  consola.py               ejecución desde la terminal
  gui/                     interfaz gráfica responsiva (MVP), comparador y experimentos CSV
resultados/                CSV de las 18 ejecuciones experimentales
docs/                      arquitectura, cuaderno Jupyter, gráficas y capturas de la GUI
tests/                     pruebas automatizadas
```

El diseño interno está descrito en [docs/arquitectura.md](docs/arquitectura.md).
