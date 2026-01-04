"""Create Phone number for user column

Revision ID: 951aed5998d1
Revises: 
Create Date: 2025-12-12 15:12:54.280416

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '951aed5998d1'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None: #ekleme yapacagımız şeyler
    op.add_column('users', sa.Column('phone_number', sa.String(length=20), nullable=True))
    #"""Upgrade schema."""
    #pass


def downgrade() -> None:
    op.drop_column('users','phone_number')
    #"""Downgrade schema."""
    #pass
