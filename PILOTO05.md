# Shiny HQ — Piloto 05: Orquestador persistente v0.1

Actualización aditiva; requiere Pilotos 01–04. Sin dependencias externas. No modifica `main.py`, las configuraciones, `.venv` ni la biblioteca de conocimiento. Solo modo MOCK, con un plan y fuentes sintéticas predefinidos en la CLI. La API Python acepta otros planes válidos y proveedores simulados inyectados. No ejecuta herramientas, embeddings ni inferencias reales.

## Windows (PowerShell desde Shiny-HQ-v2)

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe orchestrator_cli.py demo --pause-after 1
.\.venv\Scripts\python.exe orchestrator_cli.py list
```

Copia el identificador `JOB` del trabajo pausado (32 caracteres hexadecimales). Sustituye ID por dicho valor:

```powershell
.\.venv\Scripts\python.exe orchestrator_cli.py status --job ID
.\.venv\Scripts\python.exe orchestrator_cli.py resume --job ID
```

El primer paso ya completado no se repite. El trabajo termina en `needs_real_validation`, nunca en aprobado. `demo` sin `--pause-after` ejecuta un trabajo nuevo completo. La base se guarda en `logs/orchestrator.sqlite3`; no la borres si quieres conservar el historial. Puedes elegir otra base con `--db RUTA` antes del subcomando.

Si se interrumpe el proceso mientras un trabajo está `running`, comprueba que el ejecutor anterior se haya detenido por completo antes de recuperar:

```powershell
.\.venv\Scripts\python.exe orchestrator_cli.py recover --job ID --confirm-stopped
.\.venv\Scripts\python.exe orchestrator_cli.py resume --job ID
```

`recover` invalida al dueño anterior, registra el intento como interrumpido y vuelve a poner la tarea en pendiente. No es recuperación automática ni continuación exacta de una generación interrumpida. Para un trabajo `failed`, `resume --job ID --retry-failed` reintenta la tarea fallida sin perder el intento anterior. No usar recuperación simultáneamente con un ejecutor activo. `needs_review` requiere intervención futura; no se reintenta automáticamente.

## Alcance

- SQLite: trabajos, tareas, intentos, eventos persistentes con UTC.
- Dependencias del plan: solo se ejecuta una tarea cuando sus predecesoras terminan; resultados directos completos transmitidos al especialista siguiente.
- Contrato de palabras y permisos proporcionado explícitamente por cliente confiable; no extracción automática desde texto. El límite de palabras se aplica a cada entregable en este piloto; falta consolidar y validar un entregable final único.
- Snapshot de perfil y prompt; si cambia desde la creación del trabajo, se bloquea la ejecución en lugar de mezclar configuraciones.
- Hallazgos no estilísticos de Quality detienen el trabajo en `needs_review`; no se verifica todavía la validez semántica de los hallazgos.
- No hay balanceo de nodos, ejecución paralela, correcciones automáticas, RAG real en el flujo, ni cancelación en caliente. La CLI usa fixtures específicos del demo; no es una interfaz de ejecución arbitraria.
- No publicar bases de datos o logs con datos privados en GitHub.
