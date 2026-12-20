# Análisis de problemas matemáticos con UFD

El comando ejecuta modelos declarados en JSON con Python 3.10 o posterior. Funciona sin servicios externos. Las comprobaciones son independientes. UFD no interpreta un PDF automáticamente ni certifica teoremas generales.

~~~sh
python tools/ufd_inquiry.py
python tools/ufd_inquiry.py templates/inquiry.example.json --out informe.json
python tools/ufd_inquiry.py --verify informe.json
~~~

Para otro problema, copia la plantilla, conserva los casos pertinentes, cambia los parámetros y registra qué justifica cada hipótesis. Usa un nombre de salida nuevo. La verificación vuelve a calcular el informe y compara también los archivos fuente. Una reproducción idéntica no autentica la procedencia de las hipótesis.

| Módulo | Qué se puede comprobar | Qué queda pendiente |
|---|---|---|
| regularity | Aplicabilidad del argumento del salto inicial y aritmética de un ejemplo | Que el sistema concreto satisfaga cada hipótesis |
| spectral | Cotas de capacidad por uso de canales gaussianos independientes | La relación entre esos canales y una dinámica no lineal |
| momentum | Presupuesto de momento axial de radiación saliente en vacío | Intercambios adicionales con otros campos y geometría general |
| stability | Inercia exacta de una matriz racional simétrica de hasta 8 dimensiones | Validez del potencial promediado y dinámica completa |

## 1. Obstrucción al exigir regularidad uniforme

**Proposición condicional.** Sea $\Omega$ un dominio liso y acotado de dimensión $d$, con $s>d/2$ entero. En una familia de ecuaciones retardadas

$$
\tau_i \partial_t u_i=-u_i+\sum_j\int_\Omega W_{ij}(x,y)
\sigma_j(u_j(y,t-\delta_{ij}(x,y)))\,dy + f_i(x,t),
$$

supónganse constantes $\tau_i>0$, activaciones continuas acotadas, retardos medibles no negativos acotados por $D$, núcleos de Hilbert–Schmidt y una historia común $\phi \in C([-D,0];H^s)$ compatible en cero. La activación de una columna excitatoria es estrictamente positiva en el rango de la historia. El mismo término aditivo $f$ se aplica a todos los núcleos para un estímulo fijo. Basta que las ecuaciones valgan en $L^2$ en casi todo instante.

Si alrededor de un núcleo admisible se permiten todas las pequeñas perturbaciones positivas en escalón en esa columna, las soluciones no pueden pertenecer todas a $C^1([0,T];H^s)$.

**Argumento.** Elige una bola interior $A$ con complemento de interior no vacío. Cambia solo una entrada mediante $W'_{i1}=W_{i1}+\varepsilon\mathbf1_A(x)$. La distancia en $L^2$ es $\varepsilon\sqrt{|A||\Omega|}$. Puede hacerse menor que cualquier radio y conserva el signo si la columna es excitatoria. El argumento también vale para una vecindad relativa al cono de signos que admite esta perturbación.

Supón que ambas soluciones poseen la regularidad solicitada. Resta sus ecuaciones en tiempos comunes de validez que tiendan a cero por la derecha. La fuerza se cancela antes del límite, de modo que no hace falta evaluarla en cero. Ambas trayectorias extendidas por la historia son continuas en el tiempo con valores en $H^s$. La inmersión de Sobolev en funciones continuas y la continuidad uniforme sobre el intervalo compacto aseguran convergencia uniforme de los argumentos retardados a la historia correspondiente. La continuidad de cada activación en ese rango y Cauchy–Schwarz para el núcleo común permiten pasar al límite en $L^2$. Se obtiene

