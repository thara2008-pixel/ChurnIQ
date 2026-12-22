# ChurnIQ — Customer Retention Intelligence

ChurnIQ is a local full-stack customer churn analysis application. It combines a trained scikit-learn model, a Flask API, a SQLite database, a React dashboard, and optional Claude-powered explanations.

## What's included

- **Workspace access:** first-run administrator registration and sign-in.
- **Customer directory:** create, edit, search, filter, sort, paginate, and delete customer records.
- **Churn prediction:** model-estimated churn probability using the trained preprocessing + classification pipeline.
- **Claude insights:** optional plain-language explanations and retention suggestions. The customer ID is not sent; the customer's model attributes are sent to Anthropic.
- **Dashboard:** live database counts, average predicted risk, revenue-at-risk estimate, contract risk breakdown, and recorded churn rate.
- **CSV export:** download customer records and model-estimated probabilities.
- **Responsive UI:** landing page, navigation, dashboard, forms, and reports adapt to smaller screens.

> **Important:** A churn probability is a statistical estimate, not a certainty or a statement about an individual customer's intentions. Claude's recommendations are decision support and should be reviewed by a person. Do not use this demo as the sole basis for consequential decisions about customers.

## Requirements

- Windows 10/11
- Python 3.12 or newer
- Node.js 20 or newer (npm included)
- Internet access for the first dataset download and dependency installation
- An Anthropic API key only if you want to use Claude insights

## 1. Configure the backend (PowerShell)

Open VS Code in the `churniq` folder, then open a terminal:

```powershell
cd backend
py -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Open `backend/.env` and set a long random `SECRET_KEY`. To enable Claude, add your own Anthropic API key to `ANTHROPIC_API_KEY`. Keep this file private; never put the key in React, commit it to Git, or share it in screenshots.

Example configuration:

```dotenv
SECRET_KEY=replace-this-with-a-long-random-secret-value
ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-sonnet-5-6
DATABASE_URL=sqlite:///churniq.db
```

The Claude model can be changed through `CLAUDE_MODEL` if your Anthropic account uses a different available model. Claude insights remain disabled when `ANTHROPIC_API_KEY` is empty.

## 2. Train the churn model

From the `backend` directory:

```powershell
.venv\Scripts\python ml.py
```

The training script downloads the IBM Telco Customer Churn CSV into `backend/data/`, preprocesses categorical and numeric columns, trains a logistic-regression pipeline, evaluates it on a held-out test split, and saves `backend/model.joblib`.

The script prints accuracy, baseline accuracy, precision, recall, F1, ROC AUC, and test-set row count. Review all metrics rather than relying on accuracy alone.

## 3. Initialize the database and import sample customer records

Still in `backend`:

```powershell
.venv\Scripts\python -m flask --app app import-data
```

This creates the SQLite database if needed and imports the dataset records that are not already present. The initial import can take a little time.

## 4. Start the backend

Still in `backend`:

```powershell
.venv\Scripts\python -m flask --app app run
```

Keep this terminal open. Flask runs at `http://127.0.0.1:5000`.

## 5. Start the frontend

Open a **second** VS Code terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (usually `http://localhost:5173`). Vite proxies `/api` requests to Flask at `127.0.0.1:5000`.

## 6. First sign-in

On the ChurnIQ landing page, choose **Sign in**, then **Create account** to register the first administrator. Registration automatically closes after the first account is created. Use that account to sign in on later visits.

## 7. Use the application

1. Open **Customers** to search, filter, edit, or delete imported customer records.
2. Choose **Add customer** or **Churn prediction** to enter a customer profile.
3. Select **Predict churn** to call the local scikit-learn model.
4. Select **Ask Claude** to request an explanation and suggested retention actions (requires a valid API key and available model).
5. Open **AI insights** to choose a customer from the highest-risk first page and request an explanation.
6. Open **Reports** or **Customers → Export** to download a CSV.

## Tests and verification

From the project root, use separate terminals or run these commands in sequence:

```powershell
cd backend
.venv\Scripts\python -m pytest
cd ..\frontend
npm run build
```

The frontend build checks JSX compilation and bundles the React application. The backend tests exercise the Flask API. For a full local smoke test, start both servers, sign in, open the dashboard, create a test customer, predict its risk, and export a report.

## Project structure

```text
churniq/
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── style.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app.py
│   ├── ml.py
│   ├── test_app.py
│   ├── requirements.txt
│   └── .env.example
├── .gitignore
└── README.md
```

Generated runtime files (`backend/data/`, `backend/model.joblib`, `backend/churniq.db`, virtual environments, and `node_modules`) are created locally and are intentionally not included in the source ZIP.

## Notes and limitations

- This is a local development application, not a production deployment. Before public deployment, add HTTPS, rate limiting, CSRF protections where applicable, secure cookie/session policy, database migrations, backups, monitoring, and a production WSGI server.
- The first administrator registration is intentionally open only while the users table is empty. Keep the local application private while creating the first account.
- Imported customer predictions are calculated using the trained model; the model's evaluation metrics come from a held-out split. Since the imported dataset overlaps the model's training data, dashboard risk scores for imported rows are not an independent test evaluation.
- The revenue-at-risk figure is the sum of monthly charges for records whose estimated churn probability is at least 50%. It is a prioritization estimate, not a forecast of certain lost revenue.
- The current app uses SQLite by default. `DATABASE_URL` can be changed for another SQLAlchemy-supported database, but alternate database deployment has not been verified here.
