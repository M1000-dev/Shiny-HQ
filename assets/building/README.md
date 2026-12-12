# Contrato del edificio

Recurso definitivo pendiente. `ui/components/BuildingScene.qml` dibuja una estructura geométrica provisional; no utiliza `design/shiny_hq_mockup.png` como fondo.

- Lienzo lógico: **1000 × 650**, relación **20:13**. Entregar PNG RGBA transparente de 1000 × 650 o 2000 × 1300, sin deformar la perspectiva.
- Dejar nombres, estados y controles fuera del bitmap: son componentes interactivos QML.
- Capas recomendadas: `background.png`, `structure.png`, `foreground.png`, `lights.png`, todas alineadas en el mismo lienzo. La versión inicial acepta una composición transparente mediante `BuildingScene.buildingSource`; las capas adicionales se pueden incorporar en QML sin tocar Python.
- Las regiones de `BuildingScene.rooms` utilizan `x`, `y`, `w`, `h` normalizados respecto a ese lienzo, con origen arriba a la izquierda. Se escalan uniformemente y se compensan los márgenes de letterboxing. Cada región conserva su identidad y selección, independientemente del recurso visual.
- Identidades: `knowledge`, `core`, `quality`; `research`, `education`, `development`, `security`; `creative`, `business`, `data`, `productivity`. `knowledge` es un recurso auxiliar.
- Capas lógicas: fondo/edificio 0–1, rótulos 10, entidades y regiones interactivas 20, robots dentro de cada entidad. Las capas de primer plano deben evitar capturar eventos del ratón destinados a las entidades.
- Imágenes con `smooth: false`, `Image.PreserveAspectFit`; no interpolación que deforme Pixel Art. Los recursos definitivos deben entregarse con licencia/procedencia y una previsualización de los tres niveles.

Ejemplo de ruta desde el componente: `../../assets/building/structure.png`. Para sustituir también las estaciones provisionales, editar únicamente `DepartmentRoom.qml`; el adaptador y los motores no necesitan cambios.
