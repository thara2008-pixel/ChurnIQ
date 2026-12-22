# ChurnIQ UI upgrade notes

This upgrade keeps the existing Flask API and database contract while replacing the basic frontend with a more complete SaaS-style experience.

## Frontend changes

- Added a branded landing page and sign-in / first-admin registration screen.
- Added a responsive workspace shell with sidebar navigation and status indicators.
- Redesigned the overview with live KPI cards, contract-risk bars, recorded churn snapshot, and a prediction call-to-action.
- Redesigned customer management with search, contract/outcome filters, sorting, pagination, risk badges, edit/delete actions, and CSV export.
- Redesigned the customer form with separate model prediction and Claude insight results.
- Added a dedicated Claude AI insights page using the existing `/api/customers` and `/api/insights` endpoints.
- Added a reports page with CSV export and metric explanations.
- Added responsive layouts, reduced-motion support, keyboard focus states, and a consistent visual system.

## Backend change

- Extended `/api/stats` to include `labelled` and `churned` counts so the dashboard can distinguish recorded churn outcomes from model estimates.

## Preserved functionality

- Flask REST API and Vite `/api` proxy.
- First-admin registration and password hashing.
- Signed bearer tokens.
- SQLite customer persistence and CRUD endpoints.
- Existing scikit-learn preprocessing and prediction pipeline.
- Claude API call remains server-side; the customer ID is not included in the prompt.
- CSV report endpoint.

## Verification status

- Python source files passed `py_compile` syntax checks.
- Backend pytest could not run in this build environment because the Python dependency `anthropic` is not installed.
- Frontend production build could not be completed because npm dependency installation timed out in this environment. Run `npm install` followed by `npm run build` on your Windows machine as documented in `README.md`.
