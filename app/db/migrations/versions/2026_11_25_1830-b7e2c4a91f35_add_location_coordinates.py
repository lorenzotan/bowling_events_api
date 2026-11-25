"""add location coordinates

Revision ID: b7e2c4a91f35
Revises: 66dcb9f315d0
Create Date: 2026-11-25 18:30:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e2c4a91f35"
down_revision: Union[str, Sequence[str], None] = "66dcb9f315d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("location", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column(
        "location", sa.Column("longitude", sa.Float(), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("location", "longitude")
    op.drop_column("location", "latitude")
