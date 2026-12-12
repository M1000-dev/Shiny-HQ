# Piloto 12A — estabilidad y archivos Python

Base: Piloto 12, candidato de entrega. El último trabajo del usuario quedó registrado como `reviewed_no_blockers` pese al congelamiento reportado. No se conoce todavía la causa exacta; se reducen factores de carga observados en el código.

## Cambios
- La interfaz QML recibe una proyección compacta; Python conserva el historial completo y los detalles de eventos y entregas. Los modelos de eventos/versiones solo transfieren campos de presentación. La pestaña Resultado se carga al seleccionarla. Los trabajos terminales dejan de consultarse periódicamente; al reanudar, refrescar, seleccionar o exportar se vuelve a consultar el estado. El índice de proyectos solo lee metadatos, y el resultado se carga al pulsar Leer resultado.
- Las consultas de estado usan transacciones de lectura (`query_only` y `BEGIN`) en lugar de reservar el escritor con `BEGIN IMMEDIATE`. No se cambia el esquema ni se elimina información. Las consultas aún pueden competir con escrituras bajo el modo de journal existente.
- `pilot10.py --diagnose-freeze` activa un watchdog de diagnóstico optativo. Si el bucle gráfico no responde durante 15 s registra pilas de Python en `logs/gui-freeze.log` (puede no explicar bloqueos nativos de Qt). No incluye un mecanismo de cancelación forzada de inferencia.
- El compositor permite cancelar una aclaración y empezar otro encargo, sin alterar el estado ni borrar el anterior. Una respuesta inequívoca como «No, gracias» también cierra la vista de aclaración sin generar otro trabajo. Un «no» aislado se sigue tratando como posible respuesta válida a una pregunta sí/no. Core y los especialistas reciben instrucciones para no insistir con preguntas de seguimiento genéricas. La conversación natural todavía necesita validación real.
- Exportación controlada de un único programa Python: solicitudes explícitas de archivo Python activan la capacidad, Core debe planificar Development y el sistema guarda el bloque revisado. En Resultados hay una opción para exportar código Python de una entrega revisada. Se exige exactamente un bloque Markdown etiquetado `python` o `py` con sintaxis compilable, se guarda en un nombre único en `outputs/shiny` y se conserva la respuesta si falla la exportación. Nunca se ejecuta, importa ni abre automáticamente el código generado. Una comprobación sintáctica no demuestra que el programa sea correcto, completo o seguro. No se soporta aún la generación de proyectos de varios archivos.
- Se conservan los recursos 10B, perfiles de inferencia, infraestructura, documentos y datos históricos. Los trabajos antiguos no terminados necesitan un encargo nuevo para los contratos 12.2; su historial permanece accesible.

## Pruebas
- `python -m unittest discover -s tests -q`: 218 detectadas, 204 aprobadas, 14 Qt omitidas en Linux sin PySide6. Nueve nuevas regresiones aprobadas. Sin inferencias reales. La interfaz y el rendimiento bajo carga real en Windows todavía deben verificarse.

## Prueba recomendada en Windows
1. Cerrar Shiny antes de aplicar; conservar túnel SSH.
2. Ejecutar suite completa: `.\.venv\Scripts\python.exe -m unittest discover -s tests -q`.
3. Abrir `.\.venv\Scripts\python.exe -u .\pilot10.py --diagnose-freeze`.
4. Probar una solicitud natural, una despedida y un archivo Python pequeño. Revisar Resultado y Proyectos. No ejecutar automáticamente archivos generados.
5. Si vuelve a congelarse, conservar `logs/gui-freeze.log` y consultar el encargo por `pilot09.py status --job ID`.