$$
\tau_i(\dot u'_i(0,x)-\dot u_i(0,x)) =
\varepsilon\mathbf1_A(x)
\int_\Omega \sigma_1(\phi_1(y,-\delta_{i1}(x,y)))\,dy.
$$

El integrando tiene mínimo positivo sobre el rango compacto de la historia. La función de la derecha es cero fuera de $A$ y está separada de cero dentro de $A$, salvo conjuntos nulos. Ningún representante continuo puede cumplir ambas condiciones al aproximarse a la frontera interior desde ambos lados. El miembro izquierdo pertenece a $H^s$ y por tanto tiene representante continuo. Contradicción.

En el ejemplo de volumen uno con media bola, historia nula, $\sigma(0)=1/2$ y $\tau=1$, basta elegir $\varepsilon=\eta/2$. El cuadrado de la distancia es $\eta^2/8$ y el salto es $\eta/4$. El programa comprueba esas cantidades con fracciones exactas. La demostración anterior es un argumento escrito sujeto a revisión.

**Alcance.** No se deduce la misma obstrucción si se restringen los núcleos en una norma más fuerte que excluye el escalón, se permite una entrada distinta por núcleo o se sustituye la regularidad hasta cero por otra condición. Tampoco se ha demostrado una cota universal de información ni una bifurcación.

## 2. Por qué hace falta algo más que un exponente

Con potencia $P>0$, varianza de ruido $v>0$ y valores singulares $\mu_k=A k^{-\alpha}$, $\alpha>1/2$, el primer canal real por sí solo admite $\tfrac12\log_2(1+A^2P/v)$ bits por uso. Para cualquier meta finita $R\ge0$, la elección $A^2>v(2^{2R}-1)/P$ supera esa meta en el modelo. El exponente por sí solo no fija una cota superior común. Mantener fijo el prefactor, la norma del operador o el canal puede cambiar la conclusión.

El analizador devuelve cotas de la capacidad óptima mediante una asignación factible y un plano tangente de la función cóncava. El campo tail declara una envolvente para todos los modos omitidos. Sin él se estudia un modelo de dimensión finita. Las fracciones exactas se recuperan dividiendo allocation_ticks por ticks_per_budget. Para hablar de bits por segundo hacen falta una ley temporal, una fuente aleatoria y una justificación del canal efectivo.

## 3. Conservación de momento y unidades

Con radiación saliente como único soporte y derivada media nula del momento almacenado, la reacción vertical es $F_z=-\int\cos(\theta)\,dP/c$. Un haz hacia abajo produce reacción positiva. De $|\cos(\theta)|\le1$ se sigue $P\ge Mgc$ para el soporte estacionario. Una masa de 1 000 kg con $g=9.80665$ m/s² requiere al menos 2.9399597082457 TW en ese régimen. La igualdad sería colimación perfecta, sin garantía de realizabilidad ni estabilidad.

En SI, $GM^2g/c^3$ tiene unidades kg·m/s, mientras que una potencia tiene kg·m²/s³. Una corrección de esa forma requiere aclarar las escalas dimensionales. En geometría general falta demostrar qué flujos entran en el balance. UFD devuelve inconcluso.

## 4. Estabilidad y direcciones planas

Para $\ddot x+d\dot x+4x^3=0$ con $d>0$, la energía $\dot x^2/2+x^4$ tiene derivada $-d\dot x^2$. Sus subniveles son compactos y el único conjunto invariante en la región de derivada nula es el origen. Por el principio de invariancia de LaSalle, el origen es asintóticamente estable pese a que $V''(0)=0$. Se pueden agregar cinco coordenadas cuadráticas amortiguadas independientes. Esto cuestiona la necesidad general de la Hessiana positiva definida. Si la definición del problema exige esa matriz explícitamente, el requisito sigue vigente.

## Referencias de apoyo

- [Inmersiones de Sobolev y desigualdad de Morrey, University of Pennsylvania](https://www2.math.upenn.edu/~qze/notes/ELLIPTIC%20PDE/ellipticIII.pdf)
- [Momento de radiación, OpenStax University Physics II, 16.4](https://openstax.org/books/university-physics-volume-2/pages/16-4-momentum-and-radiation-pressure)
- [Velocidad de la luz en el vacío, NIST](https://physics.nist.gov/cuu/Constants/Value/c.html)
