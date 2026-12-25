# Descubrir qué transformación merece explorarse

`tools/ufd_transform.py` lee la expresión de un objetivo acotado, propone las reformulaciones que su estructura
permite, mide si ayudan y abandona las que no aportan. La recomendación por defecto es dejar el problema como está.

~~~sh
python tools/ufd_transform.py run templates/transform-discovery.example.json --out transform.json
python tools/ufd_transform.py verify transform.json
~~~

## Entrada

Expresión en el formato de [búsqueda escalar](COMPUTATIONAL_SEARCH.md), con un intervalo por variable en **bounds**.
Son opcionales **direction**, **budget** (evaluaciones equivalentes por ejecución, 512), **seed**, **race_runs** (5),
**confirm_runs** (10), **tolerance** (1e-9), **population_size** (16), **mutation** (0.5) y
**crossover_probability** (0.9). Los campos desconocidos se rechazan.

## Qué propone

| Nombre | Condición comprobada en la expresión | Efecto |
|---|---|---|
| split | Los sumandos forman grupos sin variables en común | Minimiza cada grupo por separado. Fija las variables sin uso |
| project | Un grupo de hasta cuatro variables aparece con grado conjunto menor o igual que dos | Calcula su óptimo en la caja y solo busca en las demás |
| log, reciprocal | La variable buscada tiene cota inferior positiva | Cambia la densidad de muestreo, no el conjunto factible |

Se prueban todas las combinaciones distintas. **split** es exacta porque el mínimo de una suma de funciones con
variables separadas es la suma de los mínimos. **project** es exacta porque, con el resto fijo, el objetivo es un
polinomio cuadrático. Queda determinado por sus valores en el centro, los extremos y las esquinas de cada pareja. Su
mínimo en la caja es un punto estacionario de alguna cara, y se recorren todas, también si no es convexo.
La detección es conservadora. No desarrolla cancelaciones y puede pasar por alto estructura que existe.

Estos argumentos valen en aritmética real. El programa usa coma flotante, por lo que todo valor informado se vuelve a
calcular con el objetivo original. Un intervalo enorme respecto al mínimo puede perder precisión en **project**.

## Cómo decide

1. **Carrera.** Todas las formas comparten semillas, método y presupuesto. Se comparan a 1/8, 1/4, 1/2 y al total.
   Continúan su trayectoria sin reiniciarse.
2. **Abandono.** Una forma sale si pierde contra la líder en todas las semillas (*dominated*), si coincide con ella en
   todas (*redundant*) o si no mejoró desde la etapa anterior y pierde en la mayoría (*stalled*). La forma original
   nunca se abandona. El informe conserva el motivo y el presupuesto de cada descarte.
3. **Confirmación.** La elegida se enfrenta a la original con semillas nuevas. Se exige p ≤ 0.05 en una prueba de
   signos unilateral. Si no se alcanza, se recomienda la original.
4. **Coste.** La misma prueba se repite dando a la original todo lo gastado en la carrera.
   **worth_selection_cost** indica si la transformación gana también así. Si es falso, la forma recomendada solo
   compensa cuando se va a reutilizar en ejecuciones parecidas.

El coste se mide en nodos de la expresión visitados. Un bloque paga su parte y una eliminación paga todas las
evaluaciones que necesita. No equivale a tiempo de reloj.

## Resultado

[Protocolo previo](https://github.com/FulhR/UFD/blob/main/benchmarks/TRANSFORM_PROTOCOL.md) ·
[Datos](https://github.com/FulhR/UFD/blob/main/benchmarks/transforms-730219.json). Setenta problemas nuevos, auditados
con diez semillas que no intervienen en la decisión. Cada celda cuenta casos con mejor mediana.

| Familia | Cambia | Mejor que la original | Mejor que la original con el coste añadido | Mejor que SciPy DE |
|---|---:|---:|---:|---:|
| Separable | 9/10 | 9 | 8 | 9 |
| Parcialmente lineal | 5/10 | 5 | 3 | 5 |
| Escala amplia | 10/10 | 10 | 9 | 10 |
| Compuesta | 10/10 | 10 | 10 | 10 |
| Tres controles sin ventaja esperada | 0/30 | 0 | 0 | 2 |

Los 34 cambios mejoraron la mediana en la auditoría y ningún control cambió. Se abandonaron 82 de las 150 formas
alternativas. En 22 de los 34 cambios la prueba de coste incluido también fue favorable.

**Lo que falla.** En cinco de diez regresiones parcialmente lineales una forma mejor no superó la confirmación. Algunas
ejecuciones de la original convergen por completo y otras se atascan, y la prueba de signos no lo distingue con diez
semillas. Cuando no hay nada que aprovechar, la selección es coste perdido. SciPy DE ganó a la forma original en 28 de
los 30 controles, así que el optimizador interno sigue siendo más débil que el de SciPy.

**Límite principal.** Las familias se generaron con estructura que el selector sabe reconocer. El resultado mide si
decide bien cuando existe, no con qué frecuencia aparece en problemas reales. No inventa transformaciones fuera de la
tabla, no es una prueba de optimalidad global y la repetición exacta requiere la misma versión de Python.
