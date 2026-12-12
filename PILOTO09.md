# Piloto 09 — planificación dinámica persistente

Implementación sobre `desarrollo-piloto09`, compatible con Python 3.12 y sin dependencias nuevas. El punto de entrada es `pilot09.py`. `main.py` y `pilot08.py` conservan sus interfaces anteriores.

## Ejecución

Desde la raíz del repositorio, con el túnel autorizado ya disponible:

```powershell
python -m unittest discover -s tests -v
python pilot09.py run --task "Responde con una sola frase breve: ¿cuánto es 2 + 2? Máximo 20 palabras. Sin internet." --max-words 20 --web forbidden --documents off
```

Prueba documental con una solicitud que admite Research y Education:

```powershell
python pilot09.py run --task "Investiga en RFC 793 cuál es la figura del diagrama de estados TCP. Después, a partir de esa evidencia, prepara una breve guía educativa que explique su referencia. Usa solo evidencia suministrada. Máximo 100 palabras. Sin internet." --max-words 100 --web forbidden --documents required --query "TCP state diagram RFC 793 Figure 6"
```

Core decide el plan; el comando no impone departamentos. Para otra solicitud, cambia `--task`. `--query` es opcional y repetible hasta tres veces. `--document ID` filtra por el identificador del documento de la biblioteca, no por su título ni su ruta.

```powershell
python pilot09.py list
python pilot09.py status --job ID
python pilot09.py resume --job ID
python pilot09.py resume --job ID --retry-failed
python pilot09.py recover --job ID --confirm-stopped
python pilot09.py resume --job ID
```

`recover` solo debe usarse tras comprobar que el proceso anterior terminó. No es una cancelación de procesos activos. `run --max-tasks 1` pausa después de una entrega revisada; `resume` continúa desde allí. Un trabajo terminal no vuelve a inferir al ejecutar `resume`.

La CLI usa inferencia REAL exclusivamente. Las pruebas unitarias usan dobles locales, incluso cuando prueban las protecciones del modo `real`; no son benchmarks de modelos.

Opciones globales, antes del subcomando:

```powershell
python pilot09.py --node SHINY-01 --jobs-db logs/pilot09_jobs.sqlite3 --quality-db logs/pilot09_quality.sqlite3 --knowledge-db knowledge/knowledge.sqlite3 list
```

Los tres archivos deben ser distintos. Las bases predeterminadas del Piloto 08 están protegidas frente a su selección accidental. `status`, `list` y `recover` no consultan Ollama.

## Flujo y decisiones arquitectónicas

1. Guarda la solicitud y su contrato antes de contactar al modelo. Reconoce límites numéricos explícitos como «máximo 120 palabras», «hasta 120 palabras» o «at most 120 words» y prohibiciones simples de web. Rechaza conflictos con los flags. Otras formulaciones permanecen en la solicitud y se recomienda explicitar su límite mediante `--max-words`.
2. Core produce un plan con modo, requisitos citados literalmente, objetivos, dependencias, decisión documental y consultas. Se registra la propuesta antes de validarla. Se rechazan ciclos, referencias futuras, departamentos desconocidos, modos incompatibles, requisitos inventados y cambios del contrato.
3. Un reintento explícito de planificación recibe el error anterior y, cuando está disponible, la propuesta rechazada. No se corrige silenciosamente un plan inválido ni se relaja su esquema.
4. `auto` usa la decisión de Core; `required`, `--query` o `--document` fuerzan recuperación. Research requiere documentos. `off` no permite ejecutar un plan que declare necesitar documentos: produce `needs_evidence`.
5. Recupera con BM25 + embeddings reales usando el modelo configurado. Abre SQLite con `mode=ro` y `query_only`, sin importar documentos ni crear/reindexar vectores. Exige cobertura completa, conserva IDs y SHA256 y guarda la evidencia como una instantánea del trabajo.
6. Ejecuta cada tarea con el motor persistente existente y la revisa con Quality antes de habilitar dependientes. Transfiere la última versión revisada, incluyendo limitaciones. Los resultados son datos: nunca se ejecuta código generado.
7. Quality conserva versiones, hallazgos y regresiones. Solo intenta correcciones de requisitos respaldados por una cita literal del usuario en `detail`: `Requisito: «cita» ...`. Un requisito sin ese respaldo se transforma en `unverified`. También bloquea requisitos con IDs de evidencia o lenguaje sobre hechos, fuentes, datos o verificación, para impedir correcciones factuales mal etiquetadas. Este filtro es conservador y puede exigir revisión humana de observaciones legítimas. `factual` y `unverified` detienen el flujo, incluso si tienen citas documentales.
8. Si hay más de una tarea, `core.coordinator` recibe todas las entregas revisadas y produce una consolidación que vuelve a pasar por Quality. Las limitaciones de las entregas se conservan también en el resultado final.

