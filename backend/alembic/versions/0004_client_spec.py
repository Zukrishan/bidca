"""client spec v1.0: profile, email verification, exchange methods, drafts, report handling

Revision ID: 0004
Revises: 0003
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TS = sa.DateTime(timezone=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    op.add_column('users', sa.Column('display_name', sa.Text(), nullable=True))
    op.add_column('users', sa.Column('avatar_url', sa.Text(), nullable=True))
    op.add_column('users', sa.Column('email_verified', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('users', sa.Column('email_verified_at', TS, nullable=True))
    op.add_column('users', sa.Column('age_confirmed_at', TS, nullable=True))
    op.add_column('users', sa.Column('terms_accepted_at', TS, nullable=True))
    op.add_column('users', sa.Column('onboarding_completed_at', TS, nullable=True))
    op.add_column('users', sa.Column('preferred_exchange', JSONB, server_default=sa.text("'[]'::jsonb"), nullable=False))
    # Accounts made before email verification existed keep working and skip the walkthrough.
    op.execute("UPDATE users SET email_verified = true, email_verified_at = now(), onboarding_completed_at = now()")

    op.add_column('listings', sa.Column('exchange_methods', JSONB, server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column('listings', sa.Column('attributes', JSONB, server_default=sa.text("'{}'::jsonb"), nullable=False))
    op.add_column('listings', sa.Column('duplicate_of', sa.Text(), nullable=True))
    op.create_foreign_key('fk_listings_duplicate_of', 'listings', 'listings', ['duplicate_of'], ['id'], ondelete='SET NULL')
    op.add_column('listings', sa.Column('submitted_at', TS, nullable=True))
    op.execute("UPDATE listings SET submitted_at = created_at WHERE status <> 'draft'")
    op.create_index('ix_listings_seller_id_submitted_at', 'listings', ['seller_id', 'submitted_at'])

    op.add_column('transactions', sa.Column('completed_at', TS, nullable=True))

    op.add_column('reports', sa.Column('resolution', sa.Text(), nullable=True))
    op.add_column('reports', sa.Column('admin_note', sa.Text(), nullable=True))
    op.add_column('reports', sa.Column('resolved_by', sa.Text(), nullable=True))
    op.create_foreign_key('fk_reports_resolved_by', 'reports', 'users', ['resolved_by'], ['id'], ondelete='SET NULL')
    op.add_column('reports', sa.Column('resolved_at', TS, nullable=True))

    op.create_table(
        'email_verification_tokens',
        sa.Column('id', sa.Text(), primary_key=True),
        sa.Column('user_id', sa.Text(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False, unique=True),
        sa.Column('expires_at', TS, nullable=False),
        sa.Column('used_at', TS, nullable=True),
        sa.Column('created_at', TS, server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('ix_email_verification_tokens_user_id', 'email_verification_tokens', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_email_verification_tokens_user_id', table_name='email_verification_tokens')
    op.drop_table('email_verification_tokens')
    op.drop_column('reports', 'resolved_at')
    op.drop_constraint('fk_reports_resolved_by', 'reports', type_='foreignkey')
    op.drop_column('reports', 'resolved_by')
    op.drop_column('reports', 'admin_note')
    op.drop_column('reports', 'resolution')
    op.drop_column('transactions', 'completed_at')
    op.drop_index('ix_listings_seller_id_submitted_at', table_name='listings')
    op.drop_column('listings', 'submitted_at')
    op.drop_constraint('fk_listings_duplicate_of', 'listings', type_='foreignkey')
    op.drop_column('listings', 'duplicate_of')
    op.drop_column('listings', 'attributes')
    op.drop_column('listings', 'exchange_methods')
    for col in ('preferred_exchange', 'onboarding_completed_at', 'terms_accepted_at', 'age_confirmed_at',
                'email_verified_at', 'email_verified', 'avatar_url', 'display_name'):
        op.drop_column('users', col)
