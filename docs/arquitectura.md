# Arquitectura

Este documento describe cómo está organizada la simulación, cómo se comunican los
procesos y qué decisiones de diseño se tomaron.

## Modelo de una jornada

Cada jornada tiene un identificador `id_dia` entre `0` y `N − 1` y usa su propio
generador `random.Random(semilla_base + id_dia)`. Para cada vehículo, en el orden del
JSON (V1 y luego V2), el reloj empieza en la hora de salida y en cada parada se hacen
siempre estos tres sorteos, en este orden:

1. `randint(viaje_min, viaje_max)`: minutos de viaje del tramo;
2. `random()`: hay incidente si el valor es menor que la probabilidad;
3. `randint(descarga_min, descarga_max)`: minutos de descarga.

```text
reloj += viaje + (demora si hay incidente) + descarga
puntual  si reloj <= hora_limite
retraso  = max(0, reloj - hora_limite)
costo    = costo_vehiculo × vehículos + penalización × entregas tardías
```

Los tres sorteos se hacen incluso si la probabilidad es 0 o 1, de modo que la
secuencia de números de un día no depende de los parámetros. La ruta continúa aunque
se pase la hora límite. Las horas se manejan como minutos desde las 00:00 (08:00 = 480,
12:00 = 720).

## Componentes

| Responsabilidad | Módulo | Clases y funciones |
|---|---|---|
| Configuración del caso | `configuracion.py` | `ConfiguracionCaso`, `Ruta`, `Parada` |
| Parámetros de ejecución | `parametros.py` | `ParametrosEjecucion` |
| Simulación | `simulador.py` | `SimuladorJornada`, `ResultadoJornada` |
| Resultados | `acumulador.py` | `Acumulador`, `Indicadores` |
| Coordinación secuencial | `secuencial.py` | `EjecutorSecuencial` |
| Coordinación multiproceso | `multiproceso.py`, `trabajador.py`, `mensajes.py` | `CoordinadorMultiproceso`, `Progreso`, `trabajador()`, `Lote`, `ResultadoLote`, `ErrorTrabajador`, `SalidaTrabajador` |
| Presentación (consola) | `consola.py` | `main()` |
| Presentación (GUI MVP) | `gui/controlador.py`, `gui/comparador.py`, `gui/experimentos.py`, `gui/ventana.py`, `gui/paneles/` | `ControladorGUI`, `ComparadorEjecuciones`, `VentanaPrincipal`, paneles `ttk` |
| Comunes | `estado.py`, `errores.py` | `EstadoEjecucion`, `ErrorDistribucion` y derivadas |

- **Configuración y parámetros** son inmutables y se validan al crearse. Los datos
  del caso solo vienen del JSON; los parámetros que el usuario puede cambiar viven
  aparte en `ParametrosEjecucion`, que también trae los valores iniciales del JSON.
- **`SimuladorJornada`** contiene toda la lógica de una jornada y no sabe nada de
  procesos ni de interfaz. Lo usan igual el ejecutor secuencial y los trabajadores.
  El generador se inyecta (`crear_generador`) para poder controlar los valores en las
  pruebas.
- **`Acumulador`** guarda solo enteros (días, entregas, tardías, retrasos, costos y
  tardías por ruta). Se combina en cualquier orden con el mismo resultado, por eso
  los totales del multiproceso coinciden exactamente con los del secuencial. Los
  indicadores se calculan al final; sin días completados se devuelve `None`
  («sin datos»).
- **Ejecutores**: `EjecutorSecuencial` y `CoordinadorMultiproceso` no bloquean. El
  primero avanza con `procesar_bloque(n)` y el segundo con `sondear()`; ambos están
  pensados para llamarse desde el temporizador de una interfaz gráfica.
- **`trabajador()`** es una función de módulo y no un método: con el contexto `spawn`
  el proceso hijo la importa por su nombre y solo recibe datos serializables
  (configuración, parámetros, colas y evento), nunca el coordinador ni la interfaz.

## Diagrama de clases

