# MongoDB schema foundation

Database: `travelwallet_ai`. Store monetary values as `Decimal128`, timestamps as UTC BSON dates, and references as `ObjectId`. Add `created_at` and `updated_at` to mutable documents. Every private document is scoped to its owning `user_id`; application queries must always enforce that scope. These are initial document contracts, not initialized collections.

## `users`

- `_id: ObjectId`
- `email: string` (normalized, unique)
- `name: string`
- `password_hash: string` (never store raw passwords)
- `base_currency: string` (ISO 4217, e.g. `SGD`)
- `created_at`, `updated_at: UTC datetime`
- Indexes: unique `{ email: 1 }`

## `transactions`

- `_id`, `user_id: ObjectId`
- `kind: string` (`income` or `expense`)
- `amount: Decimal128` (positive magnitude)
- `currency: string`, `base_amount: Decimal128`, `base_currency: string`
- `exchange_rate: Decimal128`
- `category: string`, `trip_id: ObjectId | null`
- `description: string`, `occurred_at: UTC datetime`
- `payment_method: string | null`, `receipt_id: ObjectId | null`
- `created_at`, `updated_at: UTC datetime`
- Indexes: `{ user_id: 1, occurred_at: -1 }`, `{ user_id: 1, trip_id: 1, occurred_at: -1 }`
- This is the single source of truth for personal and trip expense transactions; a trip expense is not duplicated as a second personal transaction.

## `categories`

- `_id`, `user_id: ObjectId`
- `name: string`, `kind: string` (`income` or `expense`)
- `is_default: boolean`, `created_at`, `updated_at: UTC datetime`
- Indexes: unique `{ user_id: 1, kind: 1, name: 1 }`

## `budgets`

- `_id`, `user_id: ObjectId`
- `name: string`
- `month: string` (`YYYY-MM`), `limit_amount: Decimal128`, `currency: string`
- `category: string | null`, `created_at`, `updated_at: UTC datetime`
- Indexes: `{ user_id: 1, month: 1 }`

## `savings_goals`

- `_id`, `user_id: ObjectId`
- `name: string`, `target_amount: Decimal128`
- `currency: string`, `target_date: UTC datetime | null`, `priority: string`
- `status: string`, `created_at`, `updated_at: UTC datetime`
- Indexes: `{ user_id: 1, status: 1 }`
- Saved amounts are calculated from the `savings_contributions` ledger; contributions are allocations, not ordinary expense transactions.

## `trips`

- `_id`, `user_id: ObjectId`
- `name: string`, `destination: string`, `departure_location: string`
- `start_date: UTC datetime`, `end_date: UTC datetime`, `travelers: int`
- `currency: string`, `planned_budget: Decimal128`, `exchange_rate: Decimal128`
- `budget_base_amount: Decimal128`, `base_currency: string`, `status: string`
- `created_at`, `updated_at: UTC datetime`
- Indexes: `{ user_id: 1, start_date: 1 }`, `{ user_id: 1, status: 1 }`

## `itineraries`

- `_id`, `user_id: ObjectId`, `trip_id: ObjectId`
- `version: int`, `content: object` (validated structured itinerary)
- `generated_by: string`, `created_at`, `updated_at: UTC datetime`
- Indexes: `{ user_id: 1, trip_id: 1, version: -1 }`
- Treat AI estimates as estimates and never represent them as live availability or confirmed prices.

## `receipts`

- `_id`, `user_id: ObjectId`, `transaction_id: ObjectId | null`
- `file_id: ObjectId` (private GridFS bucket reference; not a public URL)
- `merchant: string | null`, `receipt_date: UTC datetime | null`
- `extracted_data: object`, `review_status: string` (`pending`, `confirmed`, `rejected`)
- `content_hash: string`, `created_at`, `updated_at: UTC datetime`
- Indexes: `{ user_id: 1, content_hash: 1 }`, `{ user_id: 1, created_at: -1 }`
- OCR output requires user review before creating a transaction.

## `notifications`

- `_id`, `user_id: ObjectId`
- `type: string`, `title: string`, `message: string`
- `read_at: UTC datetime | null`, `created_at: UTC datetime`
- Indexes: `{ user_id: 1, read_at: 1, created_at: -1 }`

## Ownership and validation

## Additional service collections

- `savings_contributions`: owner and goal references, `amount: Decimal128`, note, and creation time. Indexed by owner, goal, and date.
- `refresh_tokens`: hashed session token and expiry; expiry is cleaned up by a TTL index.
- `email_tokens`: one-time token hash, purpose, owner, and expiry; expiry is cleaned up by a TTL index.
- `user_settings`: one document per owner for display currency, theme, and notification preferences.

All document IDs and foreign references must be validated and fetched within the authenticated user's scope before reads or writes. Indexes are created by backend startup; MongoDB availability is reported independently by the database health endpoint. This does not constitute a schema migration or database validator rollout.
