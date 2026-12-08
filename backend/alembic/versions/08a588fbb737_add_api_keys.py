"""add api keys

Revision ID: 08a588fbb737
Revises: e58f272169f0
Create Date: 2026-12-08 23:53:20.567013

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '08a588fbb737'
down_revision: Union[str, Sequence[str], None] = 'e58f272169f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('api_keys',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('key_prefix', sa.String(length=16), nullable=False),
    sa.Column('key_hash', sa.String(length=64), nullable=False),
    sa.Column('role', sa.String(length=10), nullable=False),
    sa.Column('project_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(role = 'admin' AND project_id IS NULL) OR (role <> 'admin' AND project_id IS NOT NULL)", name='ck_api_key_scope'),
    sa.CheckConstraint("role IN ('admin', 'write', 'read')", name='ck_api_key_role'),
    sa.CheckConstraint('char_length(key_hash) = 64', name='ck_api_key_hash_length'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('key_hash')
    )
    op.create_index(op.f('ix_api_keys_project_id'), 'api_keys', ['project_id'], unique=False)
    # Allow 'auth' activity events (autogenerate does not compare check constraints).
    op.drop_constraint('ck_activity_event_type', 'activity_events', type_='check')
    op.create_check_constraint('ck_activity_event_type', 'activity_events', "event_type IN ('project', 'dataset', 'model', 'experiment', 'job', 'worker', 'auth')")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_api_keys_project_id'), table_name='api_keys')
    op.drop_table('api_keys')
    op.execute("DELETE FROM activity_events WHERE event_type = 'auth'")
    op.drop_constraint('ck_activity_event_type', 'activity_events', type_='check')
    op.create_check_constraint('ck_activity_event_type', 'activity_events', "event_type IN ('project', 'dataset', 'model', 'experiment', 'job', 'worker')")
