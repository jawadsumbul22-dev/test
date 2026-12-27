"""Generate reproducible forecast evidence in an isolated in-memory database."""
import json
from pathlib import Path
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.database import Base
from app.models import ForecastEvaluation
from app.seed import seed_database
from app.services.forecasting import run_forecasts
from sqlalchemy import select
engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
with Session(engine) as db:
    seed_database(db)
    forecasts, recommendations = run_forecasts(db, 7)
    evaluation = db.scalar(select(ForecastEvaluation).order_by(ForecastEvaluation.created_at.desc()))
    result = dict(generated_at=datetime.now(timezone.utc).isoformat(), source="Isolated deterministic synthetic seed; not live business accuracy", forecast_rows=len(forecasts), recommendations=len(recommendations), **json.loads(evaluation.details))
    Path("/reports/forecast-evaluation.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(dict(forecast_rows=len(forecasts), recommendations=len(recommendations), series=len(result["series"]))))
