"""default category rules: common Indian merchants -> default categories

Built-in rules (user_id NULL). Matching is on whole words (see app/services/rules.py), so
"OLA" matches "OLA CABS" or "UPI/OLA/..." but not "COCA COLA". When several rules match, the
longest pattern wins, so "SWIGGY INSTAMART" (groceries) beats "SWIGGY" (food delivery).

Revision ID: 0006
Revises: 0005
Create Date: 2027-01-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# category name (a default category from 0003) -> patterns. Frozen: changes need a new migration.
DEFAULT_RULES: dict[str, list[str]] = {
    "Food delivery": ["SWIGGY", "ZOMATO", "BUNDL TECHNOLOGIES", "EATSURE", "DOMINOS"],
    "Groceries": [
        "SWIGGY INSTAMART",
        "INSTAMART",
        "BIGBASKET",
        "BLINKIT",
        "ZEPTO",
        "DMART",
        "JIOMART",
        "GROFERS",
    ],
    "Restaurants & cafes": ["STARBUCKS", "CAFE COFFEE DAY", "CHAAYOS", "MCDONALDS", "KFC"],
    "Cab & auto": ["UBER", "OLA", "OLACABS", "RAPIDO", "NAMMA YATRI"],
    "Fuel": ["HPCL", "BPCL", "IOCL", "INDIAN OIL", "BHARAT PETROLEUM", "HINDUSTAN PETROLEUM"],
    "Public transport": ["METRO RAIL", "BMTC"],
    "Parking & tolls": ["FASTAG", "NHAI"],
    "Flights & trains": ["IRCTC", "INDIGO", "AIR INDIA", "AKASA", "SPICEJET"],
    "Hotels": ["OYO", "AIRBNB"],
    "Electricity": ["BESCOM", "TATA POWER", "ADANI ELECTRICITY", "MSEDCL", "TNEB", "ELECTRICITY"],
    "Mobile recharge": ["AIRTEL", "JIO", "BSNL", "VODAFONE IDEA"],
    "Internet & DTH": ["ACT FIBERNET", "TATA PLAY", "HATHWAY"],
    "Shopping": ["AMAZON", "AMZN", "FLIPKART", "MEESHO"],
    "Clothing": ["MYNTRA", "AJIO"],
    "Electronics": ["CROMA", "RELIANCE DIGITAL"],
    "Movies & events": ["BOOKMYSHOW", "PVR", "INOX"],
    "Subscriptions": ["NETFLIX", "SPOTIFY", "HOTSTAR", "JIOHOTSTAR", "PRIME VIDEO", "YOUTUBE"],
    "Medicines": ["PHARMEASY", "NETMEDS", "APOLLO PHARMACY", "TATA 1MG"],
    "Fitness": ["CULTFIT", "CULT FIT"],
    "Insurance": ["LIC", "POLICYBAZAAR"],
    "Salary": ["SALARY"],
    "Interest": ["INTEREST", "INT PD", "SB INT"],
    "Refunds & cashback": ["REFUND", "CASHBACK", "REVERSAL"],
    "SIP & mutual funds": ["MUTUAL FUND", "BSE STAR MF", "GROWW"],
    "Stocks": ["ZERODHA"],
    "Credit card bill": ["CREDIT CARD", "CRED CLUB", "CC PAYMENT", "BILLDESK CC"],
    "ATM withdrawal": ["ATM", "ATW", "NWD", "CASH WITHDRAWAL"],
}

_INSERT = sa.text(
    "INSERT INTO category_rules (pattern, match_type, category_id, learned_from) "
    "SELECT :pattern, 'contains', id, 'seed' FROM categories "
    "WHERE name = :category AND user_id IS NULL"
)


def upgrade() -> None:
    for category, patterns in DEFAULT_RULES.items():
        for pattern in patterns:
            op.execute(_INSERT.bindparams(pattern=pattern, category=category))


def downgrade() -> None:
    op.execute("DELETE FROM category_rules WHERE user_id IS NULL")