```mermaid
classDiagram
    class ConfiguracionCaso {
        +int hora_salida
        +int hora_limite
        +int descarga_min
        +int descarga_max
        +int costo_vehiculo
        +int penalizacion_tardia
        +float meta_jornadas_puntuales
        +tuple~Ruta~ rutas
        +ParametrosEjecucion parametros_iniciales
        +entregas_por_jornada() int
        +desde_archivo(archivo)$ ConfiguracionCaso
        +desde_dict(datos)$ ConfiguracionCaso
    }
    class Ruta {
        +str vehiculo_id
        +tuple~Parada~ paradas
    }
    class Parada {
        +str cliente_id
        +str origen_id
        +int viaje_min
        +int viaje_max
    }
    class ParametrosEjecucion {
        +int dias
        +int semilla
        +int trabajadores
        +int tamano_lote
        +float probabilidad_incidente
        +int demora_incidente
    }
    class SimuladorJornada {
        +simular(id_dia) ResultadoJornada
    }
    class ResultadoJornada {
        +int id_dia
        +tuple horas_entrega
        +tuple tardias_por_ruta
        +int retraso_total
        +int costo
        +tardias() int
        +puntuales() int
        +completa() bool
    }
    class Acumulador {
        +int dias
        +int entregas
        +int tardias
        +int jornadas_completas
        +int retraso_total
        +int costo_total
        +list tardias_por_ruta
        +list entregas_por_ruta
        +agregar(jornada)
        +combinar(otro)
        +indicadores(meta) Indicadores
    }
    class Indicadores
    class EjecutorSecuencial {
        +EstadoEjecucion estado
        +Acumulador acumulador
        +procesar_bloque(tamano) int
        +ejecutar_todo()
        +cancelar()
        +indicadores() Indicadores
    }
    class CoordinadorMultiproceso {
        +EstadoEjecucion estado
        +Acumulador acumulador
        +iniciar()
        +sondear() Progreso
        +cancelar()
        +cerrar(espera)
        +indicadores() Indicadores
    }
    class Progreso
    class EstadoEjecucion {
        <<enumeration>>
        PREPARADA
        EN_CURSO
        COMPLETADA
        CANCELADA
        FALLIDA
    }
    class trabajador {
        <<función>>
    }

    ConfiguracionCaso *-- Ruta
    Ruta *-- Parada
    ConfiguracionCaso --> ParametrosEjecucion : valores iniciales
    SimuladorJornada --> ConfiguracionCaso
    SimuladorJornada --> ParametrosEjecucion
    SimuladorJornada ..> ResultadoJornada : crea
    Acumulador ..> ResultadoJornada : agrega
    Acumulador ..> Indicadores : calcula
    EjecutorSecuencial *-- SimuladorJornada
    EjecutorSecuencial *-- Acumulador
    CoordinadorMultiproceso *-- Acumulador
    CoordinadorMultiproceso ..> Progreso : devuelve
    CoordinadorMultiproceso ..> trabajador : lanza procesos
    trabajador *-- SimuladorJornada
    trabajador ..> Acumulador : uno por lote
    EjecutorSecuencial --> EstadoEjecucion
    CoordinadorMultiproceso --> EstadoEjecucion
```

## Ejecución multiproceso

Se usa siempre `multiprocessing.get_context("spawn")`, y los procesos, las colas y
el evento se crean desde ese mismo contexto.

| Elemento | Uso |
|---|---|
| `Process` | un proceso por trabajador; la cantidad es un parámetro y no depende del número de vehículos |
| Cola de tareas | lotes `Lote(id_lote, inicio, fin)` y un centinela `None` por trabajador |
| Cola de resultados | `ResultadoLote`, `ErrorTrabajador` y `SalidaTrabajador` |
| `Event` | cancelación cooperativa, consultada por el trabajador entre jornadas |
| `join()` y `exitcode` | cierre de cada trabajador y verificación de su código de salida |

### Flujo de mensajes

