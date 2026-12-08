from pymongo import MongoClient
from pymongo.database import Database

from app.config.settings import get_settings

_client: MongoClient | None = None


def get_mongo_client() -> MongoClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = MongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=3000,
            connectTimeoutMS=3000,
        )
    return _client


def get_database() -> Database:
    settings = get_settings()
    return get_mongo_client()[settings.mongodb_database]


def check_database_connection() -> None:
    get_database().command("ping")


def ensure_indexes() -> None:
    database = get_database()
    database.users.create_index("email", unique=True, name="user_email_unique")
    database.refresh_tokens.create_index(
        "expires_at", expireAfterSeconds=0, name="refresh_expiry_ttl"
    )
    database.email_tokens.create_index(
        "expires_at", expireAfterSeconds=0, name="email_token_expiry_ttl"
    )
    database.transactions.create_index(
        [("user_id", 1), ("occurred_at", -1)], name="transactions_by_user_date"
    )
    database.transactions.create_index(
        [("user_id", 1), ("trip_id", 1), ("occurred_at", -1)],
        name="transactions_by_user_trip_date",
    )
    database.transactions.create_index(
        [("user_id", 1), ("receipt_id", 1)],
        unique=True,
        partialFilterExpression={"receipt_id": {"$type": "objectId"}},
        name="transaction_receipt_unique",
    )
    database.categories.create_index(
        [("user_id", 1), ("kind", 1), ("name", 1)],
        unique=True,
        name="categories_by_user_kind_name_unique",
    )
    database.budgets.create_index(
        [("user_id", 1), ("month", 1)], name="budgets_by_user_month"
    )
    database.savings_goals.create_index(
        [("user_id", 1), ("status", 1)], name="goals_by_user_status"
    )
    database.trips.create_index(
        [("user_id", 1), ("start_date", 1)], name="trips_by_user_start"
    )
    database.notifications.create_index(
        [("user_id", 1), ("read_at", 1), ("created_at", -1)],
        name="notifications_by_user_unread_date",
    )
    database.user_settings.create_index("user_id", unique=True, name="settings_by_user_unique")
    database.receipts.create_index(
        [("user_id", 1), ("content_hash", 1)],
        unique=True,
        name="receipts_by_user_hash_unique",
    )
    database.savings_contributions.create_index(
        [("user_id", 1), ("goal_id", 1), ("created_at", -1)],
        name="contributions_by_user_goal_date",
    )
    database.itineraries.create_index(
        [("user_id", 1), ("trip_id", 1), ("version", -1)],
        name="itineraries_by_user_trip_version",
    )


def close_mongo_client() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
