# ADR-002: Motor y Plataforma de Base de Datos

## Metadata

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-08-02 |
| **Fase** | Evaluación Técnica — Diseño de Arquitectura |
| **Decisores** | Equipo de Arquitectura Agencia Digital |
| **Relacionado con** | Riesgo #4 (Sistema de archivos) — componente de base de datos |
| **Fuera de alcance de este ADR** | Estrategia de Multi-AZ / Recuperación ante Desastres (ver ADR-003) · Cifrado en reposo y en tránsito (ver ADR pendiente de Seguridad) · Almacenamiento de contenido de la aplicación fuera de la base de datos (ver ADR pendiente de Almacenamiento) |

---

## Contexto

La base de datos MySQL de la aplicación reside actualmente en el mismo servidor físico único que el resto de la pila LAMP, sobre un sistema de archivos EXT3 en disco único. Esto significa que:

- No hay separación entre la capa de cómputo (Apache/PHP) y la capa de datos — una falla de hardware afecta a ambas simultáneamente.
- El almacenamiento no tiene redundancia ni capacidad de crecer de forma elástica.
- La gestión de parches, backups y actualizaciones del motor es completamente manual.

Restricciones y decisiones previas relevantes:

- Ya se decidió (ADR-001) migrar la capa de aplicación a AWS bajo una estrategia de rehost con apertura puntual a servicios gestionados.
- El equipo es pequeño y sin tiempo disponible para asumir carga operativa adicional (parches de SO, gestión manual de backups) dentro del horizonte de 1 a 3 meses.
- La sensibilidad al costo es de balance costo/beneficio, no el factor dominante.
- Este ADR **no** define la estrategia de Multi-AZ/DR ni de cifrado — ambas se tratan en ADRs separados para mantener cada decisión enfocada.

## Problema a resolver

¿Sobre qué plataforma debe ejecutarse el motor MySQL en AWS, de forma que se desacople de la capa de cómputo, elimine las limitaciones del disco único/EXT3 actual, y no incremente significativamente la carga operativa del equipo?

## Alternativas consideradas

| # | Opción | Descripción | Motivo de descarte / aceptación |
|---|---|---|---|
| 1 | **MySQL en instancia EC2 autogestionado** | Mover el mismo MySQL a una instancia EC2 con almacenamiento EBS | Más fiel a un "rehost puro" del motor, y resolvería por sí solo la limitación de disco único si se configura EBS explícitamente. Sin embargo, mantiene toda la carga operativa actual (parches del motor y del SO, configuración manual de backups, monitoreo de espacio en disco) en un equipo pequeño con tiempo limitado — no reduce el riesgo operativo, solo lo traslada a la nube. |
| 2 | **Amazon RDS for MySQL** | Servicio gestionado de base de datos relacional, compatible con MySQL | **Seleccionada.** Ver justificación abajo. |
| 3 | **Amazon Aurora (compatible con MySQL)** | Motor relacional gestionado, compatible con MySQL, con arquitectura de almacenamiento distribuido propia de AWS | Descartada para esta fase: ofrece mayor rendimiento y escalabilidad que RDS estándar, pero representa un salto mayor de costo y de "cloud-native" que no se justifica frente a los requisitos actuales del caso. Queda como posible evolución futura si el crecimiento de tráfico supera lo que RDS for MySQL puede sostener. |
| 4 | **Cambio de motor (ej. migrar a otro RDBMS o a NoSQL tipo DynamoDB)** | Reemplazar MySQL por otro motor de base de datos | Descartada: implica reescritura de consultas y posible lógica de aplicación, lo cual es un rediseño, no un rehost, y excede el horizonte de tiempo disponible. |

## Decisión

Se adopta **Amazon RDS for MySQL** como plataforma para la base de datos, manteniendo el mismo motor (MySQL) que la aplicación ya utiliza, sobre almacenamiento **EBS gestionado (gp3)**.

### Justificación

- **Continuidad del motor:** al mantener MySQL, no se requieren cambios en el código de la aplicación ni en las consultas existentes — coherente con la estrategia de rehost.
- **Elimina la dependencia del disco único/EXT3:** RDS gestiona el almacenamiento subyacente sobre EBS, con posibilidad de ampliar capacidad sin intervención manual en el sistema de archivos.
- **Reduce carga operativa:** los parches del motor, las ventanas de mantenimiento y los backups automáticos (retención básica) quedan gestionados por AWS, liberando al equipo pequeño de tareas que hoy son manuales.
- **Desacopla la base de datos de la capa de cómputo:** al separarse de las instancias EC2/Elastic Beanstalk de la aplicación (ADR-001), una falla en la capa de cómputo ya no compromete la disponibilidad de los datos, y viceversa.
- **Punto de partida necesario para DR:** RDS es prerrequisito técnico para las capacidades de Multi-AZ y backups automatizados que se definirán en el ADR-003 — sin este cambio de plataforma, esas capacidades no estarían disponibles.
- **Compatibilidad viable:** un replatform a RDS puede verse limitado en escenarios con acceso directo al sistema de archivos del motor, extensiones/plugins no soportados, o versiones de motor no disponibles en RDS. Para este caso se da por hecho que ninguna de estas limitaciones aplica, por lo que el replatform a RDS for MySQL es viable.

## Consecuencias

### Positivas

- Base de datos desacoplada de la capa de aplicación, resolviendo parcialmente el Riesgo #4 en su componente de base de datos.
- Menor carga operativa de mantenimiento (parches, backups) frente a la alternativa autogestionada en EC2.
- Compatibilidad total con el motor actual, sin cambios de código en la aplicación.
- Habilita las decisiones de DR (ADR-003) y cifrado (ADR de Seguridad) al ser un servicio gestionado con esas capacidades nativas disponibles.

### Negativas / Trade-offs aceptados

- Menor control sobre el sistema operativo subyacente y ciertos parámetros de bajo nivel del motor, comparado con una instancia EC2 autogestionada (mitigable mediante *parameter groups* de RDS cuando se requiera ajuste fino).
- Costo de un servicio gestionado, típicamente mayor que una instancia EC2 equivalente sin gestión — aceptado bajo el criterio de balance costo/beneficio ya definido, priorizando la reducción de carga operativa.

### Seguimiento

- La estrategia de Multi-AZ, backups automatizados y RTO/RPO se documenta en **ADR-003 (Recuperación ante Desastres)**.
- El cifrado en reposo (KMS) y en tránsito (TLS) se documenta en un ADR dedicado de Seguridad de la Información.
- El almacenamiento de contenido de la aplicación fuera de la base de datos (código, uploads si aplica) se documenta en un ADR dedicado de Almacenamiento.
