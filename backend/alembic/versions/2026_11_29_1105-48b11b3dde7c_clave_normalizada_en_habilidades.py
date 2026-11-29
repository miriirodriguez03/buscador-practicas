"""clave normalizada en habilidades

Revision ID: 48b11b3dde7c
Revises: 1bbb1225b02c
Create Date: 2026-11-29 11:05:52.041385

"""
from typing import Sequence, Union

import unicodedata

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '48b11b3dde7c'
down_revision: Union[str, Sequence[str], None] = '1bbb1225b02c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _normalizar(texto: str) -> str:
    """Copia de app.utils.texto.normalizar en el momento de esta migración.

    Las migraciones no importan código de la app: si esa función cambia en el futuro,
    esta migración debe seguir haciendo exactamente lo mismo.
    """
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return " ".join(sin_tildes.split()).casefold()


def upgrade() -> None:
    # 1. Añadir la columna permitiendo vacíos, para no fallar si ya hay habilidades
    with op.batch_alter_table("habilidades", schema=None) as batch_op:
        batch_op.add_column(sa.Column("clave", sa.String(length=100), nullable=True))

    # 2. Rellenarla a partir del nombre de las habilidades existentes
    conexion = op.get_bind()
    habilidades = sa.table("habilidades", sa.column("id"), sa.column("nombre"), sa.column("clave"))
    for id_, nombre in conexion.execute(sa.select(habilidades.c.id, habilidades.c.nombre)):
        conexion.execute(
            habilidades.update().where(habilidades.c.id == id_).values(clave=_normalizar(nombre))
        )

    # 3. Hacerla obligatoria y única; el nombre deja de ser único
    with op.batch_alter_table("habilidades", schema=None) as batch_op:
        batch_op.alter_column("clave", existing_type=sa.String(length=100), nullable=False)
        batch_op.drop_constraint(batch_op.f("uq_habilidades_nombre"), type_="unique")
        batch_op.create_unique_constraint(batch_op.f("uq_habilidades_clave"), ["clave"])


def downgrade() -> None:
    with op.batch_alter_table("habilidades", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("uq_habilidades_clave"), type_="unique")
        batch_op.create_unique_constraint(batch_op.f("uq_habilidades_nombre"), ["nombre"])
        batch_op.drop_column("clave")
