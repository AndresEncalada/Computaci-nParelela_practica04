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

- Python 3.11 o superior (desarrollado con Python 3.11.9 en Windows 11).
- La aplicación solo usa la biblioteca estándar. `pytest` se usa para las pruebas.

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
.github/workflows/         CI con pruebas, cobertura, Ruff, Bandit y SonarCloud
sonar-project.properties   configuración de SonarCloud
docs/arquitectura.md       diseño, flujo entre procesos y decisiones
tests/                     pruebas automatizadas
```

## Integración con SonarCloud (GitHub)

El repositorio incluye `sonar-project.properties` y `.github/workflows/ci-sonar.yml`. Para activar el análisis automático en cada `push` o `pull_request`:

1. Inicia sesión en [sonarcloud.io](https://sonarcloud.io) con tu cuenta de GitHub e importa este repositorio.
2. Verifica que `sonar.projectKey` y `sonar.organization` en `sonar-project.properties` coincidan con los de tu proyecto en SonarCloud.
3. En GitHub, ve a **Settings → Secrets and variables → Actions** y agrega el secreto `SONAR_TOKEN` con el token generado en SonarCloud.
4. En SonarCloud, desactiva **Automatic Analysis** (Administration → Analysis Method) para usar el análisis basado en GitHub Actions con cobertura (`coverage.xml`).

## Estado del proyecto

- [x] Carga y validación del caso
- [x] Simulación de una jornada y cálculo de indicadores
- [x] Ejecución secuencial por bloques
- [x] Ejecución multiproceso con cancelación, manejo de errores y cierre
- [x] Ejecución desde la terminal
- [x] Interfaz gráfica responsiva (Tkinter/ttk, patrón MVP)
- [x] Validaciones 1, 2, 3 y 4 (incluido cierre seguro con trabajadores activos)
- [x] Módulo de experimentos (18 ejecuciones) y exportación a CSV
- [x] Pipeline CI con Ruff, Bandit, cobertura y SonarCloud
- [ ] Ejecutar las 18 corridas en el equipo final, tomar capturas de la GUI y redactar el informe PDF

El diseño interno está descrito en [docs/arquitectura.md](docs/arquitectura.md).
