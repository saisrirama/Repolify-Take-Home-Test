"""add run metrics to ingestion runs

Revision ID: 20260602_03_add_run_metrics
Revises: 20260602_02_add_metrics
Create Date: 2026-06-02 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '20260602_03_add_run_metrics'
down_revision = '20260602_02_add_metrics'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('ingestion_runs', sa.Column('discovered_records', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('ingestion_runs', sa.Column('successful_records', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('ingestion_runs', sa.Column('skipped_records', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('ingestion_runs', sa.Column('failed_records', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('ingestion_runs', sa.Column('error_details', sa.JSON(), nullable=True, server_default='[]'))

def downgrade():
    op.drop_column('ingestion_runs', 'error_details')
    op.drop_column('ingestion_runs', 'failed_records')
    op.drop_column('ingestion_runs', 'skipped_records')
    op.drop_column('ingestion_runs', 'successful_records')
    op.drop_column('ingestion_runs', 'discovered_records')
