# Diagrama de arquitectura (íconos oficiales de AWS)

Generado con [`diagrams`](https://diagrams.mingrammer.com/) (Python), que usa el set oficial de íconos de arquitectura de AWS y Graphviz para el layout.

## Requisitos

- Python 3.8+
- Graphviz instalado a nivel de sistema (`apt install graphviz` / `brew install graphviz`)

## Uso

```bash
pip install -r requirements.txt
python3 generate_diagram.py
```

Genera `aws_architecture.png` en esta misma carpeta.

## Edición

El archivo `generate_diagram.py` define la topología completa (nodos, clusters y edges). Cada nodo usa un ícono real de AWS importado desde `diagrams.aws.*`. Para añadir o quitar componentes, edita la sección correspondiente dentro del bloque `with Diagram(...)`.