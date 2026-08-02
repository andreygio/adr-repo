# ADR-006: Cifrado de Datos en Reposo y en Tránsito

## Metadata

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-08-02 |
| **Fase** | Evaluación Técnica — Diseño de Arquitectura |
| **Decisores** | Equipo de Arquitectura Agencia Digital |
| **Relacionado con** | Riesgo #6 (Seguridad de la información) · Aplica sobre los componentes definidos en ADR-001 (cómputo), ADR-002 (RDS), ADR-004 (EFS) y ADR-005 (CloudFront) |
| **Fuera de alcance de este ADR** | Gestión de identidades y accesos (IAM), segmentación de red (Security Groups/VPC), WAF y protección perimetral — no identificados como parte explícita del Riesgo #6 en el caso |

---

## Contexto

La arquitectura actual no cuenta con mecanismos de protección para los datos, ni en reposo (almacenados en el disco único EXT3) ni en tránsito (comunicación entre el usuario y la aplicación, y entre la aplicación y la base de datos). El caso exige explícitamente resolver esto, aunque sin especificar un requisito regulatorio concreto — se trabaja bajo el criterio de buenas prácticas generales de seguridad.

Este ADR aplica el cifrado sobre los componentes ya decididos en ADRs anteriores:

- **RDS for MySQL** (ADR-002) — datos de la base de datos.
- **EFS** (ADR-004) — archivos de la capa de aplicación.
- **Elastic Beanstalk / EC2** (ADR-001) — almacenamiento local de las instancias (volúmenes EBS).
- **CloudFront** (ADR-005) — punto de entrada del tráfico de usuarios.

## Problema a resolver

¿Cómo proteger los datos en reposo (almacenamiento) y en tránsito (comunicación de red) en cada uno de los componentes ya definidos, sin introducir cambios de código en la aplicación ni comprometer el horizonte de tiempo disponible?

## Alternativas consideradas

| # | Opción | Descripción | Motivo de descarte / aceptación |
|---|---|---|---|
| 1 | **Sin cifrado (statu quo)** | Mantener los datos sin protección adicional | Descartada: no resuelve el Riesgo #6, exigido explícitamente por el caso. |
| 2 | **Cifrado nativo de AWS con AWS KMS (llaves administradas por AWS) + TLS en todos los puntos de comunicación** | Habilitar el cifrado en reposo integrado de cada servicio (RDS, EBS, EFS) usando llaves administradas por AWS (`aws/service-name`), y forzar TLS en cada punto de comunicación | **Seleccionada.** Ver justificación abajo. |
| 3 | **Cifrado en reposo con llaves administradas por el cliente (Customer Managed Keys, CMK)** | Igual a la opción 2, pero con llaves KMS creadas y controladas por el cliente en vez de llaves por defecto de AWS | Descartada para esta fase: ofrece mayor control sobre rotación, políticas de acceso y auditoría de la llave, pero añade gestión operativa adicional (rotación, políticas de IAM sobre la llave) no justificada al no existir un requisito regulatorio explícito. Queda documentada como evolución futura si surge ese requisito. |
| 4 | **Cifrado a nivel de aplicación (manual, en el código)** | La propia aplicación cifra/descifra los datos antes de almacenarlos | Descartada: requiere modificar el código de la aplicación en múltiples puntos, bajo el mismo criterio de riesgo/tiempo aplicado en decisiones anteriores, y es redundante frente a lo que el cifrado nativo de AWS ya cubre sin ese esfuerzo. |

## Decisión

Se adopta **cifrado nativo de AWS mediante AWS KMS con llaves administradas por AWS** para todos los datos en reposo, y **TLS obligatorio** en todos los puntos de comunicación de la arquitectura.

### Cifrado en reposo

| Componente | Mecanismo |
|---|---|
| RDS for MySQL (ADR-002) | Cifrado de almacenamiento habilitado con KMS (llave `aws/rds`), incluyendo snapshots y réplica Multi-AZ (ADR-003) |
| Volúmenes EBS de las instancias EC2 (ADR-001) | Cifrado de volumen habilitado con KMS (llave `aws/ebs`) |
| EFS (ADR-004) | Cifrado en reposo habilitado con KMS (llave `aws/elasticfilesystem`) |

### Cifrado en tránsito

| Comunicación | Mecanismo |
|---|---|
| Usuario ↔ CloudFront (ADR-005) | HTTPS obligatorio, certificado gestionado con **AWS Certificate Manager (ACM)** |
| CloudFront ↔ ALB (ADR-001) | HTTPS entre CloudFront y el origen |
| Aplicación ↔ RDS (ADR-002) | Conexión forzada a TLS (`require_secure_transport` habilitado en el parameter group de RDS) |
| Instancias EC2 ↔ EFS (ADR-004) | Cifrado en tránsito habilitado en el punto de montaje NFS |

### Justificación

- **Sin cambios de código:** el cifrado en reposo se habilita a nivel de infraestructura (una configuración en cada servicio), no en la lógica de la aplicación — coherente con el criterio de bajo riesgo bajo tiempo limitado aplicado en decisiones anteriores.
- **Costo marginal:** las llaves administradas por AWS no tienen costo adicional de gestión, a diferencia de las CMK.
- **Cobertura completa sin esfuerzo operativo adicional:** al tratarse de recursos nuevos (creados desde cero en la migración, no instancias existentes), el cifrado se habilita desde la creación de cada recurso, sin necesidad de procesos de migración adicionales (a diferencia de intentar cifrar un recurso ya existente sin cifrado, que en varios servicios de AWS requiere recrearlo).
- **Suficiente para el requisito actual:** dado que no existe un requisito regulatorio explícito (solo buenas prácticas generales), las llaves administradas por AWS cubren el objetivo sin la sobrecarga operativa de gestionar rotación y políticas de CMK.

## Consecuencias

### Positivas

- Resuelve el Riesgo #6 de forma verificable en los cuatro componentes principales de la arquitectura, sin dejar puntos de comunicación o almacenamiento sin cubrir.
- No introduce cambios de código ni retrasa el horizonte de implementación.
- Costo adicional mínimo o nulo frente al resto de la arquitectura ya definida.

### Negativas / Trade-offs aceptados

- Menor control granular sobre la llave de cifrado (rotación, políticas de acceso específicas, auditoría detallada por llave) comparado con CMK — aceptado dado que no hay requisito regulatorio explícito que lo exija hoy.
- Si en el futuro surge un requisito de cumplimiento que exija control total sobre las llaves (rotación forzada, revocación, auditoría granular vía CloudTrail a nivel de llave), sería necesario migrar de llaves administradas por AWS a CMK, lo cual implica trabajo adicional de gestión de esas llaves.

### Seguimiento

- Si el cliente define en el futuro un requisito de cumplimiento explícito (ej. residencia de datos, auditoría de acceso a llaves), se debe reevaluar esta decisión hacia CMK, documentado en un ADR de reemplazo.
- La gestión de identidades y accesos (IAM), la segmentación de red (Security Groups/VPC) y una eventual capa de WAF quedan fuera del alcance de la primera versión de la arquitectura.
