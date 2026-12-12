# Shiny HQ — Piloto 12: herramientas y auditoría de entrega

**Base:** Piloto 10B + parche 11. **Alcance:** SHINY-01, RTX 4090, ejecución secuencial. Candidato de entrega, no certificación de producción. Se preservan el diseño Pixel Art, modelos, perfiles de razonamiento, conexiones y datos existentes. No hay integración multinodo nueva.

## Uso

1. Deja terminar el encargo en curso del Piloto 11. Cierra Shiny HQ antes de instalar; conserva el túnel SSH. Los trabajos terminados siguen visibles. Los trabajos pendientes anteriores al contrato 12.1 no se reanudan automáticamente: crea un encargo nuevo para no mezclar contratos distintos.
2. Verifica y aplica el instalador. Instala las dependencias de herramientas en el entorno existente: `.\.venv\Scripts\python.exe -m pip install -r requirements-tools.txt`. No se necesitan nuevos modelos.
3. Ejecuta `.\.venv\Scripts\python.exe -m unittest discover -s tests -q`. Objetivo: 209 pruebas, ninguna fallida ni omitida una vez instalados Qt y las dependencias de herramientas.
4. Abre `.\.venv\Scripts\python.exe pilot10.py`.
5. Escribe una solicitud natural. Ejemplo: «Explícame qué son las matrices y dame un ejemplo sencillo en PDF». Al concluir la revisión, el sistema exporta el PDF. También puedes exportar manualmente cualquier entrega real revisada, desde Resultado.
6. Adjuntar: elige un archivo local TXT, MD, CSV o PDF con texto. Máximo 5 MB, 12 000 caracteres extraídos, 20 páginas en PDF. No OCR, no DOCX/XLSX, no análisis de archivos ejecutables, no lectura arbitraria. Si no cabe, selecciona un extracto. El archivo se lee en local; el texto extraído se envía al modelo de SHINY-01 y se conserva en la evidencia del trabajo. No se envía a Wikipedia. Usa archivos de confianza; el lector PDF no constituye un sandbox.
7. Consulta pública: Opciones → Consultar Wikipedia → escribe una consulta pública separada, por ejemplo «matriz álgebra lineal». Solo esa consulta sale a Wikipedia; no la solicitud completa, ni los adjuntos, ni las entregas. No escribas datos privados en ese campo. Hasta tres introducciones en español, con identificadores W y enlaces canónicos. No hay motor de búsqueda general ni navegación arbitraria. El usuario debe autorizar cada encargo, incluso si pide información actual en el texto. La inferencia continúa en Ollama por el túnel autorizado.
8. Resultado → Guardar PDF / Exportar a Deska → Abrir carpeta de archivos. Los archivos se generan en `outputs/shiny/`, excluido de Git. La exportación JSON incluye título, entrega, plan, referencias usadas y limitaciones, no el texto bruto de evidencias ni las configuraciones. Una respuesta puede contener información personal: revisa el archivo antes de compartirlo. El panel Deska se carga desde `deska/shiny-hq/` y abre ese JSON manualmente.

## Auditoría de cambios

