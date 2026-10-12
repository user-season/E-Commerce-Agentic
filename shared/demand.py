import math
import os
from datetime import date, datetime, timedelta, timezone
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

MODEL_NAME = os.getenv("FORECAST_MODEL_NAME", "sku_demand_forecaster")
LOOKBACK_DAYS = int(os.getenv("FORECAST_LOOKBACK_DAYS", "180"))
MIN_TRAINING_ROWS = int(os.getenv("FORECAST_MIN_TRAINING_ROWS", "90"))
HORIZONS = (7, 14, 30)
FEATURES = ["day_of_week", "month", "lag_1", "lag_7", "rolling_7", "rolling_28"]

def build_training_frame(sales: pd.DataFrame, inventory: pd.DataFrame) -> tuple[pd.DataFrame, dict[int, list[float]]]:
    end = pd.Timestamp(datetime.now(timezone.utc).date() - timedelta(days=1))
    start = end - pd.Timedelta(days=LOOKBACK_DAYS - 1)
    calendar = pd.date_range(start, end, freq="D")
    frames = []
    histories: dict[int, list[float]] = {}

    for variant_id in inventory["variant_id"].tolist():
        rows = sales[sales["variant_id"] == variant_id] if not sales.empty else sales
        series = rows.set_index("sale_date")["units"].reindex(calendar, fill_value=0.0) if not rows.empty else pd.Series(0.0, index=calendar)
        histories[int(variant_id)] = series.astype(float).tolist()
        frame = pd.DataFrame({"sale_date": calendar, "units": series.values})
        frame["variant_id"] = int(variant_id)
        frame["day_of_week"] = frame["sale_date"].dt.dayofweek
        frame["month"] = frame["sale_date"].dt.month
        frame["lag_1"] = frame["units"].shift(1)
        frame["lag_7"] = frame["units"].shift(7)
        frame["rolling_7"] = frame["units"].shift(1).rolling(7).mean()
        frame["rolling_28"] = frame["units"].shift(1).rolling(28).mean()
        frames.append(frame.dropna())

    if not frames:
        return pd.DataFrame(columns=["sale_date", "variant_id", "units", *FEATURES]), histories
    return pd.concat(frames, ignore_index=True), histories


def forecast_variant(model, history: list[float], start_date: date) -> list[float]:
    values = list(history)
    forecasts = []
    for step in range(1, max(HORIZONS) + 1):
        target = start_date + timedelta(days=step)
        features = {
            "day_of_week": target.weekday(),
            "month": target.month,
            "lag_1": values[-1] if values else 0.0,
            "lag_7": values[-7] if len(values) >= 7 else 0.0,
            "rolling_7": sum(values[-7:]) / min(len(values), 7) if values else 0.0,
            "rolling_28": sum(values[-28:]) / min(len(values), 28) if values else 0.0,
        }
        if model is None:
            predicted = 0.65 * features["rolling_7"] + 0.35 * features["rolling_28"]
        else:
            predicted = float(model.predict(pd.DataFrame([features], columns=FEATURES))[0])
        predicted = max(0.0, predicted)
        forecasts.append(predicted)
        values.append(predicted)
    return forecasts


def build_forecast_rows(inventory: pd.DataFrame, histories: dict[int, list[float]], model, metrics: dict, model_version: str):
    rows = []
    forecast_date = datetime.now(timezone.utc).date()
    mae = float(metrics.get("mae", 0))
    for item in inventory.to_dict("records"):
        predictions = forecast_variant(model, histories.get(int(item["variant_id"]), []), forecast_date - timedelta(days=1))
        daily_average = sum(predictions) / len(predictions) if predictions else 0.0
        days_until_stockout = float(item["available_stock"]) / daily_average if daily_average > 0 else None
        for horizon in HORIZONS:
            predicted_units = sum(predictions[:horizon])
            uncertainty = max(mae * math.sqrt(horizon), predicted_units * 0.20)
            safety_stock = max(mae * 2, predicted_units * 0.15)
            rows.append((
                int(item["store_id"]), int(item["product_id"]), int(item["variant_id"]),
                forecast_date, horizon, round(predicted_units, 2),
                round(max(0, predicted_units - uncertainty), 2), round(predicted_units + uncertainty, 2),
                max(0, math.ceil(predicted_units + safety_stock - int(item["available_stock"]))),
                round(days_until_stockout, 2) if days_until_stockout is not None else None,
                MODEL_NAME, model_version,
            ))
    return rows


def train_candidate(frame):
    if len(frame) < MIN_TRAINING_ROWS or frame["units"].sum() <= 0:
        raise ValueError("Insufficient observed demand to evaluate a forecast model")
    # Evaluate the same recursive 30-day procedure used by the batch job.
    # One-step validation using future observed lags would overstate quality.
    cutoff = frame.sale_date.max() - pd.Timedelta(days=30)
    train = frame[frame.sale_date <= cutoff]
    test = frame[frame.sale_date > cutoff]
    if train.empty or test.empty:
        raise ValueError("Need a training window followed by a full 30-day holdout")
    model = RandomForestRegressor(n_estimators=160, max_depth=12, min_samples_leaf=2, random_state=42, n_jobs=1)
    model.fit(train[FEATURES], train.units)
    actuals, predictions, baselines = [], [], []
    for variant_id in test.variant_id.unique():
        history = train[train.variant_id == variant_id].sort_values("sale_date").units.tolist()
        actual = test[test.variant_id == variant_id].sort_values("sale_date").units.tolist()
        if len(history) < 28 or len(actual) != 30:
            raise ValueError("Each evaluated SKU needs 28 history days and 30 holdout days")
        actuals.extend(actual)
        predictions.extend(forecast_variant(model, history, cutoff.date()))
        baselines.extend(forecast_variant(None, history, cutoff.date()))
    denominator = sum(actuals)
    if denominator <= 0:
        raise ValueError("No positive holdout demand; WAPE cannot be evaluated")
    metrics = {
        "mae": float(mean_absolute_error(actuals, predictions)),
        "baseline_mae": float(mean_absolute_error(actuals, baselines)),
        "wape": sum(abs(a - b) for a, b in zip(actuals, predictions)) / denominator,
    }
    # Release this evaluated estimator; do not silently refit after evaluation.
    return model, metrics
