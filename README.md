# Registro de Decisiones de Arquitectura (ADR)

Este repositorio documenta las decisiones de arquitectura tomadas para la migración a AWS de una agencia digital, en el marco de una evaluación técnica de arquitectura de soluciones.

Cada decisión sigue el formato estándar de **Architecture Decision Record (ADR)**: Contexto, Problema a resolver, Alternativas consideradas, Decisión, Consecuencias y Seguimiento.

## Índice de decisiones

| ADR | Título | Estado | Riesgo(s) que resuelve |
|---|---|---|---|
| [ADR-001](docs/adr/ADR-001-estrategia-computo.md) | Estrategia de Cómputo para la Migración a AWS | Aceptado | #1 Escalabilidad y carga · #2 Auto-recuperación |
| [ADR-002](docs/adr/ADR-002-motor-base-datos.md) | Motor y Plataforma de Base de Datos | Aceptado | #4 Sistema de archivos (base de datos) |
| [ADR-003](docs/adr/ADR-003-recuperacion-desastres.md) | Estrategia de Recuperación ante Desastres (DR) para la Base de Datos | Aceptado | #3 Recuperación ante desastres |
| [ADR-004](docs/adr/ADR-004-almacenamiento-aplicacion.md) | Almacenamiento de Contenido de la Capa de Aplicación | Aceptado | #4 Sistema de archivos (aplicación) |
| [ADR-005](docs/adr/ADR-005-distribucion-contenido.md) | Distribución de Contenido y Reducción de Latencia | Aceptado | #5 Latencia del contenido |
| [ADR-006](docs/adr/ADR-006-seguridad-informacion.md) | Cifrado de Datos en Reposo y en Tránsito | Aceptado | #6 Seguridad de la información |

## Diagrama de arquitectura

- [docs/architecture.md](docs/architecture.md) — versión Mermaid (se renderiza nativamente en GitHub), con referencia de qué ADR justifica cada componente.
- [diagrams/](diagrams/) — script Python (`diagrams` + Graphviz) que genera la versión con íconos oficiales de AWS.

## Convenciones de este registro

- **Un ADR = una decisión.** Si dos decisiones se pueden justificar de forma independiente, se documentan por separado, aunque estén relacionadas.
- **Estados:** `Propuesto` → `Aceptado` → (eventualmente) `Deprecado` / `Reemplazado`. Un ADR aceptado no se edita para cambiar la decisión — si la decisión cambia, se crea un ADR nuevo que reemplaza al anterior.
- **El contexto y las alternativas quedan congelados** tal como se pensaron en su momento; es un registro histórico, no un documento que se actualiza para reflejar el estado actual.
- **Cada ADR referencia explícitamente** de qué otras decisiones depende y qué queda fuera de su alcance, para evitar solapamientos o vacíos entre documentos.
- **Cada ADR se conecta con el problema de negocio** que resuelve (riesgo identificado en el caso), no solo con una preferencia tecnológica.

## Contexto del ejercicio

Una agencia digital opera su sitio web sobre una pila LAMP tradicional en un único servidor físico, y debe resolver seis riesgos identificados (escalabilidad, auto-recuperación, recuperación ante desastres, sistema de archivos, latencia de contenido y seguridad de la información) antes de lanzar un nuevo servicio de cara al público con crecimiento de tráfico esperado en un horizonte de 1 a 3 meses.
