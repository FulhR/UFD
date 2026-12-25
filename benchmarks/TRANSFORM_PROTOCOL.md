# Selector de transformaciones, protocolo previo

Fijado en el commit anterior a la medición. Diseño exploratorio local, sin registro externo ni auditoría independiente.

**Desarrollo.** Semillas 20261, 20262 y 20263, cuatro casos por familia. En la primera, la eliminación de variables
fallaba en las cuatro regresiones parcialmente lineales porque solo admitía variables sin productos entre sí. Se
sustituyó por la minimización conjunta de grupos acoplados. Se probó también exigir dos derrotas seguidas antes de
abandonar una forma. Encareció la selección y no mejoró las decisiones, así que se descartó.

**Medición.** Semilla 730219, diez casos por familia, 70 en total. No se ajusta nada después de verla.
Cuatro familias tienen estructura aprovechable (separable, partly_linear, wide_scale, composite). Tres son controles
donde no se espera ventaja (no_structure, inert_warp, harmful_warp).

**Presupuesto.** 512 evaluaciones equivalentes por ejecución. El coste se cuenta en nodos de la expresión visitados.
Cada eliminación paga todas las evaluaciones que necesita. Todas las formas usan la misma evolución diferencial
(F=0.5, CR=0.9) y la misma regla de población.

**Auditoría.** Diez semillas que no intervienen en la carrera ni en la confirmación. Se comparan medianas, con
tolerancia relativa 1e-9, contra la forma original con igual presupuesto, la original con todo el coste de selección
añadido, la forma con más transformaciones, una forma al azar, la mejor en la auditoría (oráculo) y SciPy DE sobre el
problema original.

**Criterios.**

1. Como máximo 1 de los 30 controles recibe una recomendación distinta de la original.
2. Al menos el 95 % de las recomendaciones de cambio mejora la mediana de la auditoría.
3. Al menos 32 de los 40 casos con estructura mejoran la mediana de la original.

**Predicciones.** Separable y composite ganan incluso pagando la selección. partly_linear será la más débil.
En los controles la selección es coste perdido y SciPy DE gana a la forma original en la mayoría.
Se informa de todo, se cumplan o no los criterios.

```sh
python -m benchmarks.transforms 730219 10 nuevo.json
```