`DynamicEngine` compone `Engine` y `QualityEngine`, sin sustituirlos. Cada trabajo padre tiene un propietario exclusivo y cada tarea un ID de hijo determinista. Los puntos de control permiten recuperarse si el proceso termina después de guardar una revisión y antes de registrarla en el padre. Las transacciones SQLite se liberan durante las llamadas reales al proveedor. No hay promesa de inferencia «exactamente una vez»: si se corta el proceso antes de guardar una respuesta recibida, ese intento debe repetirse.

Se guardan las configuraciones y prompts de los agentes seleccionados para impedir reanudaciones con cambios silenciosos. Los eventos incluyen aceptación, propuestas, validación, recuperación, tareas, selección de modelo/nodo, revisiones y cambios de estado. `status` expone los eventos del padre y los eventos, intentos y versiones de sus hijos, enlazados por ID. Las respuestas JSON decodificadas se registran antes de validar su contrato: una entrega inválida permanece en el intento y una revisión inválida permanece en `response.received`. Una salida que no llega a decodificarse como JSON conserva el error del proveedor, no su texto bruto.

## Proveedores y nodos

`NodeRouter` consulta `/api/tags` antes de cada operación y solo selecciona un nodo habilitado que anuncie el modelo exacto requerido. No sustituye, descarga ni entrena modelos. Por defecto solo considera SHINY-01. Los endpoints deben ser túneles HTTP locales; las solicitudes evitan proxies del entorno y redirecciones.

La lista de candidatos es un punto de extensión: en el futuro se podrán pasar varios `--node` explícitos, una vez autorizados y configurados. El segundo nodo actual no se habilita. El fallback solo selecciona entre los candidatos antes de inferir; no repite automáticamente una inferencia fallida en otro nodo. Las tareas siguen siendo secuenciales, sin clúster ni programación paralela.

## Estados

| Estado | Significado / siguiente acción |
| --- | --- |
| `queued` / `running` | Pendiente / proceso propietario en ejecución. |
| `paused` | Punto de control guardado; ejecutar `resume`. |
| `planning_failed` | Error de proveedor o plan rechazado; inspeccionar y usar `resume --retry-failed`. |
| `needs_clarification` | Core solicita un dato esencial; crear una nueva solicitud con la respuesta incorporada. |
| `needs_evidence` | Recuperación imposible, vacía, deshabilitada o índice incompleto; resolver la causa y reintentar. Si el bloqueo procede de `--documents off`, crear un trabajo nuevo con la recuperación habilitada: las opciones del trabajo guardado son inmutables. |
| `failed` | Error en ejecución o revisión; inspeccionar intentos y eventos antes de reintentar. |
| `needs_review` | Hallazgo factual/no verificado o ausencia de referencias exigidas; no hay corrección automática. |
| `correction_limit` | Se agotaron las correcciones permitidas; requiere revisión. |
| `reviewed_no_blockers` | Inferencia real, contratos validados por código y revisión sin bloqueantes; **no es verificación factual independiente**. |
| `needs_real_validation` | Resultado simulado de las pruebas/API en modo mock; no se presenta como inferencia real. |

Código de salida de ejecución: `0` para `reviewed_no_blockers`, `1` para errores de planificación/ejecución, `2` para estados incompletos o pendientes. `status` y `list` devuelven `0` cuando la consulta se realizó correctamente.

## Límites y riesgos

