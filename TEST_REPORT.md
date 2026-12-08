# TravelWallet AI E2E Test Report

**Run date:** 2026-12-08
**Test setup:** Existing React app on an isolated Vite port (`127.0.0.1:5174`), isolated FastAPI backend (`127.0.0.1:8001`), MongoDB database `travelwallet_e2e_20261208_1912`, and local Mailpit SMTP/inbox (`127.0.0.1:1025` / `127.0.0.1:8025`). The production/default `travelwallet_ai` database and existing user records were not used for test mutations. The isolated test database and temporary Mailpit store were removed after testing; the real database remained present and MongoDB ping succeeded.

## Email-verification removal

- **Requested behavior:** Remove email verification as a requirement while retaining email-based password reset.
- **Changes:** Registration no longer generates verification tokens or sends verification email. Login and refresh no longer check the legacy `email_verified` field. Verification/resend API endpoints and the verification form were removed; old `/verify-email` browser links redirect to `/login`. Existing database records and their legacy verification markers were not modified.
- **Verification:** Backend suite passed (14 tests), including immediate registration/login, a legacy unverified account logging in and refreshing, and a password-reset email flow using the test outbox. Frontend lint/build passed. The open browser redirected from the old verification URL to the login page.
- **Live API caveat:** The latest logs still show registration attempting SMTP and login returning HTTP 403; port 8000 also advertises the previous verification endpoints. Its backend process has not loaded the updated source. Restart that backend before testing login; the source-level behavior is covered by the passing API tests.
- **Provided account:** Still has its original Argon2id hash; its password was not supplied or tested. The user can enter it directly on the login page. No account or financial records were changed.
- **Email delivery:** Verification email is no longer needed. SMTP is still required for real password-reset delivery; the current project environment does not have an external SMTP provider configured.

## Registered account incident

- **MongoDB record:** The email supplied in the support request exists in `travelwallet_ai`. Its legacy email marker is unverified; an Argon2id password hash exists, and there is no plaintext password field. The account and verification-token documents were left untouched.
- **Original login block:** The old login handler rejected the account because the email marker was unverified. The handler no longer applies that gate. No password was supplied for the account, so its password was not tested or changed.
- **Original email root cause:** The running backend had no SMTP host or sender configured, so verification email could not be delivered. Verification is now removed; SMTP remains relevant only for password-reset links.
- **Frontend/API:** The default UI and API are reachable; browser-origin health and database-health requests returned HTTP 200, and MongoDB reported connected. The login page can accept the user's password directly.
- **Current fix:** Registration no longer requires email verification. New accounts can sign in immediately, and old unverified records are accepted by login and refresh without modifying those records.
- **Real-account retest:** The account password was not provided, so real login could not be tested. The login page is available for the user to enter it privately.
- **Separate-account browser retest:** Registered an isolated test user, observed the unverified-login 403, used the login-page resend link, received the resent message through local Mailpit, verified using that message, logged in to the dashboard, logged out, and logged in again. MongoDB confirmed the test user remained verified with an Argon2id hash and no plaintext password.

## Results

