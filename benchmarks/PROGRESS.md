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
