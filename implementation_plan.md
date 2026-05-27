Diagnóstico
Error: 'QdrantClient' object has no attribute 'search'
Causa: qdrant-client==1.18.0 eliminó el método search. Ahora se llama query_points, y el parámetro query_vector pasó a llamarse query.
Archivo afectado: app/database/vector_store.py:81-90
Cambios necesarios:
Línea actual (roto)	Reemplazo
self.client.search(	self.client.query_points(
query_vector=query_vector,	query=query_vector,
for hit in results	for hit in results.points
El resto (payload, score, source_file) no cambia porque ScoredPoint mantiene los mismos campos (score, payload, etc.) — solo que ahora vienen envueltos en results.points.
Plan de implementación
Archivos a modificar
Archivo	Cambio
app/database/vector_store.py:81	search → query_points, query_vector= → query=
app/database/vector_store.py:89	for hit in results → for hit in results.points
feature_list.json	Nueva tarea id:21
progress/current.md	Actualizar