- Máximo seis tareas propuestas, con objetivos de hasta 240 caracteres, más una consolidación; cero a dos correcciones por entrega. Hasta 12.000 caracteres de solicitud y límites explícitos de hasta 600 palabras. Cero significa sin límite explícito de palabras, sujeto al presupuesto de salida del modelo existente. Se pide al especialista margen de brevedad, pero el límite real siempre se comprueba contando palabras mediante código; nunca se recorta la entrega automáticamente.
- Los presupuestos de contexto/modelos existentes se conservan. Una cadena larga con evidencia, dependencias e historial puede exceder el contexto útil. La salida truncada se rechaza mediante el contrato de Ollama; aún falta un presupuesto exacto de tokens de entrada y compresión de contexto que preserve evidencia.
- La planificación y la evaluación semántica dependen de modelos. Una cita literal prueba la procedencia del texto, no que el modelo haya interpretado correctamente el requisito. Tampoco un ID documental demuestra que su fragmento respalde una afirmación. Estas comprobaciones no sustituyen una revisión independiente.
- La recuperación híbrida puede devolver fragmentos poco pertinentes. La presencia de resultados y la cobertura completa no equivalen a suficiencia semántica. Research/Quality deben reconocer limitaciones; los hallazgos no verificados bloquean dependientes.
- No hay web, ejecución de código, Qt, editor de planes, resolución manual de hallazgos ni clúster. Los permisos no se amplían aunque un plan o `--web allowed` los mencione.
- La recuperación presupone que el proceso anterior terminó. No hay expiración automática de propietarios ni recuperación segura de trabajadores remotos activos.
- Los archivos de configuración privada, biblioteca, bases y registros siguen fuera de Git. No se publicó ni se creó un PR.

## Archivos

Nuevos: `pilot09.py`, `src/orchestration/dynamic.py`, `src/providers/routing.py`, `src/policies/requirements.py`, `tests/test_pilot09.py`, `PILOTO09.md`.

Actualizados: `README.md`, `src/agents/core/contracts.py`, `src/agents/core/service.py`, `src/agents/specialist.py`, `src/orchestration/engine.py`, `src/quality/engine.py`, `src/providers/ollama.py`, `src/storage/knowledge.py`, `src/storage/hybrid.py`.

## Validación realizada el 11 de diciembre de 2026

- Línea base: **67/67** pruebas existentes, antes de editar.
- Suite completa tras la implementación: **114/114**, cero fallidas; **47 nuevas**. Incluye planificación, contratos, dependencias, consolidación, citas, modos, recuperación, reintentos, bloqueo de correcciones sobre fuentes, persistencia de respuestas inválidas, lectura sin escritura y CLI.
- Prueba REAL directa en SHINY-01: trabajo `aa3f47c5afc847c8b27350ac4371d61b`, modo `direct`, `reviewed_no_blockers`, respuesta de siete palabras. Core eligió no activar departamentos especializados.
- Prueba REAL documental con reanudaciones: trabajo `a23c6fe4b5e44ed58d2ae71b59d550f3`, Research → Education → Core coordinador, revisión de Quality en las tres entregas, `reviewed_no_blockers`, respuesta final de 92 palabras y cita E2.
- Durante esa prueba se rechazaron dos planes incompatibles y una entrega de Education que excedía el límite. Se conservó el trabajo previo y se continuó mediante reintentos explícitos. El caso también reveló una observación sobre fuentes etiquetada como requisito; se añadió y probó el bloqueo conservador descrito arriba. La revisión inicial de Research de ese trabajo precede a ese último refuerzo.
- Prueba REAL final desde cero con todas las protecciones finales y filtro al documento RFC 793: trabajo `f4fdd94912b442018c4e0524af0e9884`, **`reviewed_no_blockers`**, una propuesta de plan válida, tres ejecuciones de tareas sin fallos y revisión de Quality en las tres. Research tuvo una versión; Education y la consolidación tuvieron dos versiones cada una, por las correcciones automáticas de requisitos. Entrega final de **89 palabras**, cita E1. No necesitó reintentos manuales. El detalle de comprobación queda en `logs/pilot09_final_validation.json`, fuera de Git.
- La biblioteca conserva cuatro documentos y 426 fragmentos. La huella SHA256 del archivo coincide antes y después de las lecturas documentales.

Estas ejecuciones son pruebas controladas, no una evaluación general de precisión factual ni de todos los departamentos/modelos. Los fallos intermedios son parte del historial y no se presentan como ejecuciones limpias.

## Siguiente fase

Medir estabilidad, latencia y pertinencia documental con una batería de solicitudes reales de distintos departamentos. Después, añadir gestión explícita del presupuesto de contexto, revisión humana de hallazgos y una interfaz que consuma los eventos persistidos. Validar un segundo nodo autorizado antes de introducir concurrencia.
