# Piloto 10B — diseño visual y animaciones

Implementado el 12 de diciembre de 2026 sobre el estado existente del Piloto 10A.3.

## Resultado

Edificio Pixel Art de tres niveles inspirado en `design/shiny_hq_mockup.png`, compuesto por una estructura, once habitaciones y once atlas de robots independientes. El mockup no se carga en la aplicación. Se conserva el logotipo estelar original. La paleta combina azul oscuro, cian, índigo y violeta con iluminación ambiental contenida.

| Nivel | Habitaciones y equipamiento |
| --- | --- |
| 03 | Knowledge Center: estanterías y libros; Core: consola central y paneles de coordinación; Quality: lista de revisión y monitores. |
| 02 | Research: biblioteca y panel documental; Education: pizarra y libros; Development: pantallas de código y torre; Security: consola de vigilancia y escudo. |
| 01 | Creative: lienzo, tableta y útiles; Business: gráficas y maletín; Data: monitores de análisis; Productivity: calendario, reloj y organizador. |

Los robots tienen siluetas y accesorios propios: antena, lupa/tableta, lentes/libros, birrete, audífonos, escudo, boina, corbata/maletín, visor/gráficas, reloj/organizador y equipo de biblioteca. No son únicamente variantes de color.

Se conservan la actividad en lenguaje natural, el plan completo de Core, las entregas y revisiones, la información técnica opcional, las fichas con modelo y servidor, el compositor simplificado, las opciones avanzadas y la pausa tras cada entrega. Las fichas aparecen sobre la escena sin reducir el edificio. Se mejora el contraste del texto secundario y se incorpora control de movimiento, selección por teclado y desplazamiento automático al enfocar habitaciones.

## Estados y animaciones

`RobotMotion.js` interpreta únicamente los estados que ya proyecta el backend. No hay secuencias de demostración, generación de eventos, porcentajes ficticios ni solicitudes a modelos desde las animaciones.

| Estado recibido | Representación |
| --- | --- |
| `idle` | Parpadeo cosmético lento, sin gesto de trabajo. |
| `planning` | Consulta del panel de planificación. |
| `processing` | Trabajo frente a computadora. |
| `retrieving` | Consulta y paso de páginas. |
| `awaiting_review` | Entrega del documento una vez; después permanece quieto. No significa aprobación. |
| `reviewing` | Revisión con lupa sobre documento. |
| `correcting` | Corrección con lápiz sobre documento. |
| `completed` | Presentación del resultado una vez. |
| `paused` | Postura inmóvil de pausa. |
| `error` | Aviso breve, luego permanece visible y quieto. |
| `review`, `clarification`, `planned` | Indicadores estáticos de atención o plan disponible. |
| Desconocido, `pending`, `disconnected` | Quieto; nunca se interpreta como trabajo. |

Si el encargo está pausado, los participantes pendientes se muestran en pausa; los departamentos ajenos al plan y las entregas completadas conservan su estado. Los textos y las revisiones siguen procediendo de la proyección existente. Al abrir un trabajo histórico, se muestran sus estados guardados, no una reproducción del proceso.

Los atlas contienen cuatro cuadros por pose y doce poses. Los ciclos activos tienen intervalos de 240–460 ms. Los temporizadores se detienen al ocultar la escena, minimizar la ventana, desactivar la animación o terminar un gesto único. Las imágenes se generan previamente y se reutilizan; no se dibuja el edificio por cuadro. Los 23 PNG ocupan aproximadamente 232 KiB en disco. No se añadieron dependencias.

## Archivos modificados o añadidos en esta fase

