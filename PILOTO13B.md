# Shiny HQ v2 · Piloto 13B

**12 de diciembre de 2026 · Entrega local para el Deskathon**

## Resumen ejecutivo

La sede recupera el edificio del diseño original mediante recursos independientes. El usuario puede seleccionar las once estaciones, ver el estado de Core, abrir el historial por conversaciones, preparar consultas en un panel flotante y leer entregas con formato. El escritorio mantiene el motor de 13A, sus controles de privacidad, Quality y la integración de exportación a Deska.

[Comparar capturas en el navegador](evidencia/comparar.html) · [Instalación](LEEME.md) · [Demostración](DEMO_DESKATHON.md)

![Estado de espera a 1680 × 1000 con proveedor desconectado y biblioteca temporal](evidencia/despues/idle_1680x1000.png)

## Auditoría y restauración

La copia portátil contenía 173 archivos en el manifiesto, sin directorio Git. Se revisaron el lanzador pilot10.py, el puente y las proyecciones de src/desktop, los componentes QML, los scripts de movimiento, las habitaciones y atlas previos, la configuración, las pruebas, las notas anteriores y el panel Deska. Los 273 casos originales pasaron antes de editar en 31,251 s. La captura inicial con preview_pilot10b.py registró siete imágenes sin avisos y confirmó que las bases originales no cambiaron.

El respaldo de interfaz, herramientas, manifiesto y documentos está en logs/restauracion13A.zip. El de bridge.py y service.py está en logs/restauracion13A-backend.zip. Son exclusivamente locales. Se reconstruyó una copia independiente de 13A y se comprobaron los 173 hashes antes de tomar la serie comparativa. Para restaurar, usa una carpeta separada, conserva los originales sin cambios, superpón el primer respaldo en la raíz, el segundo en src/desktop y contrasta con el manifiesto de 13A. No reemplaces bases ni documentos personales.

## Comparación visual

El [mockup aportado](design/shiny_hq_mockup.png) mide 1672 × 941. En 13A el edificio se componía de salas planas con etiquetas repetidas. A 1100 × 700 quedaba parte del piso inferior fuera del área visible. En 13B se mantiene la vista frontal en perspectiva, el cubo de la azotea, el escalonamiento de dirección, los tres pasillos, los monitores, las plantas y los reflejos del ascensor. La escena conserva la proporción 966 × 704 y centra el sobrante. En ventanas estrechas el menú se contrae y se puede desplegar con la flecha.

| Ventana | Base | Rediseño |
|---|---|---|
| 1100 × 700 | [13A](evidencia/base13A/idle_1100x700.png) | [13B](evidencia/despues/idle_1100x700.png) |
| 1220 × 760 | [13A](evidencia/base13A/idle_1220x760.png) | [13B](evidencia/despues/idle_1220x760.png) |
| 1440 × 900 | [13A](evidencia/base13A/idle_1440x900.png) | [13B](evidencia/despues/idle_1440x900.png) |
| 1680 × 1000 | [13A](evidencia/base13A/idle_1680x1000.png) | [13B](evidencia/despues/idle_1680x1000.png) |
| 1920 × 1080 | [13A](evidencia/base13A/idle_1920x1080.png) | [13B](evidencia/despues/idle_1920x1080.png) |

La comparación utiliza la aplicación real en Qt offscreen, un proveedor de pruebas, un documento temporal y SQLite desechable. No se consultaron modelos ni se comprobó conectividad real. La referencia muestra actividad ilustrativa. El panel derecho de 13B en reposo ofrece accesos y ejemplos editables. La tipografía es Segoe UI. Los letreros del edificio siguen siendo parte del arte rasterizado y pierden detalle al reducirse. Los nombres y estados también se leen en las ayudas y fichas.

## Implementación y archivos

