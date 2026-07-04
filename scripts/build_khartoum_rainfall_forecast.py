from __future__ import annotations

import json
import textwrap
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_DIR / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LATITUDE = 15.5007
LONGITUDE = 32.5599
LOCATION_NAME = "Khartoum, Sudan"
HISTORICAL_YEARS = list(range(2016, 2026))
FORECAST_YEAR = 2026
SEASON_START = "06-01"
SEASON_END = "12-31"

DAILY_VARIABLES = [
    "weather_code",
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "rain_sum",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
    "shortwave_radiation_sum",
    "et0_fao_evapotranspiration",
]

TARGETS = {
    "rain_total_mm": "sum",
    "rain_days": "sum",
    "temp_mean_c": "mean",
    "temp_max_mean_c": "mean",
    "temp_min_mean_c": "mean",
    "wind_speed_max_kmh": "max",
    "wind_gust_max_kmh": "max",
    "solar_radiation_mean_mj_m2": "mean",
    "evapotranspiration_sum_mm": "sum",
}


def fetch_open_meteo_daily(year: int) -> pd.DataFrame:
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": f"{year}-{SEASON_START}",
        "end_date": f"{year}-{SEASON_END}",
        "daily": ",".join(DAILY_VARIABLES),
        "timezone": "Africa/Khartoum",
    }
    url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=90) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if "daily" not in payload:
        raise RuntimeError(f"Open-Meteo response did not include daily data for {year}: {payload}")

    daily = pd.DataFrame(payload["daily"])
    daily["date"] = pd.to_datetime(daily["time"])
    daily = daily.drop(columns=["time"])
    daily["year"] = year
    daily["month"] = daily["date"].dt.month
    daily["day"] = daily["date"].dt.day
    daily["month_day"] = daily["date"].dt.strftime("%m-%d")
    daily["day_of_season"] = (daily["date"] - pd.Timestamp(f"{year}-{SEASON_START}")).dt.days + 1
    daily["week_index"] = ((daily["day_of_season"] - 1) // 7) + 1
    return daily


def build_history() -> pd.DataFrame:
    frames = [fetch_open_meteo_daily(year) for year in HISTORICAL_YEARS]
    history = pd.concat(frames, ignore_index=True).sort_values("date")
    history["precipitation_sum"] = history["precipitation_sum"].fillna(0)
    history["rain_sum"] = history["rain_sum"].fillna(history["precipitation_sum"])
    history["rain_day"] = (history["precipitation_sum"] > 0.1).astype(int)
    return history


def mode_or_nan(values: pd.Series) -> float:
    clean = values.dropna()
    if clean.empty:
        return np.nan
    return float(clean.mode().iloc[0])


def build_weekly_history(history: pd.DataFrame) -> pd.DataFrame:
    weekly = (
        history.groupby(["year", "week_index"], as_index=False)
        .agg(
            week_start=("date", "min"),
            week_end=("date", "max"),
            days_in_week=("date", "count"),
            rain_total_mm=("precipitation_sum", "sum"),
            rain_days=("rain_day", "sum"),
            temp_mean_c=("temperature_2m_mean", "mean"),
            temp_max_mean_c=("temperature_2m_max", "mean"),
            temp_min_mean_c=("temperature_2m_min", "mean"),
            wind_speed_max_kmh=("wind_speed_10m_max", "max"),
            wind_gust_max_kmh=("wind_gusts_10m_max", "max"),
            solar_radiation_mean_mj_m2=("shortwave_radiation_sum", "mean"),
            evapotranspiration_sum_mm=("et0_fao_evapotranspiration", "sum"),
            weather_code_mode=("weather_code", mode_or_nan),
        )
        .sort_values(["year", "week_index"])
    )
    weekly["month"] = weekly["week_start"].dt.month
    weekly["week_midpoint_day"] = weekly["week_index"] * 7 - 3
    weekly["season_sin"] = np.sin(2 * np.pi * weekly["week_index"] / weekly["week_index"].max())
    weekly["season_cos"] = np.cos(2 * np.pi * weekly["week_index"] / weekly["week_index"].max())
    return weekly


def forecast_week_frame() -> pd.DataFrame:
    forecast_dates = pd.date_range(f"{FORECAST_YEAR}-{SEASON_START}", f"{FORECAST_YEAR}-{SEASON_END}", freq="D")
    frame = pd.DataFrame({"date": forecast_dates})
    frame["year"] = FORECAST_YEAR
    frame["day_of_season"] = (frame["date"] - pd.Timestamp(f"{FORECAST_YEAR}-{SEASON_START}")).dt.days + 1
    frame["week_index"] = ((frame["day_of_season"] - 1) // 7) + 1
    weekly = (
        frame.groupby(["year", "week_index"], as_index=False)
        .agg(week_start=("date", "min"), week_end=("date", "max"), days_in_week=("date", "count"))
        .sort_values("week_index")
    )
    weekly["month"] = weekly["week_start"].dt.month
    weekly["week_midpoint_day"] = weekly["week_index"] * 7 - 3
    weekly["season_sin"] = np.sin(2 * np.pi * weekly["week_index"] / weekly["week_index"].max())
    weekly["season_cos"] = np.cos(2 * np.pi * weekly["week_index"] / weekly["week_index"].max())
    return weekly


def feature_columns() -> list[str]:
    return ["year", "week_index", "month", "week_midpoint_day", "season_sin", "season_cos"]


def candidate_models() -> dict[str, object]:
    return {
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "huber": make_pipeline(StandardScaler(), HuberRegressor(epsilon=1.35, alpha=0.01, max_iter=1000)),
        "random_forest": RandomForestRegressor(n_estimators=400, min_samples_leaf=2, random_state=42),
        "gradient_boosting": GradientBoostingRegressor(random_state=42, n_estimators=180, max_depth=2, learning_rate=0.04),
    }


def climatology_prediction(train: pd.DataFrame, target: str, forecast: pd.DataFrame) -> np.ndarray:
    means = train.groupby("week_index")[target].mean()
    overall = train[target].mean()
    return forecast["week_index"].map(means).fillna(overall).to_numpy(dtype=float)


def model_backtest_mae(weekly: pd.DataFrame, target: str) -> dict[str, float]:
    features = feature_columns()
    errors = {"climatology": []}
    errors.update({name: [] for name in candidate_models()})

    for holdout_year in HISTORICAL_YEARS[3:]:
        train = weekly[weekly["year"] < holdout_year].copy()
        test = weekly[weekly["year"] == holdout_year].copy()
        if train.empty or test.empty:
            continue

        y_test = test[target].to_numpy(dtype=float)
        climatology = climatology_prediction(train, target, test)
        errors["climatology"].append(mean_absolute_error(y_test, climatology))

        for name, model in candidate_models().items():
            try:
                model.fit(train[features], train[target])
                pred = model.predict(test[features])
                pred = np.nan_to_num(pred, nan=float(train[target].mean()))
                errors[name].append(mean_absolute_error(y_test, pred))
            except Exception:
                errors[name].append(np.inf)

    return {name: float(np.mean(vals)) if vals else np.inf for name, vals in errors.items()}


def weighted_forecast(weekly: pd.DataFrame, forecast_base: pd.DataFrame, target: str) -> tuple[np.ndarray, dict[str, float]]:
    features = feature_columns()
    mae = model_backtest_mae(weekly, target)
    weights = {name: 1 / max(error, 1e-6) for name, error in mae.items() if np.isfinite(error)}
    total_weight = sum(weights.values())
    weights = {name: value / total_weight for name, value in weights.items()}

    predictions = {}
    predictions["climatology"] = climatology_prediction(weekly, target, forecast_base)
    for name, model in candidate_models().items():
        if name not in weights:
            continue
        model.fit(weekly[features], weekly[target])
        predictions[name] = model.predict(forecast_base[features])

    ensemble = np.zeros(len(forecast_base))
    for name, pred in predictions.items():
        if name in weights:
            ensemble += weights[name] * np.nan_to_num(pred, nan=float(weekly[target].mean()))

    if target in {"rain_total_mm", "rain_days", "wind_speed_max_kmh", "wind_gust_max_kmh", "evapotranspiration_sum_mm", "solar_radiation_mean_mj_m2"}:
        ensemble = np.maximum(0, ensemble)

    return ensemble, mae


def add_uncertainty(weekly: pd.DataFrame, forecast: pd.DataFrame, target: str, pred_col: str) -> None:
    errors = []
    for _, row in forecast.iterrows():
        past = weekly[weekly["week_index"] == row["week_index"]][target].dropna()
        if past.empty:
            errors.append(0.0)
        else:
            errors.append(float(max(past.std(ddof=1), past.quantile(0.75) - past.quantile(0.25))))
    error = np.array(errors)
    lower_col = pred_col.replace("predicted_", "lower_")
    upper_col = pred_col.replace("predicted_", "upper_")
    forecast[lower_col] = forecast[pred_col] - error
    forecast[upper_col] = forecast[pred_col] + error
    if target not in {"temp_mean_c", "temp_max_mean_c", "temp_min_mean_c"}:
        forecast[lower_col] = forecast[lower_col].clip(lower=0)


def describe_weather(row: pd.Series) -> str:
    rain = row["predicted_rain_total_mm"]
    rain_days = row["predicted_rain_days"]
    temp = row["predicted_temp_mean_c"]
    wind = row["predicted_wind_speed_max_kmh"]

    if rain >= 20 or rain_days >= 3:
        rain_text = "rainy"
    elif rain >= 5 or rain_days >= 1:
        rain_text = "partly rainy"
    else:
        rain_text = "mostly dry"

    if temp >= 36:
        heat_text = "very hot"
    elif temp >= 32:
        heat_text = "hot"
    else:
        heat_text = "warm"

    if wind >= 35:
        wind_text = "windy"
    elif wind >= 25:
        wind_text = "moderate wind"
    else:
        wind_text = "light wind"

    return f"{heat_text}, {rain_text}, {wind_text}"


def build_weekly_forecast(weekly_history: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    forecast = forecast_week_frame()
    diagnostics = []

    for target in TARGETS:
        prediction, mae = weighted_forecast(weekly_history, forecast, target)
        pred_col = f"predicted_{target}"
        forecast[pred_col] = prediction
        add_uncertainty(weekly_history, forecast, target, pred_col)
        diagnostics.append(
            {
                "target": target,
                **{f"mae_{name}": value for name, value in mae.items()},
                "best_model": min(mae, key=mae.get),
                "best_backtest_mae": min(mae.values()),
            }
        )

    forecast["predicted_rain_probability_pct"] = (forecast["predicted_rain_days"] / forecast["days_in_week"] * 100).clip(0, 100)
    forecast["weather_summary"] = forecast.apply(describe_weather, axis=1)
    forecast["week_label"] = (
        "Week "
        + forecast["week_index"].astype(str)
        + " ("
        + forecast["week_start"].dt.strftime("%b %d")
        + "-"
        + forecast["week_end"].dt.strftime("%b %d")
        + ")"
    )

    ordered_cols = [
        "week_index",
        "week_label",
        "week_start",
        "week_end",
        "days_in_week",
        "weather_summary",
        "predicted_rain_total_mm",
        "lower_rain_total_mm",
        "upper_rain_total_mm",
        "predicted_rain_days",
        "predicted_rain_probability_pct",
        "predicted_temp_mean_c",
        "lower_temp_mean_c",
        "upper_temp_mean_c",
        "predicted_temp_max_mean_c",
        "predicted_temp_min_mean_c",
        "predicted_wind_speed_max_kmh",
        "predicted_wind_gust_max_kmh",
        "predicted_solar_radiation_mean_mj_m2",
        "predicted_evapotranspiration_sum_mm",
    ]
    return forecast[ordered_cols], pd.DataFrame(diagnostics)


def summarize_monthly(weekly_forecast: pd.DataFrame) -> pd.DataFrame:
    work = weekly_forecast.copy()
    work["month"] = pd.to_datetime(work["week_start"]).dt.month
    monthly = (
        work.groupby("month", as_index=False)
        .agg(
            predicted_rain_total_mm=("predicted_rain_total_mm", "sum"),
            lower_rain_total_mm=("lower_rain_total_mm", "sum"),
            upper_rain_total_mm=("upper_rain_total_mm", "sum"),
            predicted_rain_days=("predicted_rain_days", "sum"),
            predicted_temp_mean_c=("predicted_temp_mean_c", "mean"),
            predicted_temp_max_mean_c=("predicted_temp_max_mean_c", "mean"),
            predicted_wind_speed_max_kmh=("predicted_wind_speed_max_kmh", "max"),
        )
    )
    monthly["month_name"] = pd.to_datetime(monthly["month"], format="%m").dt.month_name()
    cols = ["month", "month_name"] + [c for c in monthly.columns if c not in {"month", "month_name"}]
    return monthly[cols]


def save_charts(weekly: pd.DataFrame, monthly: pd.DataFrame) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")

    fig, ax = plt.subplots(figsize=(13, 6))
    x = np.arange(len(weekly))
    ax.bar(x, weekly["predicted_rain_total_mm"], color="#2563eb", label="Weekly rainfall forecast")
    ax.errorbar(
        x,
        weekly["predicted_rain_total_mm"],
        yerr=[
            weekly["predicted_rain_total_mm"] - weekly["lower_rain_total_mm"],
            weekly["upper_rain_total_mm"] - weekly["predicted_rain_total_mm"],
        ],
        fmt="none",
        ecolor="#1e293b",
        capsize=2,
        linewidth=0.8,
    )
    ax.set_title("Khartoum Weekly Rainfall Forecast: Jun-Dec 2026")
    ax.set_ylabel("Rainfall (mm)")
    ax.set_xticks(x[::2])
    ax.set_xticklabels(weekly["week_index"].iloc[::2])
    ax.set_xlabel("Week number from June 1")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "khartoum_weekly_rainfall_forecast_2026.png", dpi=180)
    plt.close(fig)

    fig, ax1 = plt.subplots(figsize=(13, 6))
    dates = pd.to_datetime(weekly["week_start"])
    ax1.plot(dates, weekly["predicted_temp_mean_c"], color="#dc2626", label="Mean temperature")
    ax1.fill_between(dates, weekly["lower_temp_mean_c"], weekly["upper_temp_mean_c"], color="#fecaca", alpha=0.45)
    ax1.set_ylabel("Temperature (C)")
    ax2 = ax1.twinx()
    ax2.bar(dates, weekly["predicted_rain_total_mm"], width=5, color="#2563eb", alpha=0.35, label="Rainfall")
    ax2.set_ylabel("Rainfall (mm)")
    ax1.set_title("Khartoum Weekly Weather Forecast: Rainfall and Temperature")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "khartoum_weekly_weather_forecast_2026.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(monthly["month_name"], monthly["predicted_rain_total_mm"], color="#2563eb")
    ax.set_title("Khartoum Monthly Rainfall Forecast: Jun-Dec 2026")
    ax.set_ylabel("Rainfall (mm)")
    ax.tick_params(axis="x", rotation=25)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "khartoum_monthly_rainfall_forecast_2026.png", dpi=180)
    plt.close(fig)


def write_summary(history: pd.DataFrame, weekly: pd.DataFrame, monthly: pd.DataFrame, diagnostics: pd.DataFrame) -> None:
    total_forecast = weekly["predicted_rain_total_mm"].sum()
    lower_total = weekly["lower_rain_total_mm"].sum()
    upper_total = weekly["upper_rain_total_mm"].sum()
    peak_week = weekly.loc[weekly["predicted_rain_total_mm"].idxmax()]
    peak_month = monthly.loc[monthly["predicted_rain_total_mm"].idxmax()]
    historical_totals = history.groupby("year")["precipitation_sum"].sum().round(1).to_dict()

    best_models = diagnostics[["target", "best_model", "best_backtest_mae"]].to_dict(orient="records")
    summary = f"""
    Khartoum weekly weather forecast summary
    =======================================

    Location: {LOCATION_NAME}
    Coordinates: {LATITUDE}, {LONGITUDE}
    Data source: Open-Meteo Archive API
    Historical window: June 1 to December 31 for {HISTORICAL_YEARS[0]}-{HISTORICAL_YEARS[-1]}
    Forecast window: June 1 to December 31, {FORECAST_YEAR}

    Historical Jun-Dec rainfall totals by year:
    {json.dumps(historical_totals, ensure_ascii=False)}

    Forecast Jun-Dec {FORECAST_YEAR}:
    - Expected rainfall total: {total_forecast:.1f} mm
    - Uncertainty range: {lower_total:.1f} to {upper_total:.1f} mm
    - Rainiest expected week: {peak_week["week_label"]} ({peak_week["predicted_rain_total_mm"]:.1f} mm)
    - Rainiest expected month: {peak_month["month_name"]} ({peak_month["predicted_rain_total_mm"]:.1f} mm)

    Backtest-selected models:
    {json.dumps(best_models, ensure_ascii=False)}

    Model note:
    This is a 10-year statistical seasonal forecast, not an official operational
    meteorological forecast. It combines climatology, robust linear models, and
    tree-based regressors, then weights them by historical backtest error.
    Weekly outputs are more defensible than exact daily weather many months ahead.
    """
    (OUTPUT_DIR / "khartoum_weather_forecast_summary.txt").write_text(textwrap.dedent(summary).strip() + "\n", encoding="utf-8")


def main() -> None:
    history = build_history()
    weekly_history = build_weekly_history(history)
    weekly_forecast, diagnostics = build_weekly_forecast(weekly_history)
    monthly_forecast = summarize_monthly(weekly_forecast)

    history.to_csv(OUTPUT_DIR / "khartoum_weather_history_jun_dec_2016_2025.csv", index=False)
    weekly_history.to_csv(OUTPUT_DIR / "khartoum_weather_weekly_history_jun_dec_2016_2025.csv", index=False)
    weekly_forecast.to_csv(OUTPUT_DIR / "khartoum_weather_forecast_weekly_jun_dec_2026.csv", index=False)
    monthly_forecast.to_csv(OUTPUT_DIR / "khartoum_weather_forecast_monthly_jun_dec_2026.csv", index=False)
    diagnostics.to_csv(OUTPUT_DIR / "khartoum_weather_model_backtest_diagnostics.csv", index=False)
    save_charts(weekly_forecast, monthly_forecast)
    write_summary(history, weekly_forecast, monthly_forecast, diagnostics)

    print(f"Saved outputs to: {OUTPUT_DIR}")
    print(weekly_forecast[["week_label", "weather_summary", "predicted_rain_total_mm", "predicted_temp_mean_c"]].to_string(index=False))


if __name__ == "__main__":
    main()
