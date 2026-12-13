"""enforce transaction ownership and constraints

Revision ID: 39f880e43c78
Revises: b50bf3fe8abc
Create Date: 2026-12-12 22:40:19.556696

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '39f880e43c78'
down_revision = 'b50bf3fe8abc'
branch_labels = None
depends_on = None

FK_NAME = 'fk_transactions_user_id_users'
NAMING_CONVENTION = {
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
}


def upgrade():
    bind = op.get_bind()

    # Pre-flight validation: never silently delete or reassign invalid records.
    null_user_count = bind.execute(
        sa.text('SELECT COUNT(*) FROM transactions WHERE user_id IS NULL')
    ).scalar()
    orphan_user_count = bind.execute(
        sa.text(
            'SELECT COUNT(*) FROM transactions '
            'WHERE user_id IS NOT NULL AND user_id NOT IN (SELECT id FROM users)'
        )
    ).scalar()
    invalid_type_count = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM transactions "
            "WHERE type IS NULL OR type NOT IN ('income', 'expense')"
        )
    ).scalar()
    invalid_amount_count = bind.execute(
        sa.text(
            'SELECT COUNT(*) FROM transactions WHERE amount IS NULL OR amount <= 0'
        )
    ).scalar()

    if any([null_user_count, orphan_user_count, invalid_type_count, invalid_amount_count]):
        raise RuntimeError(
            'Cannot apply strict transaction constraints: '
            f'null_user_id={null_user_count}, '
            f'orphaned_user_id={orphan_user_count}, '
            f'invalid_type={invalid_type_count}, '
            f'non_positive_amount={invalid_amount_count}.'
        )

    inspector = sa.inspect(bind)
    existing_fks = inspector.get_foreign_keys('transactions')
    existing_checks = {
        c['name']
        for c in inspector.get_check_constraints('transactions')
        if c.get('name')
    }
    existing_indexes = {
        idx['name']
        for idx in inspector.get_indexes('transactions')
        if idx.get('name')
    }

    with op.batch_alter_table(
        'transactions',
        schema=None,
        naming_convention=NAMING_CONVENTION,
    ) as batch_op:
        for fk in existing_fks:
            fk_name = fk.get('name') or FK_NAME
            batch_op.drop_constraint(fk_name, type_='foreignkey')

        batch_op.alter_column(
            'user_id',
            existing_type=sa.Integer(),
            nullable=False,
        )

        batch_op.create_foreign_key(
            FK_NAME,
            'users',
            ['user_id'],
            ['id'],
            ondelete='CASCADE',
        )

        if 'check_valid_type' not in existing_checks:
            batch_op.create_check_constraint(
                'check_valid_type',
                "type IN ('income', 'expense')",
            )

        if 'check_positive_amount' not in existing_checks:
            batch_op.create_check_constraint(
                'check_positive_amount',
                'amount > 0',
            )

        if 'ix_transactions_user_id' not in existing_indexes:
            batch_op.create_index('ix_transactions_user_id', ['user_id'], unique=False)

        if 'ix_transactions_date' not in existing_indexes:
            batch_op.create_index('ix_transactions_date', ['date'], unique=False)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_fks = inspector.get_foreign_keys('transactions')
    existing_checks = {
        c['name']
        for c in inspector.get_check_constraints('transactions')
        if c.get('name')
    }

    with op.batch_alter_table(
        'transactions',
        schema=None,
        naming_convention=NAMING_CONVENTION,
    ) as batch_op:
        if 'check_positive_amount' in existing_checks:
            batch_op.drop_constraint('check_positive_amount', type_='check')

        if 'check_valid_type' in existing_checks:
            batch_op.drop_constraint('check_valid_type', type_='check')

        for fk in existing_fks:
            fk_name = fk.get('name') or FK_NAME
            batch_op.drop_constraint(fk_name, type_='foreignkey')

        batch_op.alter_column(
            'user_id',
            existing_type=sa.Integer(),
            nullable=True,
        )

        batch_op.create_foreign_key(
            FK_NAME,
            'users',
            ['user_id'],
            ['id'],
            ondelete='CASCADE',
        )
