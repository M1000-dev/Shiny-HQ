# Piloto 12D — transferencias visuales

Implementación pequeña exclusivamente en la interfaz. Se conservan sprites, habitaciones y backend de 12C.

## Transferencias
- Especialista → Quality: evento `inference.started`, fase `review`, enlazado al expediente Quality del especialista.
- Quality → especialista: inicio real de `draft` de versión superior a 1 (corrección).
- Dependencia: `task.created.depends_on` con origen identificado por `task.created` y entrega confirmada por `task.reviewed`. La construcción actual del backend incorpora esas entregas al contexto antes de emitir el evento.
- No se anima la asignación Core → especialista: no se añade una interpretación ficticia de un evento de transferencia.

Un solo viajero simultáneo. Sale con documento, usa corredor y eje vertical central, entrega y regresa (2,4 segundos). La estación del emisor oculta su robot durante el recorrido. Los eventos nuevos sustituyen el recorrido anterior; no hay cola ni espera del backend. Si existen varias dependencias simultáneas se representa solamente la última identificable.

La primera instantánea de cada encargo establece la referencia sin animación. Las claves de eventos impiden repeticiones. Solo se permiten viajes durante una operación activa de este escritorio y del encargo seleccionado, con estado running. Abrir historial, volver a una escena oculta o reactivar movimiento no reproduce eventos antiguos. Cambio de encargo, ocultación, minimizar, desactivar movimiento, redimensionar o finalizar la operación limpian el viaje. El componente desaparece al cerrar la ventana.

## Archivos
- `ui/components/Transfers.js`: selección y deduplicación de eventos.
- `ui/components/TransferRobot.qml`: viajero, documento y recorrido QML.
- `ui/components/BuildingScene.qml`: coordinación, ascensor y limpieza.
- `ui/components/DepartmentRoom.qml`: ocultación del emisor.
- `ui/Main.qml`: estado real y autorización visual de operación activa.
- `tests/test_pilot12d.py`: tres pruebas nuevas con fixtures aisladas.

## Validación
231 pruebas iniciales: primera ejecución con un timeout Qt preexistente; segunda ejecución completa aprobada sin cambiar pruebas. Pruebas nuevas: histórico, duplicados, desactivación, corrección, dependencia aprobada, estación sin duplicado, retorno y limpieza al ocultar.

Resultado completo final en `logs/pilot12d_after.txt`. Captura del viajero de prueba en `logs/pilot12d_transfer.png`. Ejecución nativa: tres resoluciones capturadas, cero mensajes QML y bases originales idénticas (`logs/pilot12d_visual/report.json`). El validador antiguo 10B no completó su secuencia al solicitar el tamaño 1100×700 en esta versión; se documenta su resultado incompleto y no se modifica ese validador ni se presenta como una validación completa.

No se realizaron inferencias reales, cambios de modelos, servidores o bases, ni publicaciones. Las mejoras opcionales de formato de respuestas y fichas quedan fuera de esta entrega para mantener el alcance pequeño.
