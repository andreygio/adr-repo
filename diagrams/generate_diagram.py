from diagrams import Diagram, Cluster, Edge
from diagrams.aws.compute import EC2
from diagrams.aws.database import RDS
from diagrams.aws.storage import ElasticFileSystemEFS
from diagrams.aws.network import CloudFront, ELB
from diagrams.aws.security import KMS
from diagrams.aws.general import Users

graph_attr = {
    "fontsize": "20",
    "bgcolor": "white",
    "pad": "0.4",
    "splines": "polyline",
    "nodesep": "0.6",
    "ranksep": "0.8",
    "compound": "true",
}

node_attr = {
    "fontsize": "12",
    "imagepos": "tc",
}

with Diagram(
    "Arquitectura AWS Consolidada",
    filename="aws_architecture",
    show=False,
    direction="TB",
    graph_attr=graph_attr,
    node_attr=node_attr,
    outformat="png",
):
    user = Users("Usuario")
    cf = CloudFront("CloudFront\n(TLS/HTTPS)")

    with Cluster("Región AWS"):
        alb = ELB("Application\nLoad Balancer")

        with Cluster("Elastic Beanstalk\n(entorno gestionado)"):
            with Cluster(
                "Auto Scaling Group · Zona A + Zona B",
                graph_attr={"style": "dashed", "bgcolor": "none", "margin": "30"},
            ) as asg:
                ec2a = EC2("EC2 App\n(EBS cifrado)")
                ec2b = EC2("EC2 App\n(EBS cifrado)")

        with Cluster(
            "Almacenamiento de Datos",
            graph_attr={"style": "dashed", "bgcolor": "none", "margin": "30"},
        ) as storage:
            rds = RDS("RDS MySQL\nMulti-AZ")
            efs = ElasticFileSystemEFS("Amazon EFS\n(multi-AZ)")

        kms = KMS("AWS KMS\n(cifrado en reposo)")

        alb >> Edge() >> ec2a
        alb >> Edge() >> ec2b
        ec2a >> Edge(style="dashed", color="gray", arrowhead="none", constraint="false") >> ec2b
        ec2a >> Edge(ltail=asg.name) >> rds
        ec2b >> Edge(ltail=asg.name) >> efs
        # Arista invisible solo para anclar a KMS en la misma fila que RDS/EFS
        # (a la derecha, junto a EFS) sin alterar el contenedor de almacenamiento.
        ec2b >> Edge(style="invis") >> kms
        kms >> Edge(style="dashed", color="gray", lhead=storage.name, constraint="false") >> efs

    user >> Edge() >> cf >> Edge() >> alb