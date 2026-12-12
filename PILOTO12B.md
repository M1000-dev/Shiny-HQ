# Piloto 12B — Continuidad conversacional y revisión de código

Base: Piloto 12A.1. Sin cambios de infraestructura, modelos, permisos, bases originales, arte o animaciones.

- El compositor muestra «Continuar tema» al seleccionar un encargo completado. Activado por defecto en ese caso; desmarcar permite iniciar un encargo independiente. Al aceptar un nuevo encargo se restablece la selección.
- Se conservan hasta dos turnos anteriores (1200 caracteres de solicitud y 2800 de respuesta por turno; el recorte se identifica). El contexto se guarda como snapshot en las opciones del nuevo encargo, separado de la solicitud actual. No hereda permisos web, adjuntos, límites, fuentes ni exportaciones. El usuario puede volver a adjuntar o autorizar una búsqueda. El contenido previo es enviado al modelo local/remoto autorizado como datos históricos, no como evidencia verificada. No es memoria ilimitada ni chat completo.
- Core, especialistas y Quality reciben el contexto; los requisitos literales se validan contra la solicitud actual, no contra textos antiguos. Los encargos históricos se conservan; no hay migración destructiva.
- Para código se refuerzan las instrucciones de comprobación de APIs, entradas y geometría. La exportación Python conserva la validación sintáctica y añade advertencias estáticas sobre eval/exec y mezcla directa de pack/grid sobre un mismo identificador de widget. Son indicios conservadores, no una auditoría completa ni prueba de error en ejecución; no bloquean ni modifican el código, y no se ejecuta. Las advertencias se muestran debajo del archivo creado.
- Se mantienen el botón único de carpeta, el historial y los límites dinámicos.

Validación local: 225 pruebas detectadas, 211 aprobadas, 14 omitidas por falta de PySide6. Siete nuevas pruebas aprobadas con proveedores dobles, no inferencia real. Falta comprobar Windows/QML, continuidad semántica real y ejecución del programa por el usuario en un entorno apropiado. La estabilidad de sesiones largas no queda demostrada por estas pruebas.

Instalar con el verificador de hashes y respaldo automático. Probar «Explícame qué son las matrices» seguido de «Dame otro ejemplo» con Continuar tema marcado; para una solicitud independiente, desmarcarlo. Las conversaciones anteriores no se cargan globalmente ni se transmiten a Wikipedia.