- **Edificio.** tools/build_pilot13b.ps1 separa la zona arquitectónica del recurso proporcionado por el equipo. assets/pilot13b contiene una estructura transparente en las zonas interactivas, 11 salas, 11 variantes vacías y 11 sprites con contorno propio. El generador usa System.Drawing en Windows PowerShell y solo hace falta para regenerar el arte. El escritorio carga los PNG incluidos. No hay material gráfico de terceros añadido. Los recursos de 10B se conservan por compatibilidad histórica.
- **Movimiento.** ui/components/BuildingScene.qml, DepartmentRoom.qml, PixelRobot.qml y TransferRobot.qml conservan los estados de RobotMotion.js y la selección de eventos de Transfers.js. Los personajes parpadean, se inclinan y muestran señales de trabajo, corrección o revisión. El origen se oculta al viajar. La ruta usa el eje 535 y las pasarelas 316, 480 y 662 en coordenadas del arte. Se recalcula la posición al redimensionar. Los cambios de sección y la pausa de movimiento limpian el viaje. Si coinciden transferencias se conserva la pendiente más reciente. La bitácora sigue siendo el registro completo.
- **Navegación.** ui/Main.qml y ui/components/CoreSummary.qml muestran el director, el agente del encargo seleccionado cuando se conoce, diez departamentos, perfiles registrados, documentos y disponibilidad según los datos del puente. Knowledge Center es auxiliar. [Ficha de Core](evidencia/despues/core.png).
- **Compositor.** ui/components/RequestBox.qml y ShinyButton.qml usan seis SVG nuevos en assets/icons. Incluyen envío con Ctrl + Enter, Nuevo chat, adjunto local, [biblioteca](evidencia/despues/synthetic_library.png), [web](evidencia/despues/synthetic_web.png) y [opciones](evidencia/despues/options.png). Escape cierra el panel. Abrirlo no modifica las dimensiones del edificio ni concede permiso. Al enviar una consulta pública se mantiene la confirmación de 13A.
- **Conversaciones.** ui/pages/CatalogPage.qml y ThreadBrowser.qml usan el índice de src/desktop/service.py, ampliado con previousJob y desempate por rowid. src/desktop/bridge.py expone threads y threadsChanged a partir de chatId, sin nuevas tablas ni consultas por fotograma. Se conserva historyModel. La selección de un turno mantiene la rama persistida. [Ejemplo con dos ramas](evidencia/despues/synthetic_history.png).
- **Ejecución.** ui/components/ExecutionPanel.qml y StartPanel.qml muestran actividad, tareas, dependencias y segmentos de entregas revisadas según task.reviewed. Los segmentos no predicen duración ni orden de ejecución. La aprobación sigue dependiendo del estado final. [Ejecución](evidencia/despues/synthetic_execution.png) · [Ascensor con evento controlado](evidencia/despues/synthetic_transfer.png).
- **Resultados.** ui/components/Answer.js escapa el contenido y genera etiquetas fijas para títulos, listas, negritas, código, tablas sencillas y algunos índices y exponentes. Los enlaces quedan como texto. No se interpreta HTML externo, no se ejecuta código y no se cargan imágenes remotas. Se mantienen referencias, limitaciones, versiones, PDF y exportación JSON. El nuevo método copyInspection copia el texto original ampliado. [Resultado](evidencia/despues/synthetic_result.png) · [Respuesta larga](evidencia/despues/synthetic_long.png).
- **Entrega.** tests/test_pilot13b.py, tools/preview_pilot13b.py, evidencia/, LEEME.md, DEMO_DESKATHON.md, PILOTO13B.md y SHA256SUMS.txt completan el paquete. Se conservan los archivos originales de Deska.

## Pruebas e incidencias

En Windows se reutilizó el entorno virtual existente con Python 3.12.10 y PySide6 6.12.1. No se realizó una instalación limpia. El ZIP contiene dependencias declaradas, sin entorno ni instaladores.

1. Las 273 pruebas originales pasaron antes y después de los primeros cambios. No se modificó ninguna de ellas.
2. La primera revisión mostró recortes en palabras y política documental. Se amplió el popup. Un cálculo circular en el ancho del historial produjo dos avisos de Qt. Se estabilizó la columna y se repitió la captura. También se ajustó la barra lateral tras detectar el botón de movimiento parcialmente fuera de la ventana a 1440 × 900.
3. Una de las ocho primeras pruebas nuevas agotó la espera por el historial. Una actualización podía llegar durante la lectura inicial y perderse. Se consolidan las solicitudes pendientes en una lectura posterior. Pasaron las ocho al repetir la ejecución. Se añadió una novena comprobación de límites de la barra lateral con y sin trabajo activo.
4. **282 pruebas aprobadas** en 39,282 s en el proyecto. Incluyen las nueve nuevas de arte, controles y consentimiento, identidad de ramas, selección, formato seguro, ruta y regreso, exportación y apertura, navegación, minimización y dimensiones. Se verificó la solicitud de apertura del PDF y la carpeta mediante un doble de QDesktopServices. No se abrió un lector externo.
5. La serie final de 18 capturas terminó sin avisos QML. Se ejercitaron cinco resoluciones, maximización, restauración, minimización, secciones, selección y cierre. El script usa una respuesta y eventos sintéticos para los escenarios especiales. No representan inferencia real ni actividad guardada del usuario.

## Ejecución y verificación

Desde PowerShell, una vez instalados los requisitos de LEEME.md:

    .\.venv\Scripts\python.exe pilot10.py
    .\.venv\Scripts\python.exe -m unittest discover -s tests -q
    .\.venv\Scripts\python.exe tools/preview_pilot13b.py logs/revision_local

La entrega usa una lista explícita de fuentes, pruebas, recursos y documentación con hashes de la configuración original. Se excluyen credenciales, bases, registros, resultados privados, modelos y entornos. El manifiesto contiene SHA-256 de cada archivo salvo el propio manifiesto.

## Límites y siguientes verificaciones

El recorte de los robots y la reconstrucción de fondos pueden mostrar contornos o detalles simplificados durante el movimiento. Core se representa tras su consola. Las poses se animan en QML sobre sprites y no tienen fotogramas dibujados a mano para cada gesto. El formato es un subconjunto de Markdown y no incluye un motor de LaTeX. Falta comprobar en pantalla física con escalado de Windows, en sesiones largas y con modelos autorizados. Se conserva --diagnose-freeze. No se atribuye una causa ni se declara resuelto el bloqueo intermitente de Qt.

La siguiente prioridad es probar importación, copia y guardado en el cliente real de Deska y su Marketplace. Tampoco se validaron SHINY-01, SHINY-02 ni Brave con credenciales reales. No se modificaron SSH, Tailscale, Ollama ni los modelos.
