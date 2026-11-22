"""Initial relational schema. Revision frozen for the v1 application."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Schema is captured in a standalone snapshot to keep future model edits out of this migration.
    from migrations.schema_v1 import metadata
    metadata.create_all(bind=op.get_bind())


def downgrade():
    from migrations.schema_v1 import metadata
    metadata.drop_all(bind=op.get_bind())
