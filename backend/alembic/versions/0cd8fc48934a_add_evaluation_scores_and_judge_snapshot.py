"""add evaluation scores and judge snapshot

Revision ID: 0cd8fc48934a
Revises: 1da1bed66d3e
Create Date: 2026-12-08 22:59:54.549861

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0cd8fc48934a'
down_revision: Union[str, Sequence[str], None] = '1da1bed66d3e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('evaluation_scores',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('job_id', sa.UUID(), nullable=False),
    sa.Column('experiment_id', sa.UUID(), nullable=False),
    sa.Column('experiment_model_id', sa.UUID(), nullable=False),
    sa.Column('test_case_id', sa.UUID(), nullable=False),
    sa.Column('metric', sa.String(length=30), nullable=False),
    sa.Column('score', sa.Float(), nullable=True),
    sa.Column('details', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.Column('error_code', sa.String(length=50), nullable=True),
    sa.Column('scorer_version', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("metric IN ('exact_match', 'token_f1', 'semantic_similarity', 'llm_judge')", name='ck_evaluation_score_metric'),
    sa.CheckConstraint('(score IS NULL) <> (error_code IS NULL)', name='ck_evaluation_score_outcome'),
    sa.CheckConstraint('score IS NULL OR (score >= 0 AND score <= 1)', name='ck_evaluation_score_range'),
    sa.ForeignKeyConstraint(['job_id', 'experiment_id', 'experiment_model_id', 'test_case_id'], ['evaluation_jobs.id', 'evaluation_jobs.experiment_id', 'evaluation_jobs.experiment_model_id', 'evaluation_jobs.test_case_id'], name='fk_evaluation_score_job', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('job_id', 'metric', name='uq_evaluation_score_job_metric')
    )
    op.create_index('ix_evaluation_scores_experiment_model_metric', 'evaluation_scores', ['experiment_id', 'experiment_model_id', 'metric'], unique=False)
    op.add_column('experiments', sa.Column('judge_llm_model_id', sa.UUID(), nullable=True))
    op.add_column('experiments', sa.Column('judge_provider', sa.String(length=30), nullable=True))
    op.add_column('experiments', sa.Column('judge_model_identifier', sa.String(length=255), nullable=True))
    op.add_column('experiments', sa.Column('judge_timeout_seconds', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_experiments_judge_llm_model_id'), 'experiments', ['judge_llm_model_id'], unique=False)
    # Match PostgreSQL's default name so create_all and migrations agree.
    op.create_foreign_key('experiments_judge_llm_model_id_fkey', 'experiments', 'llm_models', ['judge_llm_model_id'], ['id'], ondelete='RESTRICT')
    # Autogenerate does not detect check constraints on existing tables.
    op.create_check_constraint('ck_experiment_judge_snapshot', 'experiments', "(judge_llm_model_id IS NULL AND judge_provider IS NULL AND judge_model_identifier IS NULL AND judge_timeout_seconds IS NULL) OR (judge_llm_model_id IS NOT NULL AND judge_provider IN ('gemini', 'groq', 'ollama') AND judge_model_identifier IS NOT NULL AND judge_timeout_seconds BETWEEN 1 AND 600)")


def downgrade() -> None:
    """Downgrade schema."""
    # WARNING: constraint name is None; this directive will fail as
    # rendered.  Add a name, or use a naming convention; see
    # https://alembic.sqlalchemy.org/en/latest/naming.html
    op.drop_constraint('ck_experiment_judge_snapshot', 'experiments', type_='check')
    op.drop_constraint('experiments_judge_llm_model_id_fkey', 'experiments', type_='foreignkey')
    op.drop_index(op.f('ix_experiments_judge_llm_model_id'), table_name='experiments')
    op.drop_column('experiments', 'judge_timeout_seconds')
    op.drop_column('experiments', 'judge_model_identifier')
    op.drop_column('experiments', 'judge_provider')
    op.drop_column('experiments', 'judge_llm_model_id')
    op.drop_index('ix_evaluation_scores_experiment_model_metric', table_name='evaluation_scores')
    op.drop_table('evaluation_scores')
