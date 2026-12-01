# Alerta Estratégica
Radar independiente de inteligencia competitiva del sector cementero. Solo información pública, sin afiliación institucional.

## Activación
1. Settings > Pages > Build and deployment > Source: GitHub Actions.
2. Actions > Actualizar y publicar radar cementero > Run workflow.
3. Revisar los trabajos update y deploy; si falla la escritura, comprobar permisos de Actions. El URL aparece en deploy.

Cada hora (minuto 23 UTC, equivalente al minuto 23 de Lima) se consultan cuatro búsquedas Google News RSS. La programación puede retrasarse; GitHub puede deshabilitar programaciones en repositorios públicos inactivos. Se guardan hasta 2000 registros visibles; versiones anteriores en el historial de Git. El sitio consulta la base cada cinco minutos mientras está abierto.

## Límites
Las prioridades y categorías son reglas sobre titulares, no análisis de IA ni hechos verificados. La fecha es de publicación; la región es la consulta de búsqueda. El sistema no garantiza cobertura completa. El estado refleja el último intento y el número de consultas correctas. Se deduplican títulos normalizados y URL exactos, no eventos equivalentes. No se usa API de pago. La tarea programada de ChatGPT es independiente. No incorporar credenciales ni información interna.

## Archivos
- site/index.html: interfaz, filtros, exportación y actualización.
- site/alertas.json: base histórica; comienza vacía.
- site/estado.json: estado de búsqueda.
- scripts/update.py: recolección y clasificación.
- .github/workflows/radar.yml: programación, persistencia y despliegue.
