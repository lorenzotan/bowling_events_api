"""add event subcategory, description and image

Revision ID: c3f9a2d18e47
Revises: b7e2c4a91f35
Create Date: 2026-12-02 04:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
import sqlmodel
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3f9a2d18e47"
down_revision: Union[str, Sequence[str], None] = "b7e2c4a91f35"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "event",
        sa.Column(
            "subcategory", sqlmodel.sql.sqltypes.AutoString(), nullable=True
        ),
    )
    op.add_column("event", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "event",
        sa.Column(
            "image_url", sqlmodel.sql.sqltypes.AutoString(), nullable=True
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("event", "image_url")
    op.drop_column("event", "description")
    op.drop_column("event", "subcategory")
