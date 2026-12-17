"""Add supervisor geofencing and attendance location

Revision ID: 2783658aa15d
Revises: a70c3d9e2f11
Create Date: 2026-12-17 20:42:27.406037

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2783658aa15d'
down_revision = 'a70c3d9e2f11'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("attendances", recreate="always") as batch_op:
        batch_op.drop_constraint("ck_attendances_status", type_="check")
        batch_op.alter_column(
            "status",
            existing_type=sa.VARCHAR(length=16),
            type_=sa.String(length=30),
            existing_nullable=False,
        )

    op.execute(
        "UPDATE attendances SET status = 'pending' "
        "WHERE status IN ('present', 'absent')"
    )
    with op.batch_alter_table("attendances", recreate="always") as batch_op:
        batch_op.add_column(sa.Column("check_in_lat", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("check_in_lng", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("distance_m", sa.Float(), nullable=True))
        batch_op.create_check_constraint(
            "ck_attendances_status",
            "status IN ('verified', 'out_of_range', 'pending', 'approved')",
        )

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("site_lat", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("site_lng", sa.Float(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "allowed_radius_m",
                sa.Integer(),
                server_default="150",
                nullable=False,
            )
        )


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("allowed_radius_m")
        batch_op.drop_column("site_lng")
        batch_op.drop_column("site_lat")

    with op.batch_alter_table("attendances", recreate="always") as batch_op:
        batch_op.drop_constraint("ck_attendances_status", type_="check")

    op.execute(
        "UPDATE attendances SET status = CASE "
        "WHEN status IN ('verified', 'approved') THEN 'present' "
        "ELSE 'absent' END"
    )
    with op.batch_alter_table("attendances", recreate="always") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=30),
            type_=sa.VARCHAR(length=16),
            existing_nullable=False,
        )
        batch_op.drop_column("distance_m")
        batch_op.drop_column("check_in_lng")
        batch_op.drop_column("check_in_lat")
        batch_op.create_check_constraint(
            "ck_attendances_status",
            "status IN ('present', 'absent')",
        )
