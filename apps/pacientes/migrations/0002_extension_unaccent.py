from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    """
    Activa la extensión `unaccent` de PostgreSQL (CREATE EXTENSION IF NOT EXISTS unaccent).
    La usa la búsqueda ?q= de pacientes para ignorar tildes. No modifica ninguna tabla.
    Revertirla (migrate pacientes 0001) ejecuta DROP EXTENSION unaccent.
    """

    dependencies = [
        ('pacientes', '0001_initial'),
    ]

    operations = [
        UnaccentExtension(),
    ]
