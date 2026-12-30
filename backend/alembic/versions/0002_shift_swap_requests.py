"""shift swap requests"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_assignment_scope", "assignments", ["workspace_id", "schedule_id", "id"]
    )
    op.create_table(
        "shift_swap_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=False),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("target_assignment_id", sa.Integer(), nullable=False),
        sa.Column("requester_id", sa.Integer(), nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name="swap_status"
        ),
        sa.CheckConstraint(
            "assignment_id <> target_assignment_id AND requester_id <> target_id",
            name="swap_distinct",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "schedule_id", "assignment_id"],
            ["assignments.workspace_id", "assignments.schedule_id", "assignments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "schedule_id", "requester_id"],
            [
                "availabilities.workspace_id",
                "availabilities.schedule_id",
                "availabilities.id",
            ],
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "schedule_id", "target_assignment_id"],
            ["assignments.workspace_id", "assignments.schedule_id", "assignments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "schedule_id", "target_id"],
            [
                "availabilities.workspace_id",
                "availabilities.schedule_id",
                "availabilities.id",
            ],
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("shift_swap_requests")
    op.drop_constraint("uq_assignment_scope", "assignments", type_="unique")
