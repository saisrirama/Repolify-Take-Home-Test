"""add metrics to ingestion runs

Revision ID: 20260602_02_add_metrics
Revises: 20240602_01_initial
Create Date: 2026-06-02 20:50:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20260602_02_add_metrics'
down_revision = '20240602_01_initial'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('ingestion_runs', sa.Column('valid_records_stored', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('ingestion_runs', sa.Column('records_skipped', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('ingestion_runs', sa.Column('parsing_errors', sa.Integer(), nullable=False, server_default='0'))

def downgrade():
    op.drop_column('ingestion_runs', 'parsing_errors')
    op.drop_column('ingestion_runs', 'records_skipped')
    op.drop_column('ingestion_runs', 'valid_records_stored')
