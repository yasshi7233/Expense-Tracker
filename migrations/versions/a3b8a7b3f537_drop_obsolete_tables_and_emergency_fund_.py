"""drop obsolete tables and emergency fund target

Revision ID: a3b8a7b3f537
Revises: 39f880e43c78
Create Date: 2026-12-12 23:20:11.275808

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a3b8a7b3f537'
down_revision = '39f880e43c78'
branch_labels = None
depends_on = None

# Ordered to satisfy foreign-key dependencies from child tables to parent tables.
OBSOLETE_TABLES = (
    'expense_splits',
    'settlements',
    'shared_expenses',
    'group_members',
    'expense_groups',
    'budgets',
    'recurring_expenses',
    'savings_goals',
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for table_name in OBSOLETE_TABLES:
        if inspector.has_table(table_name):
            op.drop_table(table_name)

    user_columns = {col['name'] for col in inspector.get_columns('users')}
    if 'emergency_fund_target' in user_columns:
        with op.batch_alter_table('users', schema=None) as batch_op:
            batch_op.drop_column('emergency_fund_target')


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    user_columns = {col['name'] for col in inspector.get_columns('users')}
    if 'emergency_fund_target' not in user_columns:
        with op.batch_alter_table('users', schema=None) as batch_op:
            batch_op.add_column(
                sa.Column(
                    'emergency_fund_target',
                    sa.Numeric(precision=12, scale=2),
                    nullable=False,
                    server_default='0.00',
                )
            )
