# Piloto 12C — alcance de evidencia y exportación

Corrección pequeña sobre 12B. No modifica Qt, recursos gráficos, modelos, servidores ni datos persistidos. Los encargos terminados anteriores siguen consultables; los encargos pendientes anteriores no deben reanudarse con el contrato nuevo (12.3).

## Cambios
- La revisión estática de código recibido como dependencia puede usar ese código directamente. Si la biblioteca se consultó de forma opcional, los pasos intermedios no están obligados a citar documentos ajenos a su objetivo. La referencia final y las referencias explícitas de cada objetivo, Research y la biblioteca requerida permanecen obligatorias. Se conservan las validaciones de IDs y los bloqueos por hallazgos factuales o no verificados.
- Si la biblioteca no existe en una instalación de escritorio, el trabajo opcional no documental puede continuar sin ella, con advertencia. No se crea una biblioteca ficticia; las solicitudes que necesitan fuentes siguen bloqueadas. Los errores de índice o de transporte no se ocultan.
- Se eliminan instrucciones contradictorias del planificador respecto a PDF/Python. Solo el paso final prepara el contenido PDF para la herramienta. Quality evalúa el contenido antes de exportar, no exige un archivo físico antes de que el backend lo cree. No se altera el exportador ni se permite ejecutar código generado.

## Validación y límites
231 pruebas detectadas: 217 aprobadas y 14 gráficas omitidas en este entorno. Seis nuevas pruebas de regresión, incluyendo un PDF real con contenido de un proveedor de prueba. No se ejecutaron inferencias remotas; faltan pruebas de Windows y del encargo exacto del compañero. Los mensajes de error reportados no identifican por sí solos la causa. Si reaparece un bloqueo, conservar la bitácora completa y los hallazgos de Quality; no aprobar automáticamente ni incrementar correcciones sin diagnóstico.
