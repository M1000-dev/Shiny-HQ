# Piloto 04 — Recuperación híbrida local

Extraer sobre Piloto 03. Cinco archivos nuevos; no sustituye la base de datos ni modifica los módulos existentes. Python 3.12, biblioteca estándar.

## Sin servidor

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe hybrid_cli.py demo
```

El demo usa una base temporal y vectores sintéticos, no prueba comprensión semántica real. No escribe en la biblioteca existente.

## Con SHINY-01 encendido y túnel SSH activo

No ejecutar mientras el servidor esté apagado. No se descargan modelos. El CLI utiliza Qwen3 Embedding 4B, ya instalado, y el nodo configurado. Solo admite endpoints HTTP loopback, no hace fallback silencioso ni utiliza proxies del sistema. La consulta `status` requiere conexión para conocer el digest del modelo.

```powershell
.\.venv\Scripts\python.exe hybrid_cli.py index --batch 8 --max-batches 1
.\.venv\Scripts\python.exe hybrid_cli.py status
.\.venv\Scripts\python.exe hybrid_cli.py index --batch 8
.\.venv\Scripts\python.exe hybrid_cli.py search "Como funciona el sondeo de ventana cero de TCP?" --limit 5 --neighbors 1
```

Cada lote se guarda en SQLite. Si falla, volver a ejecutar `index`; no repite los lotes ya guardados para el mismo digest. Las búsquedas requieren que el ámbito solicitado esté totalmente indexado. `--document ID` permite limitar indexación o búsqueda a una fuente (obtener IDs con `knowledge_cli.py list`). El filtro se aplica tanto a BM25 como a vectores y vecinos. Para preguntas históricas usar la RFC histórica explícita; para preguntas actuales elegir la fuente apropiada. No se determina vigencia automáticamente.

Los resultados distinguen los hits de sus vecinos. Conservan IDs, offsets y textos originales. Los vecinos amplían el contexto, no reparan ni garantizan diagramas completos. La fusión usa RRF con k=60 sobre hasta 30 candidatos por cada búsqueda. Similaridad coseno sobre vectores normalizados en SQLite, recorrido exhaustivo; diseñado para biblioteca pequeña. No hay Qdrant ni reranker neuronal aún. La similitud no es verificación factual. No se integra aún al flujo automático de especialistas; `evidence` está listo para convertirse en un paquete con `evidence_packet` tras seleccionar fragmentos. No usar con datos sensibles sin política de acceso; envío de textos al nodo privado para embeddings. Los vectores no salen hacia servicios web externos por este CLI.
