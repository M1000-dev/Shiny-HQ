# Contrato de robots

Recurso definitivo pendiente. `PixelRobot.qml` contiene un marcador geométrico de **32 × 32 unidades**, sin humanos, y una luz que se anima exclusivamente durante estados activos auténticos.

- PNG RGBA con fondo transparente. Frame lógico recomendado: **64 × 64 px** (o 32 × 32 para baja resolución), idéntico en todos los estados.
- Ancla: centro inferior, pies sobre la misma línea base. No incluir rótulos, textos de estado ni sombras fuera del frame.
- Estados gráficos previstos: `idle`, `planning`, `processing`, `retrieving`, `reviewing`, `correcting`, `completed`, `clarification`, `review`, `error`, `disconnected`, `paused`.
- Entregar por departamento y estado: `core/idle.png`, `research/processing.png`, etc. El estado `retrieving` de Knowledge Center corresponde a un recurso auxiliar.
- Una imagen estática se conecta mediante `rooms[].sprite` → `PixelRobot.spriteSource`. Se conserva el aspecto y se desactiva el suavizado. No se necesita modificar el backend.
- Para animaciones futuras: atlas horizontal con frames de 64 × 64, sin espaciado; JSON acompañante con `frameWidth`, `frameHeight`, `frames`, `fps`, `loop`, `anchor: [0.5, 1.0]`. Usar `AnimatedSprite` en Qt al incorporar esos recursos. El reproductor de atlas todavía no está implementado.
- Incluir licencia/procedencia de cada recurso. No se han generado ni instalado robots definitivos en este piloto.
