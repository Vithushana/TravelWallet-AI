# TravelWallet AI project status

Status definitions: **Completed and verified**, **Implemented but not verified**, **In progress**, **Pending**, **Failed**, and **Blocked by configuration**.

The existing React dashboard and visual system remain in place. Browser testing used a separate MongoDB database (`travelwallet_e2e_20261208_1912`) and local Mailpit; both temporary test stores were removed after verification. The real `travelwallet_ai` database and its records were not used for test mutations.

## Feature status

| Area | Status | Evidence / remaining work |
|---|---|---|
| Existing dashboard design and responsive navigation | **Completed and verified** | Main routes opened in the browser. Mobile navigation worked at 390 px with no horizontal overflow; earlier checks also covered tablet and desktop widths. |
| Frontend production build | **Completed and verified** | `npm.cmd run build` succeeds. Current output includes a non-blocking ~785 KB minified bundle advisory. |
| Frontend lint | **Completed and verified** | `npm.cmd run lint` exits successfully; an existing Fast Refresh warning remains in `AuthContext.tsx`. |
| FastAPI, CORS, Swagger and dependency health | **Completed and verified** | Default API and database-health requests returned HTTP 200 from the browser; backend tests pass and `pip check` is clean. |
| MongoDB connectivity and isolated persistence | **Completed and verified** | Default `/api/v1/health/database` returned connected for `travelwallet_ai`; prior isolated E2E data persisted across reloads and sessions before cleanup. |
| Provided account login without email verification | **Implemented but not verified** | Source no longer gates login or refresh on the legacy field. The account password was not supplied, so its real login was not tested. The live API still needs a restart to load the change. |
| Email verification and password-reset email | **Implemented but not verified live** | Email verification UI and endpoints were removed; tests cover password reset. The live API is still serving its previous version, and real SMTP remains unconfigured. |
| Authentication, logout and protected routes | **Implemented but not verified live** | Backend tests cover immediate registration/login, legacy unverified-account login and refresh, password reset, logout, invalid credentials, duplicate email, and protected routes. The browser route redirects `/verify-email` to login, but the API needs a restart to load the new behavior. |
| User data isolation | **Completed and verified** | A second verified test account showed zero transactions and zero dashboard balances; the first account's records remained present on its next login. |
| Transactions and dashboard calculations | **Completed and verified** | Browser tests created income/expense, changed and deleted transactions, and verified dashboard totals and category spending against persisted records. |
| Categories | **Implemented but not verified** | Default and custom category listing/creation are available. Full category edit/delete controls are not exposed. |
| Budgets | **Completed and verified** | Browser-created a category budget, edited its limit, and verified recalculated utilization and remaining amount. Budget deletion was not tested in this run. |
| Savings goals and contributions | **Implemented but not verified** | Browser-created a goal and recorded a contribution. Goal editing is not exposed; a post-refresh goal-specific assertion remains outstanding. |
| Trips and linked travel expenses | **Completed and verified** | Browser-created a trip and expense, verified remaining budget, and found exactly one matching entry in transaction history. Trip editing, checklist management, and group settlement remain incomplete. |
| Currency and theme settings | **Completed and verified** | Preference changes persisted after reload. A theme synchronization issue between Settings and the dashboard toggle was fixed and retested. Currency selection is a preference; amounts are not converted without exchange rates. |
| Profile | **Completed and verified** | Updated name was reflected in the sidebar and remained after reload. |
| Reports and exports | **Implemented and verified** | Annual report values matched the test transactions. CSV and PDF export requests returned HTTP 200 with the expected content types; the browser harness did not expose a saved-file confirmation. |
| Notifications | **Implemented but not verified** | Notifications page and mark-all-read action are present; the test account had no notifications. Automatic notification generation and per-item read behavior were not verified. |
| Gemini travel planner and assistant | **Blocked by configuration** | Both pages correctly returned a clear 503 message because `GEMINI_API_KEY` is not configured. Successful provider generation was not tested. |
| Receipt scanner/OCR | **Blocked by configuration** | Upload correctly returned a clear 503 because PaddleOCR is not installed. No OCR extraction was claimed. |
| Recurring transactions, group expense settlement, trip checklists and full currency conversion | **Pending** | These workflows are not complete; they are not represented as working features. |

## Latest verification

- Frontend build: passed.
- Frontend lint: passed with the existing Fast Refresh advisory.
- Backend tests: 14 passed.
- Backend `pip check`: passed.
- Live isolated MongoDB health: connected.
- Browser route check: all sidebar pages, notification navigation, trip creation/detail, and login/register/reset paths opened; the legacy verification URL redirects to login.
- Live API check: port 8000 is still serving the previous OpenAPI routes; restart the backend before trying login against the updated verification behavior.
- Historical E2E account journey: registration, SMTP-to-Mailpit verification, login, finance/trip actions, settings/profile updates, password reset, logout, and login after reset passed before email verification was removed.
- Authentication incident follow-up: the provided account exists and retains its original password hash and unverified marker. Verification is no longer required; the user must enter their password directly to test login. No account or financial record was changed.
- Authorization isolation: unauthenticated dashboard redirected to login; second user saw no first-user financial records.
- AI and OCR: clear missing-configuration responses verified, not successful feature runs.

See [TEST_REPORT.md](TEST_REPORT.md) for detailed expected/actual outcomes, fixes, and outstanding configuration.

## Local startup

Start the backend from the project root:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend from the project root in another PowerShell window:

```powershell
npm.cmd run dev
```

Configuration and optional integrations are documented in [README.md](README.md).
