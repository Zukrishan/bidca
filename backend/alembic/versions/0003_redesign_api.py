"""email prefs, account deletion, transaction delivery

Revision ID: 0003
Revises: 0002
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_PREFS = '{"outbid": true, "ending_soon": true, "won": true, "offers": true, "newsletter": false}'


def upgrade() -> None:
    op.add_column('users', sa.Column('email_prefs', postgresql.JSONB(astext_type=sa.Text()),
                                     server_default=sa.text(f"'{DEFAULT_PREFS}'::jsonb"), nullable=False))
    op.add_column('users', sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('transactions', sa.Column('delivery_method', sa.Text(), nullable=True))
    op.add_column('transactions', sa.Column('buyer_note', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('transactions', 'buyer_note')
    op.drop_column('transactions', 'delivery_method')
    op.drop_column('users', 'deleted_at')
    op.drop_column('users', 'email_prefs')
