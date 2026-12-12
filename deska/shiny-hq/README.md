# Shiny HQ — panel de informes

Panel comunitario local. No conecta al servidor ni ejecuta inferencia. Importa exclusivamente el informe JSON generado por Shiny HQ al pulsar **Resultado → Exportar a Deska**. Muestra el resultado revisado, el plan ejecutado, referencias y limitaciones. Usa el SDK de Deska para título, copiar y guardar texto, con interacción explícita. No almacena el informe de forma persistente; al recargar se vuelve a seleccionar el archivo. No hay red ni sincronización. Un informe puede contener información personal en la propia respuesta: revísalo antes de compartirlo.

1. En Deska, Marketplace → Yours / My panels → Create a panel → Load a folder.
2. Selecciona esta carpeta (la que contiene `panel.json`), no el repositorio completo.
3. En Shiny HQ crea un encargo, deja terminar Quality y abre Resultado → Exportar a Deska.
4. En el panel, Abrir informe y selecciona el JSON de `outputs/shiny/`.
5. Comprueba las pestañas Resultado, Equipo, Fuentes, y Copiar/Guardar. No se muestran actividades inventadas.

Referencias oficiales: https://www.deska.dev/docs/panel-manifest ; https://www.deska.dev/docs/panel-sdk ; https://www.deska.dev/docs/panel-debugging . No se ha validado en un cliente Deska real ni enviado al Marketplace. Cargar carpeta y validar antes de grabar la demo. Para publicar, sigue los requisitos de Deska, incluyendo capturas y revisión.
