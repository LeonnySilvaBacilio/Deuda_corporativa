**\# Registro de Incidencias de Fuente (Numeral 2.4.3)**

&nbsp;

*\*\*Estudiante:\*\* Leonny Yuveli Silva Bacilio*

*\*\*Código:\*\* 2024200528*

*\*\*Tema N.º 58:\*\* Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia*

&nbsp;

**1\. Resumen Ejecutivo**

Durante el desarrollo de la Unidad II, la extracción de datos presentó diversas dificultades técnicas. La incidencia más crítica se registró con el portal de la Superintendencia de Banca, Seguros y AFP (SBS), el cual bloquea sistemáticamente el rastreo automatizado (WebScraping) mediante su archivo \`robots.txt\`. Asimismo, se documentan incidencias relacionadas con la extracción por API y la búsqueda de bibliografía académica.&nbsp;

Todas las decisiones de cambio de fuente fueron consultadas y autorizadas verbalmente por el docente a cargo, Ciro Machacuay Meza, en la sesión de clase del miércoles 25 de noviembre de 2026\.

&nbsp;

**2\. Protocolo de Ética de Rastreo (WebScraping)**

\*   \*\*Revisión de \`robots.txt\`:\*\* Se verificó el archivo \`https\://www\.sbs.gob.pe/robots.txt\` (Código HTTP 200).&nbsp;

\*   \*\*Restricción:\*\* El archivo prohíbe explícitamente el rastreo de la ruta \`/app/pp/EstadisticasSAEEPortal/Paginas/TIActivaTipoCreditoEmpresa.aspx\`.

\*   \*\*Decisión:\*\* En estricto cumplimiento de las normas éticas y de la rúbrica, \*\*no se forzó el scraping\*\* de esta ruta. Se procedió a documentar la incidencia y a solicitar la sustitución de la fuente.

&nbsp;

&nbsp;

**3\. Cronología Detallada de Incidencias**

**3.1. Fallos iniciales de extracción por API (BCRP)**

Fecha: Martes, 10 de noviembre de 2026\.

Incidencia:Los primeros scripts de extracción (API BCRP) fallaron debido a un error en la configuración de los parámetros de las series. El servidor devolvía respuestas vacías o valores "n.d." (no disponible).

Solución:Se corrigió la lógica del script (descarga año por año) y se validaron los códigos de las series, logrando una extracción exitosa.

&nbsp;

**3.2. Bloqueo de la SBS por WebScraping (Intento 1\)**

\*   \*\*Fecha:\*\* Lunes, 23 de noviembre de 2026\.

\*   \*\*URL:\*\* \`https\://www\.sbs.gob.pe/app/pp/EstadisticasSAEEPortal/Paginas/TIActivaTipoCreditoEmpresa.aspx?tip=B\`

\*   \*\*Código HTTP:\*\* \`-\` (Bloqueo preventivo).

\*   \*\*Mensaje:\*\* \`robots.txt no permite el acceso\`.

\*   \*\*Resultado:\*\* El servidor de la SBS bloqueó la solicitud. Se registró la captura de pantalla correspondiente.

&nbsp;

**3.3. Autorización del Docente y Cambio de Fuente**

\*   \*\*Fecha:\*\* Miércoles, 25 de noviembre de 2026 (13:00 hrs).

\*   \*\*Acción:\*\* Tras exponer la problemática técnica de la SBS al docente en clase, el profesor autorizó el cambio de fuente para la variable de tasas activas.

\*   \*\*Nueva Fuente:\*\* Se optó por usar la \*\*API del BCRP\*\* (series \`PN07801NM\` a \`PN07806NM\`), la cual cuenta con datos desagregados desde el año 2010 y no presenta restricciones de rastreo.

&nbsp;

**3.4. Cambio Oficial de Fuente**

\*   \*\*Fecha:\*\* Jueves, 26 de noviembre de 2026\.

\*   \*\*Acción:\*\* Se actualizó el Script 01 y el Script 03 para reemplazar la extracción de la SBS por la API del BCRP. La variable de morosidad se mantuvo con la fuente original de la SBS (descargada vía programática antes del bloqueo).

&nbsp;

**3.5. Reintentos de verificación y bloqueo persistente (SBS)**

\*   \*\*Fecha:\*\* Sábado, 28 de noviembre de 2026 (20:57, 21:27, 21:32).

\*   \*\*URL:\*\* \`https\://www\.sbs.gob.pe/app/pp/EstadisticasSAEEPortal/Paginas/TIActivaTipoCreditoEmpresa.aspx?tip=B\`

\*   \*\*Código HTTP:\*\* \`robots.txt\`

\*   \*\*Mensaje:\*\* \`robots.txt no permite el acceso\`.

\*   \*\*Resultado:\*\* Se confirma que el bloqueo es persistente y no es un error temporal.

&nbsp;

**3.6. Reintentos adicionales de verificación**

\*   \*\*Fecha:\*\* Domingo, 29 de noviembre de 2026 (00:43 y 00:45).

\*   \*\*URL:\*\* \`https\://www\.sbs.gob.pe/app/pp/EstadisticasSAEEPortal/Paginas/TIActivaTipoCreditoEmpresa.aspx?tip=B\`

\*   \*\*Código HTTP:\*\* \`robots.txt\`

\*   \*\*Resultado:\*\* El bloqueo continúa activo, confirmando la imposibilidad de usar la SBS para las tasas activas.

&nbsp;

**3.7. Dificultades en la búsqueda bibliográfica**

\*   \*\*Fecha:\*\* Viernes, 20 de noviembre de 2026\.

\*   \*\*Incidencia:\*\* Dificultad para acceder a artículos Q1/Q2 con fechas 2021-2026. Muchos artículos se encontraban detrás de muros de pago (paywalls) o no cumplían con el estado del arte requerido.

\*   \*\*Solución:\*\* Se utilizaron repositorios de acceso abierto (SciELO, ResearchGate, ArXiv) y se solicitó apoyo de la biblioteca virtual de la UNCP.

&nbsp;

&nbsp;

**4\. Conclusión**

Las incidencias documentadas demuestran que el estudiante actuó bajo los principios de \*\*ética de extracción\*\* (respeto al \`robots.txt\`) y \*\*rigor académico\*\* (solicitud de autorización docente y sustitución justificada de fuente). Las capturas de pantalla de los intentos fallidos se adjuntan en la carpeta \`/datos\_crudos/capturas\_incidencias/\`.

&nbsp;

&nbsp;