| Ruta | Cambio |
| --- | --- |
| `ui/Main.qml` | Integración de estados, control de movimiento, ficha superpuesta, mínimo 1100×700, aviso de desplazamiento y marca 10B. |
| `ui/Theme.qml` | Mayor contraste del texto secundario. |
| `ui/components/BuildingScene.qml` | Estructura modular, tres niveles, adaptación y desplazamiento cuando falta altura. |
| `ui/components/DepartmentRoom.qml` | Mobiliario independiente, robot por departamento, estados, foco y acceso por teclado. |
| `ui/components/PixelRobot.qml` | Atlas por departamento, poses y temporizadores limitados por estado y visibilidad. |
| `ui/components/RobotMotion.js` | Política de animación y tratamiento visual de la pausa. |
| `pilot10.py` | Evita volver a configurar el mismo estilo de Qt al crear otra instancia de la interfaz en pruebas. |
| `assets/pilot10b/building.png` | Estructura y entorno arquitectónico. |
| `assets/pilot10b/rooms/*.png` | Once habitaciones independientes. |
| `assets/pilot10b/robots/*.png` | Once atlas transparentes. |
| `assets/pilot10b/manifest.json` | Dimensiones, departamentos, poses y procedencia. |
| `tools/build_pilot10b_assets.py` | Generación reproducible del arte original mediante Qt, sin descargas. |
| `tools/preview_pilot10b.py` | Aplicación de validación con copias temporales del historial, capturas y comprobación de integridad. |
| `tests/test_pilot10b.py` | Ocho pruebas nuevas de recursos, estados, temporizadores, tamaños, teclado y funciones preservadas. |
| `PILOTO10B.md` | Este informe. |

Los cambios preexistentes de colaboradores en configuración, backend y pruebas permanecen intactos. No se modificaron modelos, opciones de inferencia, conexiones, servidores, biblioteca ni bases de datos existentes. No se modificó ninguna prueba anterior. El estado inicial y sus hashes se registraron en `logs/pilot10b_initial.json`; la comparación está en `logs/pilot10b_validation/integrity.json`.

## Validación

- Antes de implementar: **164 pruebas aprobadas** (`logs/pilot10b_baseline_tests.txt`).
- Después: **172 pruebas aprobadas**, incluidas ocho nuevas (`logs/pilot10b_final_tests.txt`).
- Aplicación ejecutada en Windows nativo y mediante renderizado fuera de pantalla, con **cero mensajes de QML** en las capturas de validación.
- Capturas revisadas en 1680×1000, 1440×900, 1220×760 y 1100×700; prueba automatizada adicional en 1920×1080.
- Escalado Qt de 150 % comprobado fuera de pantalla. Informes y capturas en `logs/pilot10b_validation/scale150/`.
- Consulta de un encargo histórico real completado, actividad, plan y ficha de Core; no se ejecutaron nuevas inferencias. Las pruebas de fases intermedias usan fixtures aisladas y la proyección real del backend.
- El validador verifica hashes de las bases originales antes y después y bloquea crear, ejecutar o recuperar encargos. No consulta servidores: su indicador de conexión no es una prueba de disponibilidad de los nodos.
- El informe JSON incluye medición del intervalo del bucle gráfico con un temporizador de 20 ms. Incluye redimensionamientos y escritura de capturas; no es una medición de FPS ni de latencia del backend.

Captura general: `logs/pilot10b_validation/history.png`. Ficha contextual: `logs/pilot10b_validation/robot_card.png`. Opciones avanzadas: `logs/pilot10b_validation/advanced_1100x700.png`.

## Uso y reproducción

Aplicación habitual, con el backend existente:

```powershell
.\.venv\Scripts\python.exe pilot10.py
```

Regenerar exclusivamente los recursos propios de esta fase:

```powershell
.\.venv\Scripts\python.exe tools\build_pilot10b_assets.py
```

Validación visual sin modificar las bases originales ni ejecutar inferencias:

```powershell
.\.venv\Scripts\python.exe tools\preview_pilot10b.py --native
```

Todas las pruebas:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

## Límites

- La ventana admite un mínimo de 1100×700 unidades lógicas. Cuando la altura es insuficiente o las opciones avanzadas están abiertas, el edificio tiene desplazamiento vertical visible; se mantienen accesibles todos sus niveles y el compositor.
- El arte es una interpretación modular original del mockup, no una reproducción exacta de su ilustración. Las etiquetas son texto QML legible y los robots conservan sus proporciones al ensanchar la arquitectura.
- La animación refleja el último estado disponible. Si dos eventos ocurren entre consultas del backend, no se reconstruye ni inventa la fase intermedia.
- No se ha realizado una nueva prueba de inferencia remota en esta fase visual. La conectividad y el rendimiento de los modelos no forman parte de esta validación; sus configuraciones se conservaron.
