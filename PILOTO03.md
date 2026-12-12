# Shiny Knowledge — Piloto 03
Actualización aditiva sobre Piloto 02. No modifica main.py, configuración ni proveedores. Python 3.12, SQLite FTS5, sin dependencias externas. Extraer en raíz de Shiny-HQ-v2.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe knowledge_cli.py demo
```
La demo utiliza una base en memoria y texto sintético; no ejecuta IA real ni contamina la biblioteca persistente.

Para importar una fuente TXT o Markdown UTF-8, por ejemplo RFC 793 obtenida de https://www.rfc-editor.org/rfc/rfc793.txt:

```powershell
New-Item -ItemType Directory -Force .\knowledge\sources
Invoke-WebRequest -UseBasicParsing 'https://www.rfc-editor.org/rfc/rfc793.txt' -OutFile .\knowledge\sources\rfc793.txt
.\.venv\Scripts\python.exe knowledge_cli.py import .\knowledge\sources\rfc793.txt --title 'RFC 793' --source 'https://www.rfc-editor.org/rfc/rfc793.txt'
.\.venv\Scripts\python.exe knowledge_cli.py list
.\.venv\Scripts\python.exe knowledge_cli.py search 'TCP state diagram' --limit 5
```
`show <id>` recupera un fragmento. `search --document <id>` restringe la búsqueda a una versión documental. La fuente declarada no se autentica automáticamente. Hash SHA-256 del texto con saltos de línea normalizados, posiciones por caracteres, fragmentación contigua de hasta 1200 caracteres, búsqueda textual BM25. La biblioteca no es aún RAG semántico: embeddings/Qdrant/reranker, segmentación por secciones, permisos por proyecto, verificación semántica, integración con orquestador y descarga automática quedan pendientes. No introducir documentos confidenciales hasta implementar permisos y política de almacenamiento. La base persistente se crea en knowledge/knowledge.sqlite3; no subirla a GitHub.
