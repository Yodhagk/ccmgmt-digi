"""Account types and workspace-scoped staff identifiers."""
import sqlalchemy as sa
from alembic import op

revision = "b15fc4b98a76"
down_revision = "89246fdc1793"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("organizations", sa.Column("account_type", sa.String(16), nullable=False, server_default="workspace"))
    op.add_column("users", sa.Column("employee_id", sa.String(40)))
    op.execute("UPDATE users SET employee_id = 'EMP-' || upper(id) WHERE role <> 'customer'")
    op.create_index("uq_users_org_employee", "users", ["org_id", "employee_id"], unique=True)


def downgrade():
    op.drop_index("uq_users_org_employee", table_name="users")
    op.drop_column("users", "employee_id")
    op.drop_column("organizations", "account_type")
