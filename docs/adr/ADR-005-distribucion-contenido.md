# ADR-005: Distribución de Contenido y Reducción de Latencia

## Metadata

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-08-02 |
| **Fase** | Evaluación Técnica — Diseño de Arquitectura |
| **Decisores** | Equipo de Arquitectura Agencia Digital |
| **Relacionado con** | Riesgo #5 (Latencia del contenido) · Depende de ADR-001 (Elastic Beanstalk + ALB) |
| **Fuera de alcance de este ADR** | Cifrado y hardening de seguridad de los certificados/headers (ver ADR de Seguridad) |

---

## Contexto

Hoy todo el contenido —estático y dinámico— se sirve directamente desde la aplicación (Apache/PHP) en el servidor único. No existe ninguna capa de caché ni distribución geográfica, por lo que cada solicitud, sin importar su naturaleza, viaja hasta el origen y es procesada por la aplicación, generando latencia que se agrava a medida que crece el tráfico y la base de usuarios se distribuye geográficamente.

Restricciones y decisiones previas relevantes:

- La capa de aplicación ya migró a Elastic Beanstalk con ALB (ADR-001).
- Se prioriza bajo riesgo bajo el tiempo disponible, evitando cambios de código que toquen múltiples puntos de la aplicación y requieran pruebas extensas; se busca una solución que reduzca la latencia sin depender de reestructurar cómo la aplicación sirve o referencia sus assets.

## Problema a resolver

¿Cómo reducir la latencia percibida por los usuarios del contenido servido por la aplicación, de forma verificable, sin requerir cambios significativos en el código o en la forma en que la aplicación gestiona sus archivos?

## Alternativas consideradas

| # | Opción | Descripción | Motivo de descarte / aceptación |
|---|---|---|---|
| 1 | **Sin CDN (statu quo)** | Mantener todo el contenido servido directamente desde el origen | Descartada: no resuelve el Riesgo #5, que exige explícitamente atender la latencia del contenido. |
| 2 | **Amazon CloudFront como CDN frente al ALB (origen único)** | CloudFront cachea en el edge el contenido cacheable servido por la aplicación (según cabeceras `Cache-Control`), sin requerir separar assets estáticos del backend | **Seleccionada.** Ver justificación abajo. |
| 3 | **Amazon CloudFront + Amazon S3 exclusivamente para assets estáticos** | Separar explícitamente los assets estáticos (CSS, JS, imágenes) hacia S3 como origen dedicado, con CloudFront distribuyéndolos | Descartada para esta fase: requeriría modificar las referencias/rutas de esos assets en la aplicación y un proceso de build/despliegue que los suba a S3, tocando múltiples puntos del código bajo el mismo criterio de bajo riesgo bajo tiempo limitado. Queda documentada como evolución futura. |
| 4 | **CDN de un tercero (ej. Cloudflare, Akamai)** | Usar un proveedor de CDN fuera del ecosistema AWS | Descartada: introduce un proveedor adicional fuera de la estrategia de migración a AWS ya definida, sin un beneficio claro frente a CloudFront para este caso, y añade complejidad de integración/gestión innecesaria. |

## Decisión

Se adopta **Amazon CloudFront** como capa de distribución de contenido (CDN), configurado con el **Application Load Balancer (ALB) como origen único**, sin separar los assets estáticos del backend en esta fase.

### Justificación

- **Sin cambios de código:** CloudFront cachea automáticamente el contenido cacheable según las cabeceras `Cache-Control`/`Expires` que ya emite Apache, sin requerir modificar cómo la aplicación referencia o almacena sus archivos — coherente con el criterio de bajo riesgo bajo tiempo limitado.
- **Reduce la carga sobre el origen:** el contenido cacheado se sirve desde el edge de CloudFront sin llegar a las instancias EC2, reduciendo la presión sobre el Auto Scaling Group definido en ADR-001 y contribuyendo indirectamente a la escalabilidad (Riesgo #1).
- **Reduce la latencia percibida:** al distribuir el contenido desde ubicaciones de borde (edge locations) geográficamente más cercanas al usuario, en lugar de que cada solicitud viaje hasta el origen.
- **Beneficio de seguridad adicional (fuera de alcance detallado en este ADR):** CloudFront permite terminar TLS en el edge y provee protección básica contra DDoS mediante AWS Shield Standard, incluido sin costo adicional — se documentará en detalle en el ADR de Seguridad.
- **Bajo esfuerzo de implementación:** se configura como una capa de infraestructura adicional frente al ALB existente, sin requerir cambios en la aplicación ni en su proceso de despliegue.

## Consecuencias

### Positivas

- Reduce la latencia del contenido cacheable de forma medible, atendiendo directamente el Riesgo #5.
- Reduce la carga sobre las instancias de aplicación para el contenido servido desde caché.
- No introduce cambios de código ni riesgo de regresión en la aplicación.
- Sienta las bases para una futura optimización con S3 como origen dedicado de assets estáticos, sin bloquear esa evolución.

### Negativas / Trade-offs aceptados

- El contenido verdaderamente dinámico (no cacheable) sigue viajando hasta el origen sin beneficio de latencia — CloudFront solo mejora lo que es cacheable según las cabeceras actuales de la aplicación.
- Requiere revisar y posiblemente ajustar las cabeceras `Cache-Control` que hoy emite Apache, para evitar dos escenarios opuestos: cachear contenido que no debería cachearse (ej. contenido específico de sesión) o no cachear contenido que sí podría beneficiarse.
- No se obtiene el beneficio de costo y rendimiento que ofrecería separar los assets estáticos hacia S3 como origen dedicado — se acepta como trade-off temporal frente al riesgo de modificar la aplicación bajo el tiempo disponible.

### Seguimiento

- Se recomienda una revisión de las cabeceras de cacheo (`Cache-Control`) de la aplicación como tarea de bajo esfuerzo antes de la salida a producción, para asegurar un comportamiento de caché correcto en CloudFront.
- La separación de assets estáticos hacia **Amazon S3** como origen dedicado (Alternativa 3) es el camino más coherente a futuro para optimizar aún más costo y rendimiento, y debería evaluarse en conjunto con la migración del almacenamiento de la capa de aplicación hacia S3.
- El detalle de configuración de TLS/HTTPS en CloudFront se documenta en el ADR de Seguridad de la Información.
