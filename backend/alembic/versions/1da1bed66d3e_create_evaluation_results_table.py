"""create evaluation results table

Revision ID: 1da1bed66d3e
Revises: fe8db35e7895
Create Date: 2026-12-08 22:49:51.264666

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1da1bed66d3e'
down_revision: Union[str, Sequence[str], None] = 'fe8db35e7895'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Composite foreign key target must exist before evaluation_results.
    op.create_unique_constraint('uq_evaluation_job_result_target', 'evaluation_jobs', ['id', 'experiment_id', 'experiment_model_id', 'test_case_id'])

    op.create_table('evaluation_results',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('job_id', sa.UUID(), nullable=False),
    sa.Column('experiment_id', sa.UUID(), nullable=False),
    sa.Column('experiment_model_id', sa.UUID(), nullable=False),
    sa.Column('test_case_id', sa.UUID(), nullable=False),
    sa.Column('response_text', sa.Text(), nullable=False),
    sa.Column('finish_reason', sa.String(length=100), nullable=True),
    sa.Column('input_tokens', sa.Integer(), nullable=True),
    sa.Column('output_tokens', sa.Integer(), nullable=True),
    sa.Column('total_tokens', sa.Integer(), nullable=True),
    sa.Column('latency_ms', sa.Float(), nullable=False),
    sa.Column('cost_usd', sa.Numeric(precision=20, scale=10), nullable=True),
    sa.Column('provider_request_id', sa.String(length=255), nullable=True),
    sa.Column('attempt_number', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('attempt_number >= 1', name='ck_evaluation_result_attempt'),
    sa.CheckConstraint('cost_usd IS NULL OR cost_usd >= 0', name='ck_evaluation_result_cost'),
    sa.CheckConstraint('input_tokens IS NULL OR input_tokens >= 0', name='ck_evaluation_result_input_tokens'),
    sa.CheckConstraint('latency_ms >= 0', name='ck_evaluation_result_latency'),
    sa.CheckConstraint('output_tokens IS NULL OR output_tokens >= 0', name='ck_evaluation_result_output_tokens'),
    sa.CheckConstraint('total_tokens IS NULL OR total_tokens >= 0', name='ck_evaluation_result_total_tokens'),
    sa.ForeignKeyConstraint(['job_id', 'experiment_id', 'experiment_model_id', 'test_case_id'], ['evaluation_jobs.id', 'evaluation_jobs.experiment_id', 'evaluation_jobs.experiment_model_id', 'evaluation_jobs.test_case_id'], name='fk_evaluation_result_job', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('job_id', name='uq_evaluation_result_job')
    )
    op.create_index('ix_evaluation_results_experiment_model', 'evaluation_results', ['experiment_id', 'experiment_model_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_evaluation_results_experiment_model', table_name='evaluation_results')
    op.drop_table('evaluation_results')
    op.drop_constraint('uq_evaluation_job_result_target', 'evaluation_jobs', type_='unique')
