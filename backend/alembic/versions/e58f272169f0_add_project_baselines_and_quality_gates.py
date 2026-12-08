"""add project baselines and quality gates

Revision ID: e58f272169f0
Revises: f0c5fc26c8e1
Create Date: 2026-12-08 23:41:50.190063

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e58f272169f0'
down_revision: Union[str, Sequence[str], None] = 'f0c5fc26c8e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('quality_gates',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('project_id', sa.Uuid(), nullable=False),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('metric', sa.String(length=30), nullable=False),
    sa.Column('threshold', sa.Float(), nullable=False),
    sa.Column('enabled', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("metric IN ('correctness_min', 'pass_rate_min', 'correctness_drop_max', 'latency_max_ms', 'error_rate_max', 'cost_max_usd')", name='ck_quality_gate_metric'),
    sa.CheckConstraint("metric NOT IN ('correctness_min', 'pass_rate_min', 'error_rate_max') OR threshold <= 1", name='ck_quality_gate_ratio_threshold'),
    sa.CheckConstraint('threshold >= 0', name='ck_quality_gate_threshold'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_quality_gates_project_id'), 'quality_gates', ['project_id'], unique=False)
    op.create_table('project_baselines',
    sa.Column('project_id', sa.Uuid(), nullable=False),
    sa.Column('experiment_id', sa.UUID(), nullable=False),
    sa.Column('set_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['experiment_id'], ['experiments.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('project_id')
    )
    op.create_index(op.f('ix_project_baselines_experiment_id'), 'project_baselines', ['experiment_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_project_baselines_experiment_id'), table_name='project_baselines')
    op.drop_table('project_baselines')
    op.drop_index(op.f('ix_quality_gates_project_id'), table_name='quality_gates')
    op.drop_table('quality_gates')
