"""Require mailbox verification and preserve existing ledger denominations."""
import sqlalchemy as sa
from alembic import op

revision = "d1f239b876ab"
down_revision = "b15fc4b98a76"
branch_labels = None
depends_on = None


def upgrade():
    rules = op.create_table("currency_rules",
                            sa.Column("code", sa.String(3), primary_key=True),
                            sa.Column("locale", sa.String(16), nullable=False))
    pairs = ["INR en-IN","USD en-US","EUR de-DE","GBP en-GB","CAD en-CA","AUD en-AU","NZD en-NZ","CHF de-CH","SGD en-SG","HKD zh-HK","AED en-AE","SAR ar-SA","ZAR en-ZA","BRL pt-BR","MXN es-MX","CNY zh-CN","PHP en-PH","MYR ms-MY","THB th-TH","PKR en-PK","BDT bn-BD","NPR ne-NP","LKR en-LK","KES en-KE","NGN en-NG","SEK sv-SE","NOK nb-NO","DKK da-DK","PLN pl-PL","TRY tr-TR","ILS he-IL","EGP ar-EG"]
    op.bulk_insert(rules, [{"code": code, "locale": loc} for code, loc in map(str.split, pairs)])
    op.add_column("organizations", sa.Column("currency", sa.String(3), nullable=False, server_default="INR"))
    op.add_column("users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table("email_challenges",
                    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
                    sa.Column("challenge", sa.String(64), unique=True, nullable=False),
                    sa.Column("digest", sa.String(64), nullable=False),
                    sa.Column("sent", sa.Integer(), nullable=False),
                    sa.Column("failures", sa.Integer(), nullable=False))


def downgrade():
    op.drop_table("email_challenges")
    op.drop_column("users", "email_verified")
    op.drop_column("organizations", "currency")
    op.drop_table("currency_rules")
