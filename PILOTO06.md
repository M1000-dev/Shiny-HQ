# Piloto 06 — Quality Control v2 (MOCK)

Actualización aditiva para Pilotos 01–05. Extraer en la raíz existente de Shiny-HQ-v2. No incluye entorno virtual ni datos existentes. Python 3.12, sin dependencias nuevas.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe quality_cli.py demo
.\.venv\Scripts\python.exe quality_cli.py demo --max-corrections 0
```

La primera demo conserva dos versiones; la segunda se detiene en `correction_limit`. Para comprobar persistencia, ejecutar `quality_cli.py demo --max-steps 2`, guardar el ID y luego `quality_cli.py resume --job ID` con el mismo intérprete. `quality_cli.py status --job ID` consulta los resultados sin ejecutar nuevas operaciones.

Base independiente: `logs/quality.sqlite3`. Cada borrador y revisión simulada se guarda en una transacción. El contrato de palabras, permisos, fuentes y el snapshot de agentes se conserva. No modificar perfiles ni prompts durante un trabajo. El límite de correcciones no incluye el borrador inicial.

`not_reported` no significa que se haya demostrado la resolución. La regresión es la reaparición de una huella idéntica normalizada (tipo, texto y referencias); no detecta paráfrasis. Hallazgos factuales o no verificados detienen el ciclo en `needs_review`, aunque haya referencias existentes. Un hallazgo factual sin referencias viola el contrato y falla. Los errores de formato o longitud detectados por Python fallan sin autorreparación en este piloto. Las correcciones automáticas de requisitos son simuladas y no constituyen verificación semántica. No existe aprobación final real. No se ejecuta ningún modelo ni herramienta externa. El módulo revisa un solo entregable; aún no se conecta automáticamente al DAG del Piloto 05. La API `create(initial=...)` permite suministrar un entregable existente validado.
