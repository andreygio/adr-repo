# ADR-001: Estrategia de Cómputo para la Migración a AWS

## Metadata

| Campo | Valor |
|---|---|
| **Estado** | Aceptado |
| **Fecha** | 2026-08-02 |
| **Fase** | Evaluación Técnica — Diseño de Arquitectura |
| **Decisores** | Equipo de Arquitectura Agencia Digital |
| **Relacionado con** | Riesgos #1 (Escalabilidad y carga) y #2 (Auto-recuperación) del caso |

---

## Contexto

La agencia opera actualmente su sitio web sobre una pila LAMP tradicional (MySQL, Apache, PHP) alojada en un único servidor físico dentro de su propio rack, sin capacidad de escalar ni de recuperarse automáticamente ante fallas. Se anticipa un crecimiento de tráfico rápido y sostenido en un horizonte de 1 a 3 meses, impulsado por el lanzamiento de un nuevo servicio de cara al público.

Restricciones y supuestos relevantes para esta decisión:

- **Estrategia de migración:** rehost hacia AWS, con apertura puntual a usar servicios gestionados donde el beneficio sea claro (no se busca una re-arquitectura completa a cloud-native en esta fase).
- **Sensibilidad al costo:** balance costo/beneficio; el costo no es el factor dominante, pero tampoco es irrelevante.
- **Capacidad del equipo:** equipo pequeño, sin experiencia previa operando contenedores (Docker/Kubernetes) ni tiempo disponible para adquirirla dentro del horizonte del proyecto.
- **Horizonte de tiempo:** 1 a 3 meses antes de la salida a producción del nuevo servicio.
- La base de datos (MySQL) y el contenido servido con alta latencia se resuelven en ADRs separados (RDS y S3/CloudFront respectivamente), por lo que esta decisión se enfoca exclusivamente en **dónde y cómo se ejecuta la capa de aplicación (Apache + PHP)**.

## Problema a resolver

¿Qué servicio de cómputo en AWS debe alojar la capa de aplicación (Apache + PHP) de forma que:

