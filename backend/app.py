import csv, io, json, os, re
from functools import wraps
import anthropic, joblib, pandas as pd
from dotenv import load_dotenv
from flask import Flask, Response, g, jsonify, request
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import (Column, Float, Integer, MetaData, String, Table, Text, create_engine, func, select)
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
import ml

load_dotenv(os.path.join(ml.HERE, ".env"))
meta = MetaData()
users = Table("users", meta, Column("id", Integer, primary_key=True),
    Column("email", String(200), unique=True, nullable=False), Column("password", String(300), nullable=False))
customers = Table("customers", meta, Column("id", Integer, primary_key=True),
    Column("code", String(40), unique=True, nullable=False), Column("contract", String(30), index=True),
    Column("tenure", Integer), Column("monthly", Float), Column("churn", String(3), index=True),
    Column("probability", Float), Column("features", Text, nullable=False))

class Bad(Exception):
    def __init__(self, msg, status=400):
        self.msg, self.status = msg, status

def validate(body):
    if not isinstance(body, dict):
        raise Bad("A JSON object is required")
    out = {}
    for k, allowed in ml.CATS.items():
        if body.get(k) not in allowed:
            raise Bad(f"{k} must be one of: {', '.join(allowed)}")
        out[k] = body[k]
    for k, (lo, hi) in ml.NUMS.items():
        try:
            v = float(body.get(k))
        except (TypeError, ValueError):
            raise Bad(f"{k} must be a number")
        if not lo <= v <= hi:
            raise Bad(f"{k} must be between {lo} and {hi}")
        out[k] = int(v) if k == "tenure" else v
    return out

