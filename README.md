# UFD Astra 4.1.0 — Universal Scientific Discovery

Repositorio privado que contiene la distribución completa de UFD Astra 4.1.0.

## Contenido de la versión

- Skill principal y reglas de operación para agentes.
- Taxonomía interdisciplinaria y módulos de dominio.
- Catálogo de 53 fuentes y servicios.
- Integraciones bibliográficas (Europe PMC, PubMed, OpenAlex, Crossref, arXiv y UniProt).
- Guías de integración de Google DeepMind Science Skills.
- Métodos para investigación matemática, científica, ingeniería y exploración no convencional.
- Módulo de transporte y espacio-tiempo con separación explícita entre física establecida, extrapolación e hipótesis.
- Herramientas de workspace reproducible, registro hash-chained y evaluación de benchmarks.
- 24 casos de aceptación adversarial y 13 pruebas automatizadas.

## Descarga

La distribución íntegra se encuentra en `release/`. Si el archivo ZIP se ha almacenado en partes Base64, ejecuta:

```powershell
pwsh -File .\release\assemble_package.ps1
```

## Validación local

```powershell
python .\UFD_Astra_4.1\universal-form-discovery\scripts\validate_ufd.py
python -m unittest discover -s .\UFD_Astra_4.1\tests -v
```

Los tests de empaquetado no demuestran validez científica ni rendimiento de modelos. Las llamadas en vivo a servicios externos requieren conectividad y, en algunos casos, API keys o condiciones de uso específicas.

## Privacidad y datos

No incluyas API keys, tokens, datos personales, datos clínicos identificables, conjuntos experimentales privados ni resultados confidenciales en este repositorio. Usa `.env` local y revisa las licencias de cada fuente/modelo antes de su uso.

Version: **4.1.0**  
Package SHA-256: `1a79eb9a564ccb5e371da1ee51cd26e3f3089e80861e08f0305cfea307330d51`
