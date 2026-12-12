# Shiny HQ v2 · Piloto 13B

## Instalar en Windows

Extrae el ZIP completo en una carpeta nueva, preferiblemente con una ruta corta. Abre PowerShell donde está `pilot10.py`. Usa Python 3.12 de 64 bits. La instalación necesita acceso a paquetes Python o una copia local de sus dependencias.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt -r requirements-tools.txt
    .\.venv\Scripts\python.exe -m unittest discover -s tests -q
    .\.venv\Scripts\python.exe pilot10.py

El nombre histórico del lanzador se mantiene. Las bases se crean localmente en el primer inicio. La sede, la navegación y la lectura del historial funcionan sin inferencia. En una instalación nueva la biblioteca y el historial están vacíos. Las capturas incluidas usan una biblioteca temporal de prueba.

## Conexión y privacidad

Consulta Infraestructura para comprobar el estado. Solo con autorización vigente se puede usar SHINY-01 a través de la conexión privada indicada por el responsable. El puerto local predeterminado es 11434 en `config/nodes.json` y el host es 127.0.0.1. SHINY-02 está deshabilitado. No se incluyen modelos, claves ni acceso a servidores. No expongas Ollama a internet.

Para investigar, abre Web y especifica únicamente el tema público. Revisa la autorización antes de enviar. Selecciona tú los adjuntos. Los archivos exportados quedan en `outputs/shiny`. Comprueba su contenido antes de compartirlos. No compartas bases, configuración local, registros ni entornos.

## Recorrido

- [Guion de demostración](DEMO_DESKATHON.md)
- [Informe y pruebas de 13B](PILOTO13B.md)
- [Comparador visual sin conexión](evidencia/comparar.html)
- [Panel de Deska](deska/shiny-hq/README.md)

Para diagnosticar un bloqueo usa `pilot10.py --diagnose-freeze`. Los documentos de los pilotos anteriores son históricos. El manifiesto SHA256SUMS.txt cubre los archivos distribuidos excepto el propio manifiesto.
