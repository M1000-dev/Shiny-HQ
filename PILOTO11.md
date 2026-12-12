# Piloto 11 — Inferencia adaptativa

Base: Piloto 10B (ZIP Shiny-HQ-v2-Piloto10B-20261212-010228). Conserva la escena, los sprites, las animaciones, el control de Quality y los permisos existentes. La ejecución desktop sigue usando solamente SHINY-01. No se ejecutan herramientas ni código generado; todavía no hay búsqueda web.

## Cambios

- Política de presupuesto en `src/providers/budget.py`, con perfil y versión guardados en los snapshots de los encargos nuevos. Clasificación heurística por longitud, objetivo, palabras indicativas de complejidad, rol y volumen del prompt. No es un clasificador de inteligencia ni un tokenizador exacto.
- Contexto dinámico: 4096/8192/16384, con techo inicial de 16384 para los modelos grandes y 32768 para qwen9/oss/hermes/primus. En Configuración puede establecerse un techo de hasta 32768. No se garantiza que un contexto dado quepa en VRAM; 32768 en modelos grandes es experimental. El límite de generación se calcula con la mitad del techo como máximo (8192/16384) y reserva aproximada para la entrada.
- Razonamiento: Automático, Rápido, Equilibrado, Profundo y Fijo (configuración original). Se traduce a los valores declarados en `config/models.json`; los controles booleanos no distinguen medio de alto. GPT-OSS usa low/medium/high. Los modelos sin control explícito conservan su valor compatible. No se ha contrastado en vivo `/api/show` de cada modelo instalado.
- Si Ollama devuelve `done_reason=length`, el proveedor reintenta como máximo una vez con mayor contexto/salida cuando el techo lo permite. No concatena JSON parcial ni relaja los validadores de entrega/revisión. Si se agota el espacio, el trabajo falla de forma explícita y conserva entregas ya revisadas. No se implementó todavía la división automática de tareas enormes.
- Timeout de socket hasta 600 segundos para inferencias con razonamiento activo o salida grande; las llamadas simples conservan el anterior. No se reintentan automáticamente errores de conexión o JSON inválido.
- Eventos persistidos `inference.budget`, `inference.metrics` y `inference.retry`: contexto/salida, thinking solicitado, conteos y duraciones reportadas por Ollama, y recuperación. El reintento se muestra en la actividad normal. Los datos no contienen la traza de razonamiento ni el contenido del prompt.
- Core recibe instrucciones para entender solicitudes naturales, elegir solo los departamentos necesarios y distinguir tareas generales de investigación con evidencia. También recibe la política documental seleccionada. Las restricciones del usuario no se sustituyen ni se crean permisos.
- Quality recibe el último borrador y todo el historial de hallazgos en inferencias reales, sin repetir el contenido íntegro de versiones anteriores; todas las versiones permanecen en SQLite.
- La interfaz permite configurar modelo generativo, modo de razonamiento, techo de contexto y temperatura por agente. Valida valores y guarda atómicamente `config/agents.json`, con bloqueo de cambios durante encargos en ejecución. Un modelo seleccionado debe estar instalado en SHINY-01. La interfaz no instala ni descarga modelos. El modo fijo conserva las opciones de base, incluida la salida original. Cambiar perfiles afecta futuros encargos; snapshots antiguos siguen protegidos.
- Máximo explícito de palabras ampliado de 600 a 4000 (0 = sin máximo explícito). Es un límite de palabras, distinto del límite físico de tokens.

## Validación

16 pruebas nuevas offline: presupuestos, razonamiento compatible, límite de contexto, reintento, fallo cerrado, ejecución con HTTP simulado y eventos persistidos, edición atómica, bloqueo durante trabajo activo y protección de snapshots. Total detectado: 188; 174 aprobadas y 14 omitidas porque Qt no está disponible en este entorno. No se ha ejecutado ninguna inferencia real ni se ha comprobado el renderizado nuevo de QML en Windows.

## Instalación y prueba real

Cierra Shiny HQ. Extrae el parche fuera del repositorio, verifica con `aplicar_parche.py --repo RUTA`, y solamente entonces ejecuta con `--apply`. No se modifican `config/nodes.json`, `config/agents.json` durante la instalación, bases de datos, modelos, ni arte. Los encargos anteriores se conservan como historial; crea un encargo nuevo para usar esta versión. Un encargo previo no finalizado no puede reanudarse con contratos modificados.

Ejecuta `\.venv\Scripts\python.exe -m unittest discover -s tests -v` desde el repositorio (en PowerShell, anteponer `.` a la ruta de `.venv`, como `.\.venv\Scripts\python.exe`). Objetivo: 188/188. Abre `pilot10.py`. Deja los agentes en Automático para las primeras pruebas.

Pruebas sugeridas:
1. `Hola, ¿qué puedes hacer?` — ruta corta sin consulta documental innecesaria.
2. `Hazme una función de Python que detecte números perfectos y explícame cómo funciona.` — planificación autónoma y entrega completa.
3. `Analiza el diseño de una aplicación de inventario, propón una arquitectura y explica sus riesgos de seguridad.` — encargo con mayor complejidad.

No se especifican departamentos, modos de razonamiento ni prohibiciones artificiales en las solicitudes. Verifica actividad, estado final y exporta el historial técnico. Los modelos no tienen acceso web en esta versión. Si el modelo solicita evidencia documental y no hay documentos pertinentes, la limitación del RAG sigue pendiente. Monitorea VRAM con `nvidia-smi` en el servidor; no se asumen mediciones de hardware.
