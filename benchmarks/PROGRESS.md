# Bitácora de UFD

## 2026-12-20 · Ciclo de certificados

**Base.** La versión privada 725c9f9 ya contenía el análisis de regularidad, información, momento y estabilidad. Conservamos los ocho ejemplos anteriores y el verificador de su informe.

**Mejora.** Se añadieron eliminación racional de Fourier–Motzkin, comprobación aritmética independiente del solucionador, tres modelos y siete ejemplos. La guía [Certificados](../references/CERTIFICATES.md) demuestra por qué dos extremos bastan para un intervalo de ganancias estáticas. Los problemas generales de campos retardados y geometría curva permanecen abiertos.

**Medición.** En cada sistema exigimos o bien un testigo que cumpla todas las filas o una suma no negativa que pruebe contradicción. La comparación externa usa scipy.optimize.linprog con HiGHS, objetivo cero y variables sin restricciones de signo. Se cuentan aparte los casos inconclusos y se conservan diferencias. Para repetir con Python 3.11.9 y SciPy 1.17.1, desde UFD ejecuta

~~~sh
python -m benchmarks.feasibility 123
python -m benchmarks.feasibility 9876
~~~

Las matrices y los términos independientes contienen fracciones aleatorias, con una a cuatro variables y una a trece filas. Los índices empiezan en cero.

| Panel | Factibles | Incompatibles | Inconclusos | Diferencias en decisiones |
|---|---:|---:|---:|---:|
| Desarrollo, semilla 123, inicial | 454 | 543 | 3 | 0 |
| Desarrollo, semilla 123, final | 454 | 546 | 0 | 0 |
| Validación, semilla 9876, final | 444 | 555 | 1 | 0 |

El registro inicial está en feasibility-results.json. Los índices 164, 310 y 684 alcanzaron el límite de 8192 pares. Al detectar filas opuestas durante la proyección se pudieron certificar sin aumentarlo. Los archivos feasibility-123.json y feasibility-9876.json registran la versión final. La coincidencia con un solucionador numérico sirve de contraste. La comprobación racional de cada certificado es la evidencia decisiva para el sistema declarado. El panel de desarrollo se usó para mejorar el algoritmo y no es una validación independiente.

**Pruebas.** En ambas copias se ejecutaron 260 pruebas, con 258 aprobadas y dos omisiones por la creación de enlaces simbólicos en Windows. Las copias contienen las mismas pruebas.

**Siguiente prioridad.** Estudiar el índice 955 de la semilla 9876 (4 variables, 13 filas, presupuesto de pares agotado). Medir orden de eliminación o reducción de restricciones redundantes en otro lote reservado, sin forzar conclusiones al agotar recursos. Mantener la independencia del verificador. Conservar los certificados anteriores y comprobar su validez.

## 2026-12-20 · Reformulación automática y caso 955

Resuelto con 234 combinaciones y 1010 evaluaciones de cotas en el sistema completo.
La reducción certificada de 13 a 5 filas dejó 16 combinaciones tras el preprocesamiento.
Cada ruta se verificó sobre las filas originales. Véanse [el informe](case955.json) y
[la demostración](../references/REFORMULATION.md). Se mantiene el límite de 8192 pares.

| Semilla | Uso | Factibles | Incompatibles | Inconclusos | Diferencias con HiGHS |
|---|---|---:|---:|---:|---:|
| [123](projection-123.json) | Regresión | 454 | 546 | 0 | 0 |
| [9876](projection-9876.json) | Regresión, incluye 955 | 445 | 555 | 0 | 0 |
| [42679](projection-42679.json) | Validación nueva | 460 | 540 | 0 | 0 |

Estos tres paneles evalúan el solucionador con matrices racionales. El traductor y
la reducción se prueban por separado. Los resultados anteriores se conservan.
La coincidencia se limita a estos sistemas pequeños. Para repetir, ejecuta
`python -m benchmarks.feasibility 42679` y cambia la semilla cuando corresponda.
El siguiente objetivo es contrastar el coste total de las reformulaciones y ampliar
el conjunto de problemas de prueba con ejemplos externos de mayor dimensión.

## 2026-12-25 · Selección automática de transformaciones

Se añade [ufd_transform](../references/TRANSFORM_DISCOVERY.md). Propone reformulaciones a partir de la expresión,
mide su ventaja y abandona las que no aportan.

**Hallazgo negativo en desarrollo.** La primera eliminación de variables solo admitía variables sin productos entre
sí. En las regresiones parcialmente lineales dejaba dos dimensiones por buscar y no superó la confirmación en ningún
caso de cuatro. Minimizar juntas las variables acopladas deja una dimensión y se confirmó en los cuatro.
También se descartó esperar dos derrotas antes de abandonar, porque costaba más sin decidir mejor.

**Medición.** [Protocolo previo](TRANSFORM_PROTOCOL.md) · [Datos](transforms-730219.json). Semilla 730219, 70 casos.

| Criterio fijado antes | Umbral | Resultado |
|---|---:|---:|
| Controles con cambio | ≤ 1 de 30 | 0 |
| Cambios que mejoran la auditoría | ≥ 95 % | 34 de 34 |
| Casos con estructura que mejoran | ≥ 32 de 40 | 34 |

La predicción de que separable y composite ganarían siempre pagando la selección no se cumplió del todo. En la
auditoría lo hicieron 8 y 10 de 10. En partly_linear se dejaron sin confirmar cinco mejoras.

**Siguiente prioridad.** Problemas externos cuya estructura no se haya diseñado aquí, y un optimizador interno que
iguale a SciPy DE cuando no hay transformación útil.