1. Escale automáticamente ante el crecimiento de tráfico (Riesgo #1).
2. Se recupere automáticamente ante la falla de una instancia, sin intervención manual (Riesgo #2).
3. Sea implementable de forma realista dentro de 1 a 3 meses por un equipo sin experiencia previa en contenedores.
4. Mantenga una ruta de evolución razonable hacia arquitecturas más nativas de nube en el futuro, sin generar lock-in significativo.

## Alternativas consideradas

| # | Opción | Descripción | Motivo de descarte / aceptación |
|---|---|---|---|
| 1 | **EC2 + Auto Scaling Group + ALB (manual)** | Arquitectura clásica armada componente por componente | Válida y con máximo control, pero implica un mayor esfuerzo de configuración inicial (health checks, políticas de escalado, integración ALB-ASG) que compite directamente con el tiempo disponible antes del lanzamiento del nuevo servicio. Dado el horizonte de 1 a 3 meses y la prioridad de entregar la nueva funcionalidad de cara al público, ese esfuerzo adicional de configuración no se justifica frente a una alternativa que ofrezca el mismo modelo subyacente con menor tiempo de puesta en marcha. |
| 2 | **Elastic Beanstalk** | PaaS que orquesta automáticamente EC2 + ASG + ALB + CloudWatch, soporta PHP nativamente | **Seleccionada.** Ver justificación abajo. |
| 3 | **AWS App Runner** | PaaS totalmente gestionado para contenedores/código con auto scaling out-of-the-box | Descartada: requiere contenerizar la aplicación (Docker) antes de migrar, lo cual no es un rehost directo y añade trabajo fuera del alcance definido. |
| 4 | **ECS con Fargate** | Contenedores gestionados sin administración de servidores | Descartada para esta fase: requiere dockerizar Apache/PHP y una curva de aprendizaje que el equipo no tiene tiempo de asumir ahora. Queda documentada como evolución futura (ver sección Consecuencias). |
| 5 | **EKS (Kubernetes gestionado)** | Orquestador de contenedores completo | Descartada: nivel de complejidad operativa desproporcionado frente al alcance y los requisitos identificados en el caso (over-engineering). No hay elementos en el caso que justifiquen la complejidad adicional de un orquestador de contenedores completo en esta fase. |
| 6 | **Amazon Lightsail** | VPS simplificado con plantillas LAMP preconfiguradas | Descartada: si bien facilita una migración rápida, sus capacidades de auto scaling y balanceo de carga son limitadas frente a ASG/ALB nativos — no cumple adecuadamente el requisito de crecimiento rápido y sostenido. |
| 7 | **Lambda + API Gateway (serverless)** | Backend basado en funciones sin servidores | Descartada: PHP monolítico no corre nativamente en Lambda sin capas adicionales (p. ej. Bref). Implica un rediseño de la aplicación, no un rehost, y excede el horizonte de tiempo disponible. |

## Decisión

Se adopta **AWS Elastic Beanstalk** como plataforma de cómputo para la capa de aplicación (Apache + PHP), en su modalidad de entorno con balanceo de carga y auto scaling (Load Balanced, Auto Scaling Environment).

Elastic Beanstalk provisiona y gestiona, por debajo, los mismos recursos estándar de AWS que se hubieran configurado manualmente:

- **EC2** para las instancias de la aplicación.
- **Auto Scaling Group (ASG)** para escalado horizontal y reemplazo automático de instancias no saludables.
- **Application Load Balancer (ALB)** para distribución de carga.
- **CloudWatch Alarms** para las políticas de escalado y monitoreo.

### Justificación

- **Fidelidad al rehost:** el modelo de ejecución es idéntico al de una arquitectura EC2+ASG+ALB manual; Beanstalk no reemplaza el paradigma de VMs por uno propietario, solo automatiza su configuración y despliegue.
- **Velocidad de implementación:** reduce significativamente el esfuerzo de configuración inicial (health checks, integración ASG-ALB, gestión de versiones de despliegue), lo cual es crítico dado el horizonte de 1 a 3 meses y un equipo pequeño.
- **Sin curva de aprendizaje de contenedores:** no requiere dockerizar la aplicación, coherente con la decisión de no asumir esa complejidad en esta fase.
- **No genera lock-in significativo:** los recursos subyacentes (EC2, ASG, ALB) son inspeccionables y operables directamente desde sus propias consolas/APIs. Es posible "graduar" fuera de Beanstalk hacia una gestión manual de esos mismos recursos con bajo esfuerzo si en el futuro se requiere mayor control.
- **Resuelve directamente los Riesgos #1 y #2:** el Auto Scaling Group atiende la escalabilidad ante crecimiento de tráfico, y sus health checks junto con el reemplazo automático de instancias atienden la auto-recuperación sin intervención manual.

## Consecuencias

### Positivas

- Menor tiempo de implementación frente a armar EC2+ASG+ALB manualmente.
- Escalado y auto-recuperación resueltos con configuración mínima.
- Despliegues gestionados (versionado y rollback) sin herramientas adicionales.
- Camino de evolución claro y de bajo riesgo: Beanstalk → gestión manual de EC2/ASG/ALB → contenerización (ECS/Fargate) como pasos incrementales, sin necesidad de re-arquitectura disruptiva. La base de datos (RDS) y el contenido estático (S3/CloudFront), al estar desacoplados desde esta fase, no se ven afectados por esta evolución futura.

### Negativas / Trade-offs aceptados

- Menor control de configuración fina comparado con una arquitectura EC2+ASG+ALB armada manualmente (mitigable parcialmente vía `.ebextensions` cuando se requiera personalización específica).
- Capa de abstracción adicional que el equipo debe conocer, aunque de complejidad considerablemente menor que la de un orquestador de contenedores.
- Esta decisión no contempla contenerización ni arquitectura serverless; ambas quedan explícitamente fuera de alcance para esta fase y documentadas como evolución futura, no como parte de esta migración.

### Seguimiento

- Esta decisión no cubre la capa de datos (ver ADR sobre RDS) ni la estrategia de contenido estático/latencia (ver ADR sobre S3/CloudFront), que se documentan por separado.
- La estrategia de recuperación ante desastres (Multi-AZ vs. Multi-región) se documenta en un ADR independiente, dado que aplica principalmente a la capa de datos.
