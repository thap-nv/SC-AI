"""Registered vehicles and the visits read at the gate."""

import sqlalchemy as sa
from alembic import op

revision = "004_gate"
down_revision = "003_camera_multi_view"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 001 builds the schema from the current models, so a fresh database already has the tables.
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "vehicles" not in tables:
        op.create_table(
            "vehicles",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("factory_id", sa.String(length=36), sa.ForeignKey("factories.id"), nullable=False),
            sa.Column("plate", sa.String(length=16), nullable=False),
            sa.Column("company", sa.String(length=200), nullable=False),
            sa.Column("vehicle_type", sa.String(length=32), nullable=False),
            sa.Column("valid_until", sa.Date(), nullable=True),
            sa.Column("blocked", sa.Boolean(), nullable=False),
            sa.Column("note", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("factory_id", "plate", name="uq_vehicle_factory_plate"),
        )
    if "gate_events" not in tables:
        op.create_table(
            "gate_events",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("factory_id", sa.String(length=36), sa.ForeignKey("factories.id"), nullable=False),
            sa.Column("camera_id", sa.String(length=36), sa.ForeignKey("cameras.id"), nullable=False),
            sa.Column("zone_id", sa.String(length=36), sa.ForeignKey("zones.id"), nullable=True),
            sa.Column("vehicle_id", sa.String(length=36), sa.ForeignKey("vehicles.id"), nullable=True),
            sa.Column("incident_id", sa.String(length=36), sa.ForeignKey("incidents.id"), nullable=True),
            sa.Column("visit_id", sa.String(length=64), nullable=False),
            sa.Column("plate_read", sa.String(length=32), nullable=False),
            sa.Column("plate", sa.String(length=16), nullable=True),
            sa.Column("confidence", sa.Float(), nullable=True),
            sa.Column("vehicle_type", sa.String(length=32), nullable=True),
            sa.Column("result", sa.String(length=16), nullable=False),
            sa.Column("reason", sa.String(length=32), nullable=True),
            sa.Column("decision", sa.String(length=16), nullable=True),
            sa.Column("decided_by", sa.String(length=36), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("comment", sa.Text(), nullable=False),
            sa.Column("snapshot_key", sa.Text(), nullable=True),
            sa.Column("plate_key", sa.Text(), nullable=True),
            sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("ai_mode", sa.String(length=16), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("camera_id", "visit_id", name="uq_gate_event_visit"),
        )
        for column in ("camera_id", "plate", "result", "seen_at"):
            op.create_index(f"ix_gate_events_{column}", "gate_events", [column])


def downgrade() -> None:
    op.drop_table("gate_events")
    op.drop_table("vehicles")
