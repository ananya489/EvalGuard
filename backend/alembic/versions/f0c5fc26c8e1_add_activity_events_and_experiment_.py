"""add activity events and experiment lineage

Revision ID: f0c5fc26c8e1
Revises: 0cd8fc48934a
Create Date: 2026-12-08 23:32:05.729574

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'f0c5fc26c8e1'
down_revision: Union[str, Sequence[str], None] = '0cd8fc48934a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('activity_events',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text('clock_timestamp()'), nullable=False),
    sa.Column('event_type', sa.String(length=30), nullable=False),
    sa.Column('action', sa.String(length=50), nullable=False),
    sa.Column('severity', sa.String(length=10), nullable=False),
    sa.Column('resource_type', sa.String(length=30), nullable=False),
    sa.Column('resource_id', sa.UUID(), nullable=False),
    sa.Column('project_id', sa.UUID(), nullable=True),
    sa.Column('experiment_id', sa.UUID(), nullable=True),
    sa.Column('message', sa.String(length=500), nullable=False),
    sa.Column('details', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.CheckConstraint("event_type IN ('project', 'dataset', 'model', 'experiment', 'job', 'worker')", name='ck_activity_event_type'),
    sa.CheckConstraint("severity IN ('info', 'warning', 'error')", name='ck_activity_event_severity'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_activity_events_experiment', 'activity_events', ['experiment_id', 'occurred_at'], unique=False)
    op.create_index('ix_activity_events_occurred', 'activity_events', ['occurred_at', 'id'], unique=False)
    op.create_index('ix_activity_events_project', 'activity_events', ['project_id', 'occurred_at'], unique=False)
    op.add_column('experiments', sa.Column('parent_experiment_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_experiments_parent_experiment_id'), 'experiments', ['parent_experiment_id'], unique=False)
    op.create_foreign_key('experiments_parent_experiment_id_fkey', 'experiments', 'experiments', ['parent_experiment_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    """Downgrade schema."""
    # WARNING: constraint name is None; this directive will fail as
    # rendered.  Add a name, or use a naming convention; see
    # https://alembic.sqlalchemy.org/en/latest/naming.html
    op.drop_constraint('experiments_parent_experiment_id_fkey', 'experiments', type_='foreignkey')
    op.drop_index(op.f('ix_experiments_parent_experiment_id'), table_name='experiments')
    op.drop_column('experiments', 'parent_experiment_id')
    op.drop_index('ix_activity_events_project', table_name='activity_events')
    op.drop_index('ix_activity_events_occurred', table_name='activity_events')
    op.drop_index('ix_activity_events_experiment', table_name='activity_events')
    op.drop_table('activity_events')