| Feature | Expected behaviour | Actual behaviour | Status |
|---|---|---|---|
| MongoDB connectivity | Backend reports actual database ping result | `/api/v1/health/database` returned `connected: true` for the isolated E2E database | **Passed** |
| Registration and MongoDB user creation | Valid registration creates an account with a secure password hash | Browser registration succeeded; account was verified, logged in, and persisted in MongoDB. Stored hash was confirmed as Argon2id; no plaintext password field was present | **Passed** |
| Email verification requirement | Registration and login do not depend on verification email | Verification generation, endpoints, and UI were removed; existing records are not rewritten | **Passed — removed as requested** |
| Legacy unverified account access | Correct credentials work despite a legacy unverified marker | Backend regression test covered login and refresh; actual account password was not supplied | **Passed in isolated test; real account login not tested** |
| External email delivery | Password-reset messages reach a real recipient | No external SMTP provider or verified sender is configured | **Blocked by configuration** |
| Login and logout | Valid credentials enter the dashboard; logout ends the session | Login displayed the registered user, logout returned to login, and a later login restored the account | **Passed** |
| Invalid credentials and duplicate registration | Invalid password is rejected; duplicate email is rejected | Invalid login returned “Email or password is incorrect.” Duplicate registration returned HTTP 409 with a clear message | **Passed** |
| Forgot/reset password | Reset email link changes password and new password works | Backend regression test verified the reset-link flow with the isolated test outbox; historical browser testing also reached Mailpit | **Passed in tests; real delivery requires SMTP** |
| Protected routes | Unauthenticated users cannot open private pages | Direct navigation to `/dashboard` redirected to login | **Passed** |
| User data isolation | Second user cannot see first user's finance records | A second verified account showed zero transaction rows and zero dashboard balances; first account data remained after switching back | **Passed** |
| Sidebar navigation | Each navigation item opens the matching page | Dashboard, Transactions, Budgets, Savings Goals, My Trips, AI Travel Planner, Receipts, AI Assistant, Reports, Notifications, Settings, Profile, and Help opened. Trip create/detail were also exercised | **Passed** |
| Transaction income selector | New transaction form can select and submit income | Previously the selector was fixed to expense for new records. Added independent form-kind state; browser verified income categories appeared and an income record saved | **Passed after fix** |
| Transaction CRUD and search | Create, edit, delete, filter, and refresh reflect saved records | Created income and expenses, edited the income, deleted an expense, and filtered trip expense by description. Backend results and dashboard were updated | **Passed** |
| Dashboard calculations | Current values match stored transactions | Dashboard showed SGD 5,300 income, SGD 195 expenses, and SGD 5,105 balance/net savings; category totals matched Food SGD 120 and Travel SGD 75 | **Passed** |
| Monthly budget create/edit | Budget usage and remaining amount reflect expenses | Created a Food budget, edited its limit from SGD 200 to SGD 250, and observed SGD 120 used / SGD 130 remaining. The browser had no edit control before this run; an inline edit form was added and verified | **Passed after fix** |
| Savings goal/contribution | Goal creation and contribution update progress | Created a goal and added SGD 75; UI showed SGD 75 saved and 7.5% progress | **Passed; post-refresh goal assertion not run** |
| Trip and linked expenses | Trip budget updates; trip expense appears once in finance history | Created a SGD 600 trip, added one SGD 75 expense, saw SGD 525 remaining, and found exactly one matching transaction row | **Passed after fix** |
| Trip category selection | Offered travel-expense categories are accepted by the account API | Initial static list offered “Accommodation,” which the account API rejected with 422. Replaced static options with the signed-in user's expense categories; retest using “Travel” succeeded | **Passed after fix** |
| Profile update | Updated profile name appears after reload | Updated name appeared in sidebar and remained after reload | **Passed** |
| Currency and theme settings | Preferences persist and theme applies consistently | USD preference and notification setting persisted. Theme save/toggle initially could diverge; synchronized Settings with dashboard state and verified dark theme after save and reload | **Passed after fix** |
| Reports | Report reflects real account data | December 2026 report showed SGD 5,300 income, SGD 195 expenses, and SGD 5,105 net | **Passed** |
| CSV/PDF export | Export endpoints return downloadable report data | CSV endpoint returned HTTP 200 `text/csv`; PDF endpoint returned HTTP 200 `application/pdf`. The browser harness did not provide a saved-file confirmation | **Implemented; file-save confirmation not verified** |
| Notifications | Read actions operate on user notifications | Notifications page opened and empty state rendered; no notifications existed to test per-item read behavior | **Implemented but not verified** |
| AI travel planner / assistant | Configured Gemini service returns generated content | Both forms returned HTTP 503 with “Gemini is not configured. Set GEMINI_API_KEY on the backend.” No success was simulated | **Blocked by configuration** |
| Receipt OCR | Upload produces editable OCR draft before saving | Test upload returned HTTP 503: “PaddleOCR is not installed.” No receipt was saved and no OCR result was claimed | **Blocked by configuration** |
| Mobile layout | Navigation and pages remain usable without horizontal overflow | Mobile menu opened, navigation worked at 390 px, and document width matched viewport width | **Passed** |
| Frontend build | Production bundle compiles | `npm.cmd run build` succeeded; Vite reported a non-blocking ~785 KB chunk advisory | **Passed** |
| Frontend lint | Lint completes successfully | `npm.cmd run lint` succeeded with an existing Fast Refresh warning in `AuthContext.tsx` | **Passed with warning** |
| Backend tests and dependencies | Tests pass and dependencies are consistent | `pytest backend\app\tests -q`: 14 passed. `pip check`: no broken requirements | **Passed** |

## Problems found and fixes applied

1. New transaction forms could not change from expense to income. Added controlled transaction-kind state and verified that income-specific categories and submission work.
2. Trip expense form offered category names not created for the user, causing a 422. The form now loads and offers only the authenticated user's expense categories.
3. Budget API supported updates but the UI did not expose them. Added inline budget editing and verified updated utilization.
4. Settings theme could be saved while the dashboard continued using stale local theme state. Added synchronization between settings, local preference, and the dashboard toggle; verified after reload.
5. AI Travel Planner sidebar addition referenced `MapPin` without importing it in `WorkspacePage.tsx`, causing a runtime error. Added the missing import and retested navigation.
6. Earlier testing also found a naive-vs-aware MongoDB refresh-expiry comparison; normalized stored expiry datetimes to UTC and added a regression test. The browser refresh/login flow passed after the fix.
7. Email verification blocked login when SMTP was unavailable. Removed verification from registration/login and kept password-reset email; regression tests cover legacy unverified-account login and refresh.

## Remaining configuration and work

- To send real password-reset links, configure authenticated SMTP with STARTTLS, a verified sender/domain, and backend-only credentials. Mailpit captures locally but does not send externally.
- The existing account can now sign in without verification; the user must enter their password directly on the login page. The password was not supplied, tested, or changed.
- For AI features, set `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`) in `backend\.env`.
- For receipt OCR, install `backend\requirements-ocr.txt` and ensure PaddleOCR models are available.
- Notifications are currently surfaced from existing records; automatic generation and full notification behavior were not established by this run.
- Recurring transactions, full group-expense settlement, travel checklists, trip editing, savings-goal editing, and automatic multi-currency conversion remain incomplete.
- CSV/PDF HTTP responses succeeded, but browser-level saved-file confirmation was unavailable.
- The test database and test accounts are isolated from `travelwallet_ai`; do not copy test credentials or data into production.
