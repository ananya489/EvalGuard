"""create evaluation jobs queue table

Revision ID: fe8db35e7895
Revises: 2f4c2da7f1f0
Create Date: 2026-12-08 22:35:26.819563

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fe8db35e7895'
down_revision: Union[str, Sequence[str], None] = '2f4c2da7f1f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Composite foreign key targets must exist before evaluation_jobs.
    op.create_unique_constraint('uq_experiment_model_id_experiment', 'experiment_models', ['id', 'experiment_id'])
    op.create_unique_constraint('uq_experiment_id_dataset_version', 'experiments', ['id', 'dataset_version_id'])
    op.create_unique_constraint('uq_test_case_id_dataset_version', 'test_cases', ['id', 'dataset_version_id'])

    op.create_table('evaluation_jobs',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('experiment_id', sa.UUID(), nullable=False),
    sa.Column('experiment_model_id', sa.UUID(), nullable=False),
    sa.Column('test_case_id', sa.UUID(), nullable=False),
    sa.Column('dataset_version_id', sa.UUID(), nullable=False),
    sa.Column('status', sa.String(length=20), server_default=sa.text("'queued'"), nullable=False),
    sa.Column('priority', sa.SmallInteger(), server_default=sa.text('0'), nullable=False),
    sa.Column('attempt_count', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('max_attempts', sa.Integer(), nullable=False),
    sa.Column('available_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('worker_id', sa.String(length=100), nullable=True),
    sa.Column('lease_token', sa.UUID(), nullable=True),
    sa.Column('lease_expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('heartbeat_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_error_code', sa.String(length=50), nullable=True),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(status = 'running' AND worker_id IS NOT NULL AND lease_token IS NOT NULL AND lease_expires_at IS NOT NULL AND attempt_count >= 1) OR (status <> 'running' AND worker_id IS NULL AND lease_token IS NULL AND lease_expires_at IS NULL)", name='ck_evaluation_job_lease_state'),
    sa.CheckConstraint("(status IN ('succeeded', 'failed', 'cancelled')) = (completed_at IS NOT NULL)", name='ck_evaluation_job_completed_at'),
    sa.CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')", name='ck_evaluation_job_status'),
    sa.CheckConstraint('attempt_count >= 0 AND attempt_count <= max_attempts', name='ck_evaluation_job_attempt_count'),
    sa.CheckConstraint('max_attempts BETWEEN 1 AND 10', name='ck_evaluation_job_max_attempts'),
    sa.CheckConstraint('priority BETWEEN -1000 AND 1000', name='ck_evaluation_job_priority'),
    sa.ForeignKeyConstraint(['experiment_id', 'dataset_version_id'], ['experiments.id', 'experiments.dataset_version_id'], name='fk_evaluation_job_experiment', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['experiment_model_id', 'experiment_id'], ['experiment_models.id', 'experiment_models.experiment_id'], name='fk_evaluation_job_experiment_model', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['test_case_id', 'dataset_version_id'], ['test_cases.id', 'test_cases.dataset_version_id'], name='fk_evaluation_job_test_case', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('experiment_id', 'experiment_model_id', 'test_case_id', name='uq_evaluation_job_identity')
    )
    op.create_index('ix_evaluation_jobs_claim', 'evaluation_jobs', [sa.literal_column('priority DESC'), 'available_at', 'created_at'], unique=False, postgresql_where=sa.text("status = 'queued'"))
    op.create_index('ix_evaluation_jobs_experiment_status', 'evaluation_jobs', ['experiment_id', 'status'], unique=False)
    op.create_index('ix_evaluation_jobs_lease_expiry', 'evaluation_jobs', ['lease_expires_at'], unique=False, postgresql_where=sa.text("status = 'running'"))
    op.create_index('ix_evaluation_jobs_test_case_id', 'evaluation_jobs', ['test_case_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_evaluation_jobs_test_case_id', table_name='evaluation_jobs')
    op.drop_index('ix_evaluation_jobs_lease_expiry', table_name='evaluation_jobs', postgresql_where=sa.text("status = 'running'"))
    op.drop_index('ix_evaluation_jobs_experiment_status', table_name='evaluation_jobs')
    op.drop_index('ix_evaluation_jobs_claim', table_name='evaluation_jobs', postgresql_where=sa.text("status = 'queued'"))
    op.drop_table('evaluation_jobs')

    # Drop composite foreign key targets after the referencing table.
    op.drop_constraint('uq_test_case_id_dataset_version', 'test_cases', type_='unique')
    op.drop_constraint('uq_experiment_id_dataset_version', 'experiments', type_='unique')
    op.drop_constraint('uq_experiment_model_id_experiment', 'experiment_models', type_='unique')
