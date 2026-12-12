# Shiny HQ v2 — Piloto 02 (actualización incremental)
Requiere Piloto 01. Extraer sobre la raíz existente después de respaldar main.py y config/. No incluye .venv ni modifica el MVP o el benchmark. Reemplaza main.py, config/agents.json y config/departments.json: si personalizaste dichos archivos, fusiona tus cambios. Añade 12 prompts y contratos para especialistas, demo y 10 pruebas nuevas. Los 14 perfiles son pilotos de configuración, no modelos entrenados.

Desde PowerShell:

    .\.venv\Scripts\python.exe main.py list
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
    .\.venv\Scripts\python.exe main.py specialist-demo

El demo usa respuestas predefinidas, sin GPU ni red, con una fuente sintética. El límite usa palabras separadas por espacios. Las referencias se validan por existencia, no por respaldo semántico. Quality no aprueba automáticamente. No se habilitan herramientas, no hay RAG ni ejecución del plan ni prueba de inferencia real. El modo plan anterior queda intacto. Los perfiles pueden configurarse en JSON; se requiere validar capacidades y calidad en SHINY-01.
