# De ecuaciones a certificados exactos

Desde la raíz de UFD, ejecuta

~~~sh
python tools/ufd_certify.py templates/reformulate.example.json --out soluciones.json
python tools/ufd_certify.py templates/reformulate.example.json --verify soluciones.json
~~~

## Escribe el problema

Copia la [plantilla](../templates/reformulate.example.json). En cada caso con herramienta **auto**, declara las incógnitas en **variables**, los intervalos independientes en **parameters** y las ecuaciones en **constraints**. Se busca un mismo vector de decisión válido para cada punto de la caja de parámetros. Omitir los parámetros indica un modelo determinista.

~~~json
{
  "cases": [{
    "id": "ejemplo",
    "tool": "auto",
    "input": {
      "variables": ["u"],
      "parameters": {"k": [1, 2]},
      "constraints": ["abs(k*u - 1) <= 1/3", "abs(u) <= 1"]
    }
  }]
}
~~~

El resultado es $u=2/3$. El primer extremo exige $u\ge 2/3$ y el segundo exige $u\le 2/3$. Sustituir 1/3 por 0.333333333333333333 vuelve incompatible el sistema.

## Qué hace la reformulación

1. Lee números decimales y fracciones de forma exacta. Admite paréntesis y los operadores +, −, * y / con multiplicación explícita. Para escribir signos negativos en el archivo usa el guion ASCII.
2. Convierte cada igualdad en dos desigualdades. Para $|f|\le h$ exige $f\le h$ y $-f\le h$. También admite comparaciones simples con <= y >=.
3. Comprueba que cada desigualdad sea afín en las incógnitas y afín por separado en cada parámetro. Para una decisión fija, interpolar sucesivamente entre los extremos de cada intervalo expresa el residuo interior como combinación convexa de los residuos en los vértices. Por eso basta verificar esos vértices. Se incluyen las esquinas mixtas y se conserva la identidad de parámetros repetidos.
4. Busca filas redundantes en sistemas pequeños. Elimina una fila solo con pesos no negativos que reproducen sus coeficientes y cuya cota ponderada es igual o más estricta. Cada justificación usa directamente las filas finales, sin depender de otras eliminadas. El programa puede conservar restricciones redundantes.
5. Resuelve la forma reducida. Comprueba el testigo o la contradicción contra el conjunto completo, incluyendo las filas eliminadas. Al verificar un informe reconstruye la traducción y revisa los pesos sin repetir la búsqueda de reducciones ni la resolución.

La salida incluye **linear_form** con la matriz A y el vector b de $Ax\le b$, **row_labels** con la procedencia, **reduction** con índices desde cero y pesos exactos, y **certificate** y **audit** con los resultados de la [verificación](CERTIFICATES.md).

### Límites

Se admiten hasta 10 variables y 7 parámetros, con 128 desigualdades como máximo después de la expansión. La reducción opcional estudia hasta 20 filas, 6 variables y 2048 subconjuntos candidatos, con componentes racionales de hasta 512 bits. Fuera de esos límites se conserva el sistema. Las divisiones por parámetros y los productos de dos incógnitas se rechazan. También se rechaza multiplicar dos expresiones que compartan un parámetro. Por ejemplo, $k(1-k)u$ puede anularse en ambos extremos y ser positivo dentro del intervalo. El analizador es conservador incluso ante cancelaciones.

## Caso 955

Semilla 9876, índice 955 contando desde cero. El sistema tiene 13 filas y 4 incógnitas. Se puede comprobar directamente con

$$
x=(3/2,\ 1/4,\ 23/4,\ 5/4).
$$

La menor holgura es $3/40$ en la fila 8. Este punto interior es distinto del vértice que devuelve el algoritmo. Ambos son válidos.

| Procedimiento | Filas de entrada al solucionador | Pares combinados | Resultado |
|---|---:|---:|---|
| Eliminación anterior | 13 | 8192 | Presupuesto agotado |
| Proyección selectiva | 13 | 234 | Factible |
| Reducción y proyección selectiva | 5 | 16 | Factible |

Las filas retenidas son 0, 3, 7, 8 y 11. Cuando quedan dos variables y hay muchas parejas de cotas, el motor prueba el valor admisible más cercano a cero en la coordenada restante. Si las cotas de la otra variable lo impiden, combina las dos que entran en conflicto y repite. El procedimiento original generaba todas las parejas sin esperar a ver si eran necesarias.

El recuento de pares no mide tiempo. La ruta de 234 pares evaluó además 1010 cotas escalares. La ruta de 16 pares requiere buscar y verificar la reducción. Para reproducir ambas rutas ejecuta desde la raíz del repositorio el comando siguiente.

~~~sh
python -m benchmarks.case955
~~~
