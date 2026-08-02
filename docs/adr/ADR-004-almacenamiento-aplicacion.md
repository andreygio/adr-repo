# ADR-004: Almacenamiento de Contenido de la Capa de Aplicación

## Metadata

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-08-02 |
| **Fase** | Evaluación Técnica — Diseño de Arquitectura |
| **Decisores** | Equipo de Arquitectura Agencia Digital |
| **Relacionado con** | Riesgo #4 (Sistema de archivos) — componente de la capa de aplicación · Riesgo #1/#2 (depende de ADR-001, Elastic Beanstalk + ASG) |
| **Fuera de alcance de este ADR** | Almacenamiento de la base de datos (ver ADR-002) · Distribución de contenido y latencia (ver ADR de Contenido/CDN) · Cifrado (ver ADR de Seguridad) |

---

## Contexto

La capa de aplicación se ejecuta sobre Elastic Beanstalk con Auto Scaling Group (ADR-001), lo cual implica que las instancias EC2 se crean y destruyen dinámicamente según la demanda, y que una instancia no saludable es reemplazada automáticamente por una nueva.

**Supuesto asumido para este ADR:** el caso no especifica con certeza si la aplicación actual o el nuevo servicio escriben archivos en disco local más allá del propio código (ej. uploads de usuarios, imágenes o documentos generados). Ante esta incertidumbre, se adopta el **escenario más conservador**: se asume que sí existe o podría existir esta necesidad, y se diseña la arquitectura para soportarla correctamente.

Este supuesto es importante porque, si se ignorara y en producción apareciera esa necesidad, el problema sería crítico: en la arquitectura EC2/ASG actual, cualquier archivo escrito en el disco local de una instancia:

- **No se comparte** con las demás instancias detrás del Load Balancer — un usuario podría subir un archivo a una instancia y no poder verlo en una solicitud posterior servida por otra instancia.
- **Se pierde** cuando el ASG reemplaza esa instancia (por escalado o por auto-recuperación ante falla), ya que las instancias nuevas parten del artefacto de despliegue, no del disco de la instancia anterior.

## Problema a resolver

¿Dónde debe persistirse cualquier archivo generado o subido por la aplicación, de forma que sea:

1. Accesible de manera consistente por cualquier instancia del Auto Scaling Group (no atado a una sola instancia).
2. Durable ante el reemplazo o terminación de instancias.
3. Mínimo cambio de código posible.

## Alternativas consideradas

| # | Opción | Descripción | Motivo de descarte / aceptación |
|---|---|---|---|
| 1 | **Disco local (EBS) por instancia, sin almacenamiento compartido** | Cada instancia EC2 escribe en su propio volumen EBS | Descartada: no resuelve el problema de consistencia entre instancias ni de durabilidad ante reemplazo por el ASG — es exactamente la limitación de "disco único" que se busca eliminar (Riesgo #4), solo trasladada a la nube. |
| 2 | **Amazon EFS (sistema de archivos compartido, NFS gestionado)** | Sistema de archivos totalmente gestionado, compatible con POSIX, montable simultáneamente por todas las instancias del ASG | **Seleccionada.** Ver justificación abajo. |
| 3 | **Amazon S3 (almacenamiento de objetos)** | Almacenamiento de objetos altamente durable (11 nueves de durabilidad), acceso vía API/SDK | Descartada como decisión principal para esta fase: requiere modificar el código de la aplicación para escribir/leer vía API de S3 en lugar de rutas de sistema de archivos tradicionales, lo cual no se confirmó como viable dentro del tiempo disponible. Queda documentada como evolución futura recomendada (ver Consecuencias). |

## Decisión

Se adopta **Amazon EFS** como sistema de archivos compartido para cualquier contenido que la capa de aplicación necesite persistir fuera del artefacto de despliegue, montado simultáneamente por todas las instancias del Auto Scaling Group.

### Justificación

- **Fidelidad al rehost:** al ser compatible con POSIX y montable como un sistema de archivos tradicional, no requiere reescribir la lógica de la aplicación para adoptar una API de almacenamiento distinta — la app sigue leyendo/escribiendo en rutas de archivo como lo hace hoy.
- **Consistencia entre instancias:** todas las instancias del ASG ven el mismo contenido en tiempo real, eliminando el problema de archivos "atrapados" en una sola instancia.
- **Durabilidad ante el ciclo de vida del ASG:** el contenido persiste independientemente de que una instancia sea reemplazada, terminada, o se agregue una nueva por escalado.
- **Elimina la dependencia de EXT3/disco único:** EFS es un sistema de archivos gestionado y redundante por diseño, resolviendo directamente esa porción del Riesgo #4 para la capa de aplicación (complementando lo ya resuelto para la base de datos en ADR-002).
- **Bajo esfuerzo de implementación:** no exige cambios de código, coherente con el horizonte de tiempo disponible.
- **Riesgo de alcance controlado:** aunque el equipo podría modificar el código para usar la API de S3, ese cambio probablemente tocaría múltiples puntos de la aplicación (cada lugar donde se lee/escribe archivos) y requeriría pruebas adicionales — un esfuerzo que compite directamente con el tiempo disponible antes del lanzamiento. EFS evita ese riesgo al no requerir tocar la lógica de la aplicación.

## Consecuencias

### Positivas

- Resuelve la porción de Riesgo #4 correspondiente a la capa de aplicación, sin comprometer la fidelidad al rehost.
- Compatible de forma nativa con el modelo de Auto Scaling ya decidido en ADR-001 — las instancias permanecen verdaderamente reemplazables sin pérdida de datos.

### Negativas / Trade-offs aceptados

- Mayor costo y latencia de acceso comparado con S3 para cargas de trabajo intensivas en archivos (EFS es más costoso por GB que S3 y tiene overhead de red al ser un sistema de archivos remoto vía NFS).
- No es la opción más "cloud-native": S3 sería preferible por costo, durabilidad y mejor integración con servicios como CloudFront. Se prioriza EFS ahora por el riesgo de modificar múltiples puntos de la aplicación bajo el tiempo disponible, no por imposibilidad técnica del equipo.
- Si finalmente se confirma que la aplicación **no** escribe ningún archivo en disco (el escenario contrario al asumido), esta decisión representaría una capacidad no utilizada — se acepta este costo adicional como parte de diseñar bajo el escenario más conservador ante la incertidumbre actual.

### Seguimiento

- Se recomienda validar cuanto antes, junto al equipo de desarrollo, si la aplicación efectivamente escribe archivos en disco y de qué tipo. Si se confirma que no lo hace, este ADR debe revisarse y podría reemplazarse por una decisión de "no aplica / sin almacenamiento compartido adicional".
- El paso de EFS a **Amazon S3** es el camino más coherente a futuro hacia una arquitectura más nativa de nube. Se pospone no por viabilidad técnica del equipo, sino porque modificar los puntos de la aplicación que leen/escriben archivos y probar ese cambio adecuadamente compite con el tiempo disponible antes del lanzamiento. Se recomienda planificarlo como una iniciativa posterior, documentada en un ADR de reemplazo.