| Hallazgo | Medida aplicada | Riesgo residual |
|---|---|---|
| El RAG utilizaba candidatos por ranking sin pertinencia mínima | Filtro léxico-semántico, máximo ocho referencias / 7000 caracteres de biblioteca, aviso y fallback solo cuando la consulta es opcional y no es investigación ni requiere fuentes | Umbrales heurísticos no calibrados con un corpus amplio; pueden excluir sinónimos o evidencia útil |
| Una referencia irrelevante podía obligar a citarla | Quality permite no citar en pasos intermedios no documentales cuando hay adjunto o consulta pública; Research y la entrega final conservan obligación; referencias desconocidas siguen rechazadas | La cita de un ID no demuestra que la afirmación esté respaldada; los hallazgos factual/unverified siguen bloqueando |
| Core no sabía si había una herramienta real | Capacidades de PDF, adjunto y consulta pública añadidas al contrato; no se habilita ejecución de código ni herramientas arbitrarias | El modelo puede interpretar mal la instrucción; validar con inferencia real |
| Respuestas y referencias podían contener instrucciones externas | Evidencias tratadas como datos no confiables, URLs y destinos fijos, no ejecución de salida, vistas sensibles de texto plano | No existe defensa perfecta contra prompt injection; no utilizar resultados sin revisión humana |
| Un archivo PDF malformado podía retener el proceso de la interfaz | Extracción en proceso independiente con timeout de 20 s y límites explícitos | No es aislamiento de seguridad ni límite estricto de memoria; solo PDF de confianza |
| El exportador podía dar una falsa impresión de trabajo completado | Solo resultados reales revisados; exportación determinista, archivo único, registro de fallo separado | PDF de texto simple, sin imágenes ni ecuaciones renderizadas; los caracteres especiales dependen de la fuente |
| Historial de entregas con advertencias repetidas | Normalización superficial de mayúsculas, espacios y puntuación | No se fusionan advertencias semánticamente similares para evitar perder matices |
| Los permisos de herramientas debían ser independientes del modelo | Permiso específico `public_reference_search`; autorización y consulta exacta por encargo. `web`, `execute_code`, `write_files`, `external_services` permanecen falsos para agentes | El usuario puede introducir una consulta sensible manualmente; no hay detector de PII |
| Deska no debe requerir exponer Ollama | Panel local, importación de informe, sin red ni almacenamiento persistente, SDK para copiar/guardar | No es sincronización ni ejecución en vivo; no se probó el cliente Deska |
| Presupuesto y razonamiento del Piloto 11 | Se conservaron los topes adaptativos y un reintento por truncamiento; revisión de regresiones | No medidos en GPU; no hay continuación automática por secciones ni streaming de respuesta; un encargo que supere los topes puede fallar conservando las entregas previas |

## Validación y alcance real

- Base del Piloto 11 reconstruida de los ZIP del usuario; 188 pruebas, 174 aprobadas localmente y 14 Qt omitidas.
- Piloto 12: 209 pruebas detectadas, 195 aprobadas, 14 Qt omitidas por ausencia de PySide6 en el entorno de construcción. 21 pruebas nuevas aprobadas. No se alteraron las pruebas anteriores.
- Los dobles HTTP y de modelo no equivalen a inferencia real. Se comprobó un flujo real de archivos PDF/JSON utilizando respuestas controladas de prueba. Se generó un PDF de tres páginas, se extrajo su texto y se inspeccionó su primera página renderizada. ReportLab 4.4.9 y pypdf 5.9.0 presentes en el entorno de prueba; el instalador de dependencias permite versiones compatibles posteriores.
- El validador JavaScript del panel aceptó un informe de prueba y rechazó uno no revisado. Los scripts pasan comprobación sintáctica de Node. No se dispone del cliente Deska; probar antes de presentar. La importación comprueba estructura, no firma criptográfica ni origen auténtico de un archivo externo.
- La conexión HTTPS de prueba desde el entorno de construcción no resolvió es.wikipedia.org; la búsqueda se probó con respuestas API controladas. Probar en la Lenovo y respetar políticas de la red. No se afirma que la búsqueda en vivo ya esté operativa.
- No se dispone de Ollama en SHINY-01 ni de Qt en Windows desde este entorno. El usuario confirmó 188/188 del Piloto 11 antes de este parche. Validar las 209 pruebas y una ejecución real antes de presentar.
- El instalador verifica hashes del código anterior y nuevo, crea respaldo junto al repositorio y se detiene ante una versión distinta. No sobrescribe bases de datos, modelos, configuraciones de nodos o recursos visuales. El arranque crea una tabla SQLite adicional para registrar archivos exportados, sin eliminar datos previos.

## Pendientes tras el candidato

1. Validación real del Piloto 11/12 con solicitudes naturales en SHINY-01, registrar tiempo, modelo, tokens, recuperación y VRAM. No afirmar aumentos de inteligencia no medidos.
2. Prueba de interfaz en Windows a resolución habitual y 150 %, comprobar adjuntos y opciones, historial, fichas y estado de robots. Si hay fallo, respaldar diagnóstico y no instalar dependencias pesadas adicionales.
3. Probar consulta pública en vivo, adjunto pequeño, PDF y panel Deska; preparar el video solo con funciones comprobadas. El panel local no garantiza puntos extra ni publicación aceptada.
4. Motor de búsqueda general con adaptadores, OCR/formatos adicionales, recuperación por secciones, streaming, calibración RAG, revisión humana accionable y benchmarks: fuera de este candidato. No hay promesa de que cualquier encargo pueda completarse.
