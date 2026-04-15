"""Initial migration

Revision ID: 001
Revises: 
Create Date: 2026-04-15 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types
    sync_status = postgresql.ENUM('pending', 'running', 'completed', 'failed', 'cancelled', name='syncstatus', create_type=True)
    sync_status.create(op.get_bind())
    
    patch_status = postgresql.ENUM('pending', 'generating', 'completed', 'failed', name='patchstatus', create_type=True)
    patch_status.create(op.get_bind())
    
    # Users table
    op.create_table('users',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('username', sa.String(length=50), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=True, default='user'),
        sa.Column('is_active', sa.Boolean(), nullable=True, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.Column('last_login', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_users_username'), 'users', ['username'], unique=True)
    
    # Packages table
    op.create_table('packages',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('last_sync', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_packages_name'), 'packages', ['name'], unique=True)
    
    # Package versions table
    op.create_table('package_versions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('package_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('version', sa.String(length=100), nullable=False),
        sa.Column('filename', sa.String(length=500), nullable=False),
        sa.Column('file_type', sa.String(length=50), nullable=False),
        sa.Column('file_size', sa.BigInteger(), nullable=True, default=0),
        sa.Column('sha256', sa.String(length=64), nullable=True),
        sa.Column('uploaded_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.ForeignKeyConstraint(['package_id'], ['packages.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_package_versions_package_id'), 'package_versions', ['package_id'], unique=False)
    
    # Sync jobs table
    op.create_table('sync_jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sync_status, nullable=True, default='pending'),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('total_packages', sa.Integer(), nullable=True, default=0),
        sa.Column('downloaded_packages', sa.Integer(), nullable=True, default=0),
        sa.Column('current_package', sa.String(length=255), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_sync_jobs_status'), 'sync_jobs', ['status'], unique=False)
    op.create_index(op.f('ix_sync_jobs_created_at'), 'sync_jobs', ['created_at'], unique=False)
    
    # Patches table
    op.create_table('patches',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('status', patch_status, nullable=True, default='pending'),
        sa.Column('time_window', sa.Integer(), nullable=True, default=24),
        sa.Column('include_dependencies', sa.Boolean(), nullable=True, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('archive_path', sa.Text(), nullable=True),
        sa.Column('archive_size', sa.Integer(), nullable=True, default=0),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_patches_created_at'), 'patches', ['created_at'], unique=False)
    
    # Allowlist table
    op.create_table('allowlist',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('package_name', sa.String(length=255), nullable=False),
        sa.Column('version_constraint', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_allowlist_package_name'), 'allowlist', ['package_name'], unique=False)
    
    # Blocklist table
    op.create_table('blocklist',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('package_name', sa.String(length=255), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_blocklist_package_name'), 'blocklist', ['package_name'], unique=False)
    
    # Audit logs table
    op.create_table('audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('details', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('ip_address', sa.String(length=45), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True, default=sa.func.now()),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_audit_logs_user_id'), 'audit_logs', ['user_id'], unique=False)
    op.create_index(op.f('ix_audit_logs_action'), 'audit_logs', ['action'], unique=False)
    op.create_index(op.f('ix_audit_logs_created_at'), 'audit_logs', ['created_at'], unique=False)
    op.create_index('ix_audit_logs_user_created', 'audit_logs', ['user_id', 'created_at'])
    
    # Patch packages table (many-to-many)
    op.create_table('patch_packages',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('patch_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('package_version_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('source', sa.String(length=50), nullable=True, default='direct'),
        sa.ForeignKeyConstraint(['patch_id'], ['patches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['package_version_id'], ['package_versions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    
    # Create default admin user
    op.execute("""
        INSERT INTO users (id, username, password_hash, role, is_active)
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            'admin',
            '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYzS3MebAJu',
            'admin',
            true
        )
    """)
    # Password: admin123 (hashed with bcrypt)


def downgrade() -> None:
    op.drop_table('patch_packages')
    op.drop_table('audit_logs')
    op.drop_table('blocklist')
    op.drop_table('allowlist')
    op.drop_table('patches')
    op.drop_table('sync_jobs')
    op.drop_table('package_versions')
    op.drop_table('packages')
    op.drop_table('users')
    
    # Drop enum types
    op.execute("DROP TYPE IF EXISTS patchstatus")
    op.execute("DROP TYPE IF EXISTS syncstatus")
