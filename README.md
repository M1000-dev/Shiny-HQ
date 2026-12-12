# Shiny HQ v2 — Piloto 09

Planificación dinámica mediante Core, especialistas reales, recuperación documental y Quality persistentes. Python 3.12, Ollama y biblioteca estándar.

```powershell
python -m unittest discover -s tests -v
python pilot09.py run --task "Responde con una sola frase breve: ¿cuánto es 2 + 2? Máximo 20 palabras. Sin internet." --max-words 20 --web forbidden --documents off
python pilot09.py list
```

Consulta [PILOTO09.md](PILOTO09.md) para comandos, arquitectura, estados, límites y resultados de validación. El estado `reviewed_no_blockers` no equivale a verificación factual independiente. Se mantienen [Piloto 08](PILOTO08.md) y sus comandos.

## Instrucciones históricas del Piloto 01

El siguiente texto describe el alcance original, anterior a los pilotos posteriores.

Extraer el ZIP en la carpeta Shiny-HQ-v2 existente. No incluye .venv ni reemplaza el MVP o benchmark. Python estándar, sin pip.

PowerShell desde la raíz:

    .\.venv\Scripts\python.exe main.py list
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
    .\.venv\Scripts\python.exe main.py demo

Modo demo: respuestas fijas, no IA. No ejecuta tareas de los especialistas. Router y Planner son los únicos perfiles piloto con prompts. Los restantes son candidatos registrados.

Cuando vuelva SHINY-01, con túnel activo, prueba opcional (no necesaria ahora):

    .\.venv\Scripts\python.exe main.py plan --task "Explica derivadas en maximo 120 palabras, sin internet" --web forbidden --max-words 120

Los flags son un contrato explícito suministrado por el cliente, no se extraen automáticamente del texto. No hay herramientas externas conectadas. Un plan no ejecuta departamentos. La validación es estructural, no garantiza exactitud semántica. SHINY-02 queda deshabilitado; puerto 11435 es una propuesta para un túnel futuro. No hay balanceo ni fallback automático. Cambios de configuración en JSON no necesitan modificar el código, pero las capacidades registradas deben verificarse con el servidor antes de uso real.
