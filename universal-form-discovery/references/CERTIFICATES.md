# Resolución exacta y verificación de restricciones

Desde la raíz de UFD, con Python 3.10 o posterior, ejecuta

~~~sh
python tools/ufd_certify.py --out resultados.json
python tools/ufd_certify.py --verify resultados.json
~~~

Para otro modelo copia la plantilla y pasa su ruta como primer argumento en ambos comandos. Usa un archivo nuevo para cada salida. El verificador toma el problema original como referencia, compila de nuevo sus filas y comprueba la evidencia sin ejecutar la eliminación. Comparte con el solucionador la traducción del modelo a desigualdades. Hay que revisar por separado que esas ecuaciones describan la situación deseada.

~~~sh
python tools/ufd_certify.py mi-modelo.json --out mi-informe.json
python tools/ufd_certify.py mi-modelo.json --verify mi-informe.json
~~~

Los campos aceptan enteros, decimales o fracciones como "1/3". El lector preserva los decimales JSON como texto. En la API de Python usa cadenas para conservar todos los dígitos. Los números de entrada deben caber en 80 caracteres, con numerador y denominador reducidos de hasta 64 dígitos. Los exponentes decimales admiten dos dígitos. La plantilla permite hasta 100 casos. Cada sistema admite hasta 128 desigualdades y 10 incógnitas.

## Cómo comprobar un resultado

Para $Ax\le b$ se usan fracciones exactas.

- **Factible.** El informe incluye un vector $x$ y las holguras $b-Ax$. Todas deben ser no negativas.
- **Incompatible.** Los multiplicadores $y\ge0$ satisfacen $y^TA=0$ y $y^Tb<0$. Si existiera un punto admisible, la suma ponderada implicaría $0\le y^Tb<0$. Los índices de las filas se cuentan desde cero.
- **Inconcluso.** La eliminación se detuvo por sus límites de 512 filas conservadas, 8192 pares o 1536 bits por componente racional. El programa devuelve código 1 ante un lote incompleto. Un error de entrada o verificación devuelve 2. Solo un lote completamente certificado devuelve 0.

El método de Fourier–Motzkin elimina cada variable combinando sus cotas superiores e inferiores. El coste puede crecer rápidamente. Las pruebas cubren desigualdades no estrictas sobre variables reales con coeficientes racionales.

## 1. Una entrada común para varios modelos

En shared_control, cada matriz $B_i$ y objetivo $t_i$ representan un escenario. Buscamos un solo vector $u$ dentro de los límites declarados con $|B_i u-t_i|\le\epsilon$ componente a componente para todos los escenarios.

Para $x,y\in[-1,1]$, exige $|x|,|y|,|x+y-1|\le\epsilon$. Cada par de requisitos admite error cero por separado. Juntos, al sumar $x\le\epsilon$, $y\le\epsilon$ y $-x-y\le\epsilon-1$, resulta $0\le3\epsilon-1$. El mínimo exacto es $1/3$ y se alcanza con $x=y=1/3$. Redondear hacia abajo puede cambiar la decisión.

## 2. Un intervalo completo de ganancias

En gain_interval se permite $0<a\le k\le b$, $|t|\le T$, $T>0$, $|u(t)|\le U$. El control puede depender del objetivo $t$, pero debe servir para todo $k$ desconocido. Se minimiza el peor error absoluto de $ku(t)-t$.

**Resultado.** Incluso si se admiten controles arbitrarios, hay un óptimo lineal y diferenciable

$$
u(t)=s t,\qquad s=\min\{U/T,2/(a+b)\},\qquad
E_*=\max\{T-aU,T(b-a)/(a+b)\}.
$$

**Necesidad.** En $t=T$, $T-a u(T)\le E$ implica $E\ge T-aU$. Además, al multiplicar esa desigualdad por $b$ y $b u(T)-T\le E$ por $a$, la suma elimina $u(T)$ y da $(b-a)T\le(a+b)E$.

**Suficiencia.** El control propuesto respeta la cota. El error es $|ks-1||t|$, máximo en $|t|=T$ y, por convexidad en $k$, en un extremo del intervalo. Como $s\le 2/(a+b)$, $1-as\ge bs-1$. El error máximo es $T(1-as)=E_*$. Por eso bastan dos escenarios en $T$ para decidir la existencia sobre todo el continuo. El informe comprueba la fórmula y devuelve también la pendiente inducida por el testigo del solucionador.

Con $a=1,b=3,T=2,U=1/2$ resulta $u(t)=t/4$ y $E_*=3/2$. Un óptimo puntual con saturación puede tener una esquina. Eso, por sí solo, no excluye un selector diferenciable con tolerancia uniforme.

Este resultado es para una ganancia escalar estática. No incorpora campos retardados, aprendizaje, distribución de estímulos ni condiciones de energía sobre trayectorias.

## 3. Equilibrio de haces salientes ideales

En beam_balance, cada haz de potencia $p_i\ge0$ tiene dirección saliente unitaria $(x_i,z_i)$ en el plano, con eje vertical positivo hacia arriba. En vacío plano, en ausencia de otras fuentes de impulso y con momento almacenado estacionario en promedio, se exige

$$
\sum x_i p_i=0,\qquad -\sum z_i p_i=Mgc,\qquad \sum p_i\le P_{\max}.
$$

Sea $L=Mgc$. Con direcciones $(3/5,-4/5)$ y $(-4/5,-3/5)$, las ecuaciones dan $p_1=4L/5$ y $p_2=3L/5$. Se necesita $7L/5$, un 40 % más que el mínimo de un haz vertical ideal. Para $M=1$ kg y $g=1$ m/s² el umbral es 419 709 441.2 W. Un solo haz oblicuo no compensa su reacción lateral. La comparación no garantiza estabilidad, ausencia de torque, realizabilidad de la fuente ni validez en geometrías curvas.

[Fundamento del momento de la radiación](https://openstax.org/books/university-physics-volume-2/pages/16-4-momentum-and-radiation-pressure) · [Valor SI de c](https://physics.nist.gov/cuu/Constants/Value/c.html)
