# Piloto 08 — Investigación persistente REAL

Parche incremental para la versión acumulada de Pilotos 01–06. No es una distribución completa. No contiene modelos, base documental, configuraciones privadas ni credenciales. No cambia el túnel SSH, Ollama ni los prompts.

## Instalación
Cerrar procesos de Shiny que estén usando estos motores, mantener el túnel SSH. Respaldar el proyecto o al menos los dos engine.py originales. Extraer el ZIP sobre la raíz del proyecto (no sobre src) después de verificar compatibilidad con los hashes de originales incluidos en ORIGINAL_SHA256.txt. Los archivos de datos y los CLIs MOCK no se reemplazan. Ejecutar las pruebas desde la raíz.

```powershell
py -3.12 -m unittest discover -s tests -v
py -3.12 pilot08.py run
```

El comando run realiza una recuperación híbrida, crea un trabajo persistente de Research y enlaza Quality con el mismo ID, usando el primer borrador como versión 1. Las fuentes completas quedan guardadas. El plan de este piloto es explícito y fijo, no una planificación dinámica de Core. No hay herramientas externas ni acceso web. El modo REAL es explícito y los motores originales continúan en MOCK por defecto. Bases nuevas: logs/pilot08_jobs.sqlite3 y logs/pilot08_quality.sqlite3. No abrir estas bases con los CLIs MOCK.

```powershell
py -3.12 pilot08.py list
py -3.12 pilot08.py status --job ID
py -3.12 pilot08.py resume --job ID
py -3.12 pilot08.py resume --job ID --retry-failed
```

Para pausar después de una operación de Quality: `py -3.12 pilot08.py run --max-quality-steps 1`. Reanudar con ID. Si hubo interrupción abrupta y se confirmó que el ejecutor anterior terminó: `py -3.12 pilot08.py recover --job ID --confirm-stopped` y luego `resume`. No usar recover en un proceso activo. Un reintento explícito ante un fallo puede repetir una inferencia; no se garantiza ejecución exactamente una vez.

Consulta más amplia:

```powershell
py -3.12 pilot08.py run --task "Explica TCP, control de flujo y congestion en maximo 250 palabras. Usa solo evidencia suministrada." --max-words 250 --query "TCP connection establishment flow control zero window" --query "Slow Start Congestion Avoidance Fast Retransmit Fast Recovery"
```

Se guardan hasta 8 fragmentos principales y 7000 caracteres de evidencia, sin expansión de vecinos, para limitar el contexto. `--document` permite restringir a un ID documental. No se garantiza que el conjunto cubra todo lo solicitado. Los hallazgos de requisitos pueden provocar hasta dos correcciones; los factuales o no verificables se derivan a revisión humana. `reviewed_no_blockers` significa que el revisor no reportó bloqueos y los contratos básicos se cumplen, no aprobación factual independiente. `executed` solo significa que terminó la fase de generación. La detección de regresiones es exacta, no semántica. Un error de contrato o de inferencia queda registrado y no se aprueba. Este piloto no incluye planificación dinámica, paralelismo, interfaz ni fact-checker independiente.

## Verificación
Se compiló el código y se ejecutaron 11 pruebas de motores con dobles de prueba y módulos auxiliares mínimos en un entorno aislado. El ZIP de Piloto 06 recibido era incremental y no incluía los módulos anteriores; por ello no se pudo ejecutar la suite completa original ni conectar con la RTX 4090. Ejecutar la suite completa y la prueba real en el equipo destino antes de considerar validado este piloto.
