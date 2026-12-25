# Memoria de resultados y conflictos

`tools/ufd_memory.py` guarda resultados, los busca y señala los que se contradicen. Lo puede usar cualquier agente que ejecute un comando y lea JSON.

~~~sh
python tools/ufd_memory.py add research/memory templates/discovery-memory.example.json
python tools/ufd_memory.py search research/memory "continuous scheduler"
python tools/ufd_memory.py conflicts research/memory
python tools/ufd_memory.py verify research/memory
~~~

## Qué se guarda

Los campos están en `schemas/discovery-memory.schema.json`. Con `--artifact archivo`, `add` calcula el SHA-256 de los bytes de la fuente. Un campo desconocido o demasiado largo se rechaza.

En `conditions` declara todo lo que debe coincidir para que dos resultados sean comparables, como el presupuesto, el dominio o la versión de los datos. Un objeto vacío afirma que no hay condiciones relevantes. Si omites el campo, consta como no declarado.

`failed` indica que la ejecución falló. No es una refutación. Una ventaja no confirmada debe registrarse como `inconclusive`.

## Qué cuenta como conflicto

Se compara cada registro `supported` con cada registro `refuted` de la misma pregunta. La pregunta se empareja por su texto, sin distinguir mayúsculas ni espacios repetidos.

| Categoría | Significado |
|---|---|
| `direct` | Coinciden la pregunta, el dominio y todas las condiciones declaradas |
| `underspecified` | Falta información para saber si son comparables, o solo coinciden al ignorar las mayúsculas |
| `different_conditions` | Al menos una condición compartida tiene otro valor |

Cada par incluye los motivos de la clasificación. `same_source` indica que ambos registros citan el mismo artefacto con conclusiones opuestas.

`add` guarda el resultado aunque contradiga a otros y devuelve sus conflictos. `search` muestra en `opposed_by` los registros contrarios a cada resultado. La herramienta no elige un ganador.

## Códigos de salida

| Código | Significado |
|---:|---|
| 0 | Operación completada. `add` devuelve 0 aunque haya conflictos |
| 1 | `conflicts` encontró un conflicto directo, o `verify` encontró un registro inválido |
| 2 | Entrada o memoria inválida |

`search`, `conflicts` y `add` se detienen si algún registro no supera la comprobación.

## Límites

- No interpreta el significado. Dos preguntas redactadas de otra forma no se emparejan, así que una lista vacía no demuestra que no haya contradicciones.
- No convierte unidades ni evalúa expresiones. `25 C` y `298.15 K` cuentan como valores distintos.
- La búsqueda ordena por palabras compartidas, no por calidad de la evidencia.
- Los hashes detectan cambios en un registro. No detectan su borrado ni autentican la fuente.
- Todos los pares se comparan, por lo que muchos resultados opuestos de una misma pregunta aumentan el coste de forma cuadrática.
- Lee los registros v1 de `add_memory_record`. Como no declaran condiciones, nunca producen un conflicto `direct`.
- No actualiza el [grafo de evidencia](EVIDENCE_CANVAS.md). Allí una persona o un agente debe revisar las fuentes y marcar la afirmación como disputada si corresponde.
