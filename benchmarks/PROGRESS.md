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

## 2026-12-25 · Automatic selection of transformations

Added [ufd_transform](../references/TRANSFORM_DISCOVERY.md). It proposes reformulations from the expression, measures
their advantage and drops the ones that add nothing.

**Negative result in development.** The first variable elimination only accepted variables with no products between
them. In the partly linear regressions it left two dimensions to search and passed confirmation in none of four cases.
Minimizing the coupled variables together leaves one dimension, and all four were confirmed. Waiting for two losses
before abandoning a form was also discarded, because it cost more without deciding better.

**Measurement.** [Protocol fixed beforehand](TRANSFORM_PROTOCOL.md) · [Data](transforms-730219.json). Seed 730219, 70 cases.

| Criterion fixed beforehand | Threshold | Result |
|---|---:|---:|
| Controls changed | ≤ 1 of 30 | 0 |
| Changes that improve the audit | ≥ 95% | 34 of 34 |
| Cases with structure that improve | ≥ 32 of 40 | 34 |

The prediction that separable and composite would always win after paying for selection did not fully hold. In the
audit they did so in 8 and 10 of 10. Five improvements in partly_linear were left unconfirmed.

**Next priority.** External problems whose structure was not designed here, and an internal optimizer that matches
SciPy DE when no transformation is useful.
