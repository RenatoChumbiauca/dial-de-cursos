# dial-de-cursos

Directorio de cursos gratuitos de marketing, inteligencia artificial y sostenibilidad.
Web: https://cursos.marketingensintonia.com

## Cómo se actualiza

1. **Lunes, 8:17 (Lima).** El sistema busca cursos en edX, Microsoft Learn, BID y FAO, y suma los de la lista manual (Santander, OpenAI, IBM, Elements of AI).
2. **Aviso.** Abre un issue "Cursos por aprobar" con hasta 10 cursos, máximo 3 en inglés. GitHub lo asigna al dueño del repositorio.
3. **Aprobación.** Marca los cursos que quieres publicar y cierra el issue.
   - Los marcados se publican. Los demás se descartan y no vuelven a aparecer.
   - *Close as not planned* deja todo en espera.
4. **Publicación.** La web se actualiza y el issue recibe un comentario con el resultado.

También se avisa si un curso publicado dejó de existir, cerró o venció. Solo se retira si lo marcas.

Para adelantar una búsqueda: Actions → Proponer cursos → Run workflow.

## Agregar un curso a mano

Santander, HubSpot, Google Skillshop, OpenAI e IBM no se pueden leer de forma automática.
Agrega el curso en `data/candidatos_manuales.json` y aparecerá en el siguiente aviso.

## Archivos

| Archivo | Uso |
|---|---|
| `data/cursos.json` | Catálogo publicado |
| `data/propuestas.json` | Cursos propuestos y su estado |
| `data/candidatos_manuales.json` | Cursos anotados a mano |
| `scripts/proponer_cursos.py` | Busca y prepara el aviso |
| `scripts/publicar_aprobados.py` | Publica lo aprobado |
