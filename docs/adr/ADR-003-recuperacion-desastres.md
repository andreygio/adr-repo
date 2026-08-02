# ADR-003: Estrategia de Recuperación ante Desastres (DR) para la Base de Datos

## Metadata

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-08-02 |
| **Fase** | Evaluación Técnica — Diseño de Arquitectura |
| **Decisores** | Equipo de Arquitectura Agencia Digital |
| **Relacionado con** | Riesgo #3 (Recuperación ante desastres) · Depende de ADR-002 (Motor y Plataforma de Base de Datos) |
| **Fuera de alcance de este ADR** | Cifrado en reposo y en tránsito (ver ADR dedicado de Seguridad) · DR de la capa de cómputo (cubierta por Auto Scaling Group, ver ADR-001) |

---

## Contexto

La arquitectura actual carece por completo de capacidades de Disaster Recovery: al operar sobre un único servidor físico con disco único (EXT3), cualquier falla de hardware, error humano, o corrupción de datos implica pérdida total del servicio y, potencialmente, de los datos, sin mecanismo de recuperación.

Ya se decidió (ADR-002) migrar la base de datos a **Amazon RDS for MySQL**. Esta decisión aprovecha las capacidades nativas de RDS para definir una estrategia de continuidad.

Restricciones y supuestos relevantes:

- El servicio es de cara al público, por lo que se considera **crítico**: se espera que el sistema tolere fallas con mínima pérdida de datos y mínimo tiempo de indisponibilidad.
- Balance costo/beneficio (no es el factor dominante).
- El caso no exige explícitamente sobrevivir a la pérdida de una **región completa** de AWS — solo exige resolver la ausencia total de capacidades de DR que existe hoy.

## Problema a resolver

Definir los objetivos de **RTO** (Recovery Time Objective) y **RPO** (Recovery Point Objective) de la base de datos, y los mecanismos técnicos de AWS que los cumplen, cubriendo de forma explícita **dos escenarios de falla distintos**:

1. **Falla de infraestructura** (instancia, hardware, zona de disponibilidad).
2. **Error humano o corrupción lógica de datos** (ej. un `DELETE` o `UPDATE` accidental, una migración fallida).

Estos dos escenarios requieren mecanismos técnicos diferentes porque tienen naturalezas distintas: uno es una falla física, el otro es un error que se replicaría igual de rápido que cualquier escritura legítima si solo se dependiera de replicación síncrona.

## Alternativas consideradas

| # | Opción | Descripción | Motivo de descarte / aceptación |
|---|---|---|---|
| 1 | **Solo Multi-AZ, sin backups adicionales** | Confiar únicamente en la réplica síncrona para continuidad | Descartada como estrategia única: la réplica síncrona propaga también los errores humanos y la corrupción lógica hacia la standby en milisegundos, dejando ambas copias igual de dañadas. No cubre el escenario 2. |
| 2 | **Solo backups automáticos, sin Multi-AZ** | Restaurar desde snapshot/PITR ante cualquier falla, incluida caída de instancia | Descartada: una restauración desde backup ante una simple falla de instancia implicaría minutos u horas de indisponibilidad, incompatible con un RTO en minutos para un servicio crítico de cara al público. No resuelve el escenario 1 de forma aceptable. |
| 3 | **Multi-AZ + Backups automáticos con Point-in-Time Recovery (PITR)** | Combinar ambos mecanismos, cada uno cubriendo el escenario para el que fue diseñado | **Seleccionada.** Ver justificación abajo. |
| 4 | **Multi-Región (réplica activa en una segunda región de AWS)** | Duplicar la infraestructura en otra región con failover geográfico | Descartada para esta fase: protege ante la pérdida de una región completa de AWS, un escenario no exigido explícitamente por el caso. Implica duplicar infraestructura, replicación asíncrona entre regiones, Route 53 con failover, y mayor costo/complejidad operativa — no se justifica bajo el criterio de balance costo/beneficio ni dentro del horizonte de 1 a 3 meses. Se documenta como riesgo aceptado y posible evolución futura (ver Consecuencias). |

## Decisión

Se adopta una estrategia de DR combinada sobre RDS for MySQL, con **dos mecanismos complementarios**, cada uno atendiendo un escenario de falla distinto:

### Mecanismo 1 — RDS Multi-AZ (falla de infraestructura)

Réplica síncrona en una segunda zona de disponibilidad, con failover automático gestionado por AWS.

### Mecanismo 2 — Backups automáticos + Point-in-Time Recovery (error humano / corrupción lógica)

Backups automáticos diarios más logs de transacciones subidos continuamente por RDS, permitiendo restaurar la base de datos a un punto específico en el tiempo, anterior al error.

### Objetivos de RTO/RPO por escenario

| Escenario | RPO | RTO | Justificación técnica |
|---|---|---|---|
| **Falla de instancia/AZ** (Multi-AZ) | **~0 minutos** | **≤ 5 minutos** | La réplica síncrona mantiene la standby prácticamente al día; el failover automático de RDS toma típicamente 60-120 segundos, más margen para reconexión de la aplicación |
| **Error humano/corrupción lógica** (Backups + PITR) | **≤ 5 minutos** | **≤ 30 minutos** | Los logs de transacciones se suben a S3 con una granularidad aproximada de ~5 minutos, lo cual define el RPO real alcanzable; el RTO incluye el tiempo de restaurar un snapshot y aplicar logs hasta el punto deseado, más validación |

**RTO/RPO general del servicio (si se requiere un único número):** RPO ≤ 5 minutos, RTO ≤ 30 minutos — dominado por el escenario más lento (restauración ante error lógico), que es el peor caso realista bajo esta estrategia.

## Consecuencias

### Positivas

- Cubre de forma explícita y verificable el Riesgo #3, que hoy no tiene ninguna capacidad de DR.
- Los dos mecanismos son complementarios, no redundantes: Multi-AZ da continuidad operativa ante falla física; backups/PITR dan capacidad real de "deshacer" un error lógico — algo que Multi-AZ por sí solo no puede ofrecer.
- Ambos mecanismos son nativos de RDS (habilitados por la decisión de ADR-002), sin necesidad de herramientas o procesos adicionales de terceros.
- RTO/RPO objetivo alineado con la criticidad del servicio (cara al público) sin incurrir en el costo/complejidad de una estrategia multi-región.

### Negativas / Trade-offs aceptados

- No cubre la pérdida de una región completa de AWS — se acepta como riesgo residual dado que el caso no lo exige explícitamente y el escenario es de baja probabilidad frente al costo de mitigarlo ahora.
- El RTO del escenario de error lógico (≤ 30 minutos) es notablemente mayor que el de falla de infraestructura (≤ 5 minutos) — es una limitación inherente a cualquier proceso de restauración desde backup, no un defecto de la implementación.
- Duplica el costo de almacenamiento de la base de datos (instancia standby en Multi-AZ + almacenamiento de backups), aceptado bajo el criterio de balance costo/beneficio ya definido.

### Seguimiento

- Si en el futuro el negocio define un requisito explícito de continuidad ante pérdida de región completa, se debe evaluar una arquitectura Multi-Región en un ADR nuevo (no reemplaza este, lo complementa).
- El cifrado de los backups y de la replicación Multi-AZ se documenta en el ADR dedicado de Seguridad de la Información.
