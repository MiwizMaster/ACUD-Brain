"""du lieu minh hoa (is_demo) va tri thuc hoc tu chuyen gia

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('projects', sa.Column('is_demo', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        'expert_knowledge',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('role_code', sa.String(60), sa.ForeignKey('agent_profiles.code', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(20), nullable=False),
        sa.Column('title', sa.String(300), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('source_person', sa.String(200), nullable=False, server_default=''),
        sa.Column('source_note', sa.String(500), nullable=False, server_default=''),
        sa.Column('status', sa.String(20), nullable=False, server_default='proposed'),
        sa.Column('is_demo', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id')),
        sa.Column('approved_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id')),
        sa.Column('approved_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind in ('van_phong','tu_duy','bai_hoc','checklist','vi_du','thuat_ngu')"),
        sa.CheckConstraint("status in ('proposed','approved','retired')"),
    )
    op.create_index('ix_expert_knowledge_role_code', 'expert_knowledge', ['role_code'])


def downgrade():
    op.drop_index('ix_expert_knowledge_role_code', 'expert_knowledge')
    op.drop_table('expert_knowledge')
    op.drop_column('projects', 'is_demo')
