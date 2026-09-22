"""CPU-only forecasting with fixed-origin holdout and a seasonal-naive baseline."""
import json
from datetime import date, timedelta
from math import ceil, sqrt
import numpy as np
import pandas as pd
from fastapi import HTTPException
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session
from app.models import (ForecastEvaluation, ForecastResult, InventoryBalance, Product,
    ReplenishmentRecommendation, SalesHistory, Warehouse)

FEATURES = ["lag_1", "lag_7", "lag_14", "rolling_7", "day_of_week", "trend"]


def forecast_lock(db):
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(638120)")).all()


def _features(frame):
    result = frame.copy()
    for lag in (1, 7, 14):
        result[f"lag_{lag}"] = result.quantity.shift(lag)
    result["rolling_7"] = result.quantity.shift(1).rolling(7).mean()
    result["day_of_week"] = result.sale_date.dt.dayofweek
    result["trend"] = np.arange(len(result))
    return result.dropna().reset_index(drop=True)


def recursive_predict(model, history, start_date, days):
    values = list(map(float, history))
    predictions = []
    for step in range(days):
        row = dict(lag_1=values[-1], lag_7=values[-7], lag_14=values[-14],
            rolling_7=float(np.mean(values[-7:])), day_of_week=(start_date+timedelta(days=step)).weekday(), trend=len(values))
        predicted = max(0.0, float(model.predict(pd.DataFrame([row], columns=FEATURES))[0]))
        predictions.append(predicted)
        values.append(predicted)
    return np.array(predictions)


def run_forecasts(db: Session, horizon_days=7):
    forecast_lock(db)
    created_forecasts, created_recommendations, evaluations, skipped = [], [], [], []
    products = db.scalars(select(Product).where(Product.active.is_(True))).all()
    warehouses = db.scalars(select(Warehouse)).all()
    for product in products:
        for warehouse in warehouses:
            rows = db.scalars(select(SalesHistory).where(SalesHistory.product_id == product.id,
                SalesHistory.warehouse_id == warehouse.id).order_by(SalesHistory.sale_date)).all()
            label = f"{product.sku} / {warehouse.code}"
            if len(rows) < 35:
                skipped.append({"series": label, "reason": "At least 35 daily observations required"})
                continue
            frame = pd.DataFrame({"sale_date": pd.to_datetime([r.sale_date for r in rows]), "quantity": [r.quantity for r in rows]})
            frame = frame.groupby("sale_date", as_index=True).quantity.sum().asfreq("D", fill_value=0).reset_index()
            last_date = frame.sale_date.iloc[-1].date()
            stale_days = max(0, (date.today()-last_date).days)
            if stale_days > 90 or last_date > date.today():
                skipped.append({"series": label, "reason": "History must end within the last 90 days and not in the future"})
                continue
            cut = max(28, int(len(frame)*0.8))
            training, holdout = frame.iloc[:cut], frame.iloc[cut:]
            prepared = _features(training)
            model = RandomForestRegressor(n_estimators=80, max_depth=6, random_state=42, n_jobs=1)
            model.fit(prepared[FEATURES], prepared.quantity)
            predictions = recursive_predict(model, training.quantity, holdout.sale_date.iloc[0].date(), len(holdout))
            actual = holdout.quantity.to_numpy()
            baseline = np.resize(training.quantity.to_numpy()[-7:], len(holdout))
            mae = float(mean_absolute_error(actual, predictions))
            rmse = float(sqrt(mean_squared_error(actual, predictions)))
            baseline_mae = float(mean_absolute_error(actual, baseline))
            width = float(np.quantile(np.abs(actual-predictions), 0.95))
            residual_scale = max(rmse, 1.0)
            selected = "RandomForest" if mae <= baseline_mae else "Seasonal naive"
            evaluations.append(dict(product_id=product.id, warehouse_id=warehouse.id, series=label,
                observations=len(frame), training_days=len(training), test_days=len(holdout),
                train_end=training.sale_date.iloc[-1].date().isoformat(), test_start=holdout.sale_date.iloc[0].date().isoformat(),
                test_end=last_date.isoformat(), stale_days=stale_days, mae=round(mae, 3), rmse=round(rmse, 3),
                baseline_mae=round(baseline_mae, 3), selected_model=selected, approximate_error_width=round(width, 3),
                holdout=[dict(date=d.date().isoformat(), actual=int(a), model=round(float(p), 2), baseline=int(b))
                    for d, a, p, b in zip(holdout.sale_date, actual, predictions, baseline)]))
            prepared = _features(frame)
            model.fit(prepared[FEATURES], prepared.quantity)
            if selected == "RandomForest":
                future = recursive_predict(model, frame.quantity, last_date+timedelta(days=1), stale_days+horizon_days)[stale_days:]
            else:
                future = np.resize(frame.quantity.to_numpy()[-7:], stale_days+horizon_days)[stale_days:]
                width = float(np.quantile(np.abs(actual-baseline), 0.95))
                residual_scale = max(float(sqrt(mean_squared_error(actual, baseline))), 1.0)
            selected_mae = mae if selected == "RandomForest" else baseline_mae
            selected_rmse = rmse if selected == "RandomForest" else float(sqrt(mean_squared_error(actual, baseline)))
            for step, predicted in enumerate(future, 1):
                uncertainty = width * sqrt(1+(stale_days+step-1)/7)
                created_forecasts.append(ForecastResult(product_id=product.id, warehouse_id=warehouse.id,
                    forecast_date=date.today()+timedelta(days=step), predicted_demand=round(float(predicted), 2),
                    lower_bound=round(max(0.0, float(predicted)-uncertainty), 2),
                    upper_bound=round(float(predicted)+uncertainty, 2), model_name=selected,
                    mae=round(selected_mae, 3), rmse=round(selected_rmse, 3)))
            balance = db.scalar(select(InventoryBalance).where(InventoryBalance.product_id == product.id, InventoryBalance.warehouse_id == warehouse.id))
            available = balance.available if balance else 0
            total = float(sum(future))
            safety = ceil(residual_scale * 1.65 * sqrt(horizon_days))
            recommended = max(0, ceil(total+safety-available))
            risk = "high" if available < total*0.65 else "medium" if recommended else "low"
            created_recommendations.append(ReplenishmentRecommendation(product_id=product.id, warehouse_id=warehouse.id,
                forecast_horizon_days=horizon_days, predicted_demand=round(total, 2), available_stock=available,
                recommended_quantity=recommended, risk_level=risk,
                rationale=f"{selected}: demand + {safety} safety units - {available} available. History {stale_days} days old. Human review required."))
    if not created_forecasts:
        raise HTTPException(422, "No eligible series. Import at least 35 daily observations ending within the last 90 days.")
    db.execute(delete(ForecastResult))
    db.execute(delete(ReplenishmentRecommendation))
    db.add_all(created_forecasts + created_recommendations)
    db.add(ForecastEvaluation(horizon_days=horizon_days, details=json.dumps(dict(series=evaluations, skipped=skipped,
        method="Chronological 80/20 split; fixed-origin recursive holdout; seasonal-naive baseline. Refit on all history after evaluation.",
        limitations="Simulated/imported daily sales. Missing days mean zero sales. Model selection uses this holdout, so results are not an independent final test. Ranges are illustrative, not calibrated confidence intervals. Stale days are bridged with predictions. Recommendations never place purchase orders automatically."))))
    db.commit()
    return created_forecasts, created_recommendations
