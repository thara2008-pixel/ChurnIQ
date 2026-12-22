import os, urllib.request
import joblib, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "data", "telco.csv")
MODEL = os.path.join(HERE, "model.joblib")
URL = "https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv"
YN, NET = ["No", "Yes"], ["No", "Yes", "No internet service"]
CATS = {"gender": ["Female", "Male"], "SeniorCitizen": YN, "Partner": YN, "Dependents": YN,
    "PhoneService": YN, "MultipleLines": ["No", "Yes", "No phone service"],
    "InternetService": ["DSL", "Fiber optic", "No"], "OnlineSecurity": NET, "OnlineBackup": NET,
    "DeviceProtection": NET, "TechSupport": NET, "StreamingTV": NET, "StreamingMovies": NET,
    "Contract": ["Month-to-month", "One year", "Two year"], "PaperlessBilling": YN,
    "PaymentMethod": ["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"]}
NUMS = {"tenure": (0, 120), "MonthlyCharges": (0, 1000), "TotalCharges": (0, 100000)}

def load_data():
    if not os.path.exists(CSV):
        os.makedirs(os.path.dirname(CSV), exist_ok=True)
        urllib.request.urlretrieve(URL, CSV)
    df = pd.read_csv(CSV)
    df["SeniorCitizen"] = df.SeniorCitizen.map({0: "No", 1: "Yes"})
    # blank TotalCharges = brand-new customers (tenure 0)
    df["TotalCharges"] = pd.to_numeric(df.TotalCharges, errors="coerce").fillna(0)
    return df

def train():
    df = load_data()
    X, y = df[[*CATS, *NUMS]], (df.Churn == "Yes").astype(int)
    a, b, c, d = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
    model = Pipeline([("prep", ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), list(CATS)),
        ("num", StandardScaler(), list(NUMS))])), ("clf", LogisticRegression(max_iter=2000))])
    model.fit(a, c)
    p, prob = model.predict(b), model.predict_proba(b)[:, 1]
    metrics = {"accuracy": accuracy_score(d, p), "baseline_accuracy": float(1 - d.mean()),
        "precision": precision_score(d, p), "recall": recall_score(d, p),
        "f1": f1_score(d, p), "roc_auc": roc_auc_score(d, prob), "test_rows": len(d)}
    metrics = {k: round(float(v), 3) for k, v in metrics.items()}
    joblib.dump({"model": model, "metrics": metrics}, MODEL)
    return metrics

if __name__ == "__main__":
    print(train())