```mermaid
sequenceDiagram
    participant P as Proceso principal
    participant T as Cola de tareas
    participant W as Trabajador i
    participant R as Cola de resultados

    P->>W: start() con configuración, parámetros, colas y evento
    loop cada sondeo
        P->>T: hasta lotes_por_sondeo lotes
        P->>R: get_nowait() hasta vaciarla
        P->>P: revisa is_alive() y exitcode
    end
    P->>T: un centinela None por trabajador
    loop hasta el centinela
        W->>T: get()
        W->>W: simula los días del lote
        W->>R: ResultadoLote(id_trabajador, id_lote, acumulador, completo)
    end
    W->>R: SalidaTrabajador(id_trabajador, lotes_procesados)
    P->>W: join()
    P->>T: close()
    P->>R: close()
```

### Reglas que siguen el coordinador y los trabajadores

- **Despacho gradual.** Cada `sondear()` envía como máximo `lotes_por_sondeo` lotes
  (1000 por defecto), así el envío nunca bloquea a la interfaz aunque N sea muy
  grande. El último lote puede ser más pequeño.
- **Lotes, no viajes.** El principal envía solo identificadores de días; cada
  trabajador genera sus datos y devuelve un acumulador por lote.
- **Fin por conteo.** La ejecución termina cuando todos los trabajadores confirmaron
  su salida (`SalidaTrabajador`). Se verifica que lleguen todos los lotes, sin
  duplicados, y que la suma de días sea N. Nunca se usa `Queue.empty()` ni `qsize()`.
- **Sin bloqueos.** Los resultados se leen mientras los trabajadores trabajan, y
  `join()` solo se llama cuando cada trabajador ya confirmó su salida.
- **Cancelación.** `cancelar()` deja de despachar, activa el evento y envía los
  centinelas. Cada trabajador entrega lo avanzado del lote actual (`completo=False`),
  descarta los lotes pendientes y sale al llegar a su centinela, así ninguno queda
  esperando tareas. El estado final es `CANCELADA` y se conservan las jornadas completas.
- **Errores.** Una excepción en un trabajador llega como `ErrorTrabajador` con el
  traceback. Un trabajador que muere sin avisar se detecta por `is_alive()` y
  `exitcode`. En ambos casos se detiene a los demás y el estado final es `FALLIDA`,
  nunca `COMPLETADA`.
- **Cierre.** `cerrar()` cancela si hace falta, espera a que los trabajadores salgan
  leyendo sus mensajes y luego libera en orden: `join()` de los procesos y `close()`
  de las colas. `terminate()` solo se usa si un trabajador no sale dentro del tiempo
  de espera, y entonces se informa como error.

### Estados

```mermaid
stateDiagram-v2
    [*] --> PREPARADA
    PREPARADA --> EN_CURSO : iniciar()
    EN_CURSO --> COMPLETADA : todos los lotes recibidos
    EN_CURSO --> CANCELADA : cancelar() o cerrar()
    EN_CURSO --> FALLIDA : error, caída o lotes inconsistentes
```

## Reproducibilidad

Los resultados no dependen del modo, del número de trabajadores, del tamaño de lote
ni del orden en que se procesen los lotes:

- la semilla de cada día es `semilla_base + id_dia`, no el PID, el trabajador ni el lote;
- cada día hace siempre la misma secuencia de sorteos;
- el acumulador solo suma enteros, y la suma es la misma en cualquier orden;
- los indicadores se calculan una sola vez al final, a partir de esos enteros.

`tests/test_equivalencia.py` lo comprueba con la configuración inicial y con otros
escenarios (lote que no divide a N, probabilidad 0 y 1).

## Alternativas consideradas

- **Enviar a la cola un resultado por jornada** en lugar de uno por lote: más simple,
  pero con 100 000 días serían 100 000 mensajes serializados. Con lotes de 100 son
  1000, y cada uno lleva solo unos pocos enteros.
- **Despachar todos los lotes al iniciar**: funciona para N moderado, pero con N muy
  grande el envío inicial podría congelar la interfaz, y al cancelar los trabajadores
  tendrían que descartar todos esos lotes. Por eso el despacho es gradual.
- **Que el trabajador sea un método del coordinador**: con `spawn` obligaría a
  serializar el coordinador entero, incluidos los procesos y las colas, para cada hijo.