def create_app(url=None, secret=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    secret = secret or os.getenv("SECRET_KEY", "")
    if len(secret) < 16 or secret.startswith("replace"):
        raise RuntimeError("Set SECRET_KEY (16+ characters) in backend/.env")
    signer = URLSafeTimedSerializer(secret)
    url = url or os.getenv("DATABASE_URL", "sqlite:///churniq.db")
    if url.startswith("sqlite:///") and not os.path.isabs(url[10:]):
        url = "sqlite:///" + os.path.join(ml.HERE, url[10:])
    db = create_engine(url)
    meta.create_all(db)
    if not os.path.exists(ml.MODEL):
        ml.train()
    bundle = joblib.load(ml.MODEL)

    def predict(f):
        return round(float(bundle["model"].predict_proba(pd.DataFrame([f]))[0, 1]), 4)

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise Bad("A JSON object is required")
        return data

    def auth(fn):
        @wraps(fn)
        def inner(*a, **kw):
            try:
                g.uid = signer.loads(request.headers.get("Authorization", "").removeprefix("Bearer "), max_age=28800)
            except BadData:
                raise Bad("Please sign in", 401)
            return fn(*a, **kw)
        return inner

    @app.errorhandler(Bad)
    def bad(e):
        return jsonify(error=e.msg), e.status

    @app.errorhandler(IntegrityError)
    def duplicate(e):
        return jsonify(error="That record already exists"), 409

    def credentials():
        d = body()
        email, pw = str(d.get("email", "")).strip().lower(), str(d.get("password", ""))
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not 8 <= len(pw) <= 128:
            raise Bad("Enter a valid email and a password of 8 to 128 characters")
        return email, pw

    @app.post("/api/register")
    def register():
        email, pw = credentials()
        with db.begin() as c:
            # one admin account; later sign-ups are closed so strangers cannot read customer data
            if c.scalar(select(func.count()).select_from(users)):
                raise Bad("Registration is closed. Sign in instead.", 403)
            uid = c.execute(users.insert().values(email=email, password=generate_password_hash(pw))).inserted_primary_key[0]
        return jsonify(token=signer.dumps(uid)), 201

    @app.post("/api/login")
    def login():
        email, pw = credentials()
        with db.connect() as c:
            u = c.execute(select(users).where(users.c.email == email)).first()
        if not u or not check_password_hash(u.password, pw):
            raise Bad("Wrong email or password", 401)
        return jsonify(token=signer.dumps(u.id))

    @app.get("/api/schema")
    @auth
    def schema():
        return jsonify(cats=ml.CATS, nums=ml.NUMS, metrics=bundle["metrics"])

    def as_dict(r):
        return {"id": r.id, "code": r.code, "churn": r.churn, "probability": r.probability, **json.loads(r.features)}

    def values(d):
        code, churn = str(d.get("code", "")).strip(), d.get("churn") or None
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", code):
            raise Bad("Customer ID: use letters, numbers, - or _")
        if churn not in (None, "Yes", "No"):
            raise Bad("churn must be Yes, No or empty")
        f = validate(d)
        return dict(code=code, churn=churn, contract=f["Contract"], tenure=f["tenure"],
            monthly=f["MonthlyCharges"], probability=predict(f), features=json.dumps(f))

    def query():
        a, q = request.args, select(customers)
        if a.get("search"):
            q = q.where(customers.c.code.contains(a["search"], autoescape=True))
        for k in ("contract", "churn"):
            if a.get(k):
                q = q.where(customers.c[k] == a[k])
        sort = a.get("sort", "probability")
        if sort not in ("code", "tenure", "monthly", "probability"):
            raise Bad("Invalid sort")
        col = customers.c[sort]
        return q.order_by(col.asc() if a.get("order") == "asc" else col.desc(), customers.c.id)

    @app.route("/api/customers", methods=["GET", "POST"])
    @auth
    def collection():
        if request.method == "POST":
            v = values(body())
            with db.begin() as c:
                new = c.execute(customers.insert().values(**v)).inserted_primary_key[0]
            return jsonify(id=new, probability=v["probability"]), 201
        page = max(request.args.get("page", 1, type=int), 1)
        q = query()
        with db.connect() as c:
            total = c.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
            rows = c.execute(q.limit(20).offset((page - 1) * 20)).all()
        return jsonify(items=[as_dict(r) for r in rows], total=total, page=page)

    @app.route("/api/customers/<int:cid>", methods=["PUT", "DELETE"])
    @auth
    def item(cid):
        stmt = (customers.delete() if request.method == "DELETE" else customers.update().values(**values(body()))).where(customers.c.id == cid)
        with db.begin() as c:
            if not c.execute(stmt).rowcount:
                raise Bad("Customer not found", 404)
        return jsonify(ok=True)

    @app.post("/api/predict")
    @auth
    def predict_route():
        return jsonify(probability=predict(validate(body())))

    @app.get("/api/stats")
    @auth
    def stats():
        t = customers.c
        with db.connect() as c:
            total, risk, avg, revenue = c.execute(select(func.count(), func.count().filter(t.probability >= .5),
                func.avg(t.probability), func.sum(t.monthly).filter(t.probability >= .5))).one()
            labelled = c.scalar(select(func.count()).select_from(customers).where(t.churn.is_not(None)))
            churned = c.scalar(select(func.count()).select_from(customers).where(t.churn == "Yes"))
            groups = c.execute(select(t.contract, func.count(), func.avg(t.probability)).group_by(t.contract)).all()
        return jsonify(total=total, high_risk=risk, average=avg or 0, revenue_at_risk=revenue or 0,
            churn_rate=churned / labelled if labelled else None, labelled=labelled, churned=churned,
            by_contract=[{"name": n, "count": k, "risk": r} for n, k, r in groups])

    @app.post("/api/insights")
    @auth
    def insights():
        f = validate(body())
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise Bad("AI insights are off. Add ANTHROPIC_API_KEY to backend/.env and restart.", 503)
        prompt = (f"A churn model estimates {predict(f):.0%} churn probability for this telecom customer:\n{json.dumps(f)}\n"
            "In plain text under 200 words: explain likely risk factors (associations, not proven causes), "
            "then give 3 retention actions. Do not promise outcomes or invent facts.")
        try:
            msg = anthropic.Anthropic(api_key=key, timeout=30).messages.create(
                model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-6"), max_tokens=2000,
                messages=[{"role": "user", "content": prompt}])
        except anthropic.APIError as e:
            app.logger.warning("Claude request failed: %s", type(e).__name__)
            raise Bad("Claude is unavailable right now. Check the key and model, then retry.", 502)
        text = "".join(b.text for b in msg.content if b.type == "text")
        if not text:
            raise Bad("Claude returned no text. Please retry.", 502)
        return jsonify(text=text)

    @app.get("/api/report.csv")
    @auth
    def report():
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["customer_id", "contract", "tenure", "monthly_charges", "recorded_churn", "churn_probability"])
        with db.connect() as c:
            for r in c.execute(query()):
                w.writerow([r.code, r.contract, r.tenure, r.monthly, r.churn, r.probability])
        return Response(out.getvalue(), mimetype="text/csv")

    @app.cli.command("import-data")
    def import_data():
        df = ml.load_data()
        feats = df[[*ml.CATS, *ml.NUMS]]
        probs = bundle["model"].predict_proba(feats)[:, 1]
        with db.begin() as c:
            seen = set(c.scalars(select(customers.c.code)))
            rows = [dict(code=code, churn=ch, contract=f["Contract"], tenure=f["tenure"], monthly=f["MonthlyCharges"],
                probability=round(float(p), 4), features=json.dumps(f))
                for code, ch, f, p in zip(df.customerID, df.Churn, feats.to_dict("records"), probs) if code not in seen]
            if rows:
                c.execute(customers.insert(), rows)
        print(f"Imported {len(rows)} customers")

    return app
