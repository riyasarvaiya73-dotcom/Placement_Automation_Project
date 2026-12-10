"""add student id to applications

Revision ID: c17d55f4c3c6
Revises: 7e3df5275cae
Create Date: 2026-11-06 13:47:42.787296

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c17d55f4c3c6'
down_revision: Union[str, Sequence[str], None] = '7e3df5275cae'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    # Stage 1: Add student_id temporarily as nullable
    with op.batch_alter_table("applications") as batch_op:
        batch_op.add_column(
            sa.Column("student_id", sa.Integer(), nullable=True)
        )

        batch_op.create_foreign_key(
            "fk_applications_student_id_students",
            "students",
            ["student_id"],
            ["id"]
        )

    # Stage 2: Assign existing application to Student ID 1
    op.execute(
        "UPDATE applications SET student_id = 1 WHERE student_id IS NULL"
    )

    # Stage 3: Make student_id mandatory
    with op.batch_alter_table("applications") as batch_op:
        batch_op.alter_column(
            "student_id",
            existing_type=sa.Integer(),
            nullable=False
        )


def downgrade() -> None:
    with op.batch_alter_table("applications") as batch_op:
        batch_op.drop_constraint(
            "fk_applications_student_id_students",
            type_="foreignkey"
        )
        batch_op.drop_column("student_id")
