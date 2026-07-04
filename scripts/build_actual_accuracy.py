from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_DIR / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LATITUDE = 15.5007
LONGITUDE = 32.5599
FORECAST_YEAR = 2026
SEASON_START = date(FORECAST_YEAR, 6, 1)
SEASON_END = date(FORECAST_YEAR, 12, 31)

DAILY_VARIABLES = [
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "rain_sum",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
]


def fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def actual_end_date() -> date:
    today = date.today()
    if today < SEASON_START:
        return SEASON_START
    return min(today, SEASON_END)


def fetch_actual_weather() -> pd.DataFrame:
    end_date = actual_end_date()
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": SEASON_START.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": ",".join(DAILY_VARIABLES),
        "timezone": "Africa/Khartoum",
    }
    archive_url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(params)

    try:
        payload = fetch_json(archive_url)
        if "daily" not in payload:
            raise RuntimeError(str(payload))
    except Exception:
        # Fallback for very recent days when the archive endpoint lags.
        fallback_params = {
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "past_days": 92,
            "forecast_days": 1,
            "daily": ",".join(DAILY_VARIABLES),
            "timezone": "Africa/Khartoum",
        }
        fallback_url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(fallback_params)
        payload = fetch_json(fallback_url)
        if "daily" not in payload:
            raise RuntimeError(f"Open-Meteo did not return actual weather data: {payload}")

    daily = pd.DataFrame(payload["daily"])
    daily["date"] = pd.to_datetime(daily["time"])
    daily = daily.drop(columns=["time"])
    daily = daily[(daily["date"].dt.date >= SEASON_START) & (daily["date"].dt.date <= end_date)].copy()
    daily["precipitation_sum"] = daily["precipitation_sum"].fillna(0)
    daily["rain_sum"] = daily["rain_sum"].fillna(daily["precipitation_sum"])
    daily["rain_day"] = (daily["precipitation_sum"] > 0.1).astype(int)
    daily["day_of_season"] = (daily["date"] - pd.Timestamp(SEASON_START)).dt.days + 1
    daily["week_index"] = ((daily["day_of_season"] - 1) // 7) + 1
    return daily.sort_values("date")


def build_actual_weekly(actual_daily: pd.DataFrame) -> pd.DataFrame:
    return (
        actual_daily.groupby("week_index", as_index=False)
        .agg(
            actual_week_start=("date", "min"),
            actual_week_end=("date", "max"),
            actual_days_available=("date", "count"),
            actual_rain_total_mm=("precipitation_sum", "sum"),
            actual_rain_days=("rain_day", "sum"),
            actual_temp_mean_c=("temperature_2m_mean", "mean"),
            actual_temp_max_mean_c=("temperature_2m_max", "mean"),
            actual_temp_min_mean_c=("temperature_2m_min", "mean"),
            actual_wind_speed_max_kmh=("wind_speed_10m_max", "max"),
            actual_wind_gust_max_kmh=("wind_gusts_10m_max", "max"),
        )
        .sort_values("week_index")
    )


def score_accuracy(comparison: pd.DataFrame) -> pd.DataFrame:
    comparison["week_complete"] = comparison["actual_days_available"] >= comparison["days_in_week"]
    comparison["rain_abs_error_mm"] = (
        comparison["predicted_rain_total_mm"] - comparison["actual_rain_total_mm"]
    ).abs()
    comparison["temp_abs_error_c"] = (
        comparison["predicted_temp_mean_c"] - comparison["actual_temp_mean_c"]
    ).abs()
    comparison["wind_abs_error_kmh"] = (
        comparison["predicted_wind_speed_max_kmh"] - comparison["actual_wind_speed_max_kmh"]
    ).abs()
    comparison["rain_event_predicted"] = comparison["predicted_rain_total_mm"] >= 1
    comparison["rain_event_actual"] = comparison["actual_rain_total_mm"] >= 1
    comparison["rain_event_hit"] = comparison["rain_event_predicted"] == comparison["rain_event_actual"]

    scale = comparison[["predicted_rain_total_mm", "actual_rain_total_mm"]].max(axis=1).clip(lower=1)
    comparison["rain_accuracy_pct"] = (100 - (comparison["rain_abs_error_mm"] / scale * 100)).clip(0, 100)
    comparison["temp_accuracy_pct"] = (100 - (comparison["temp_abs_error_c"] / 5 * 100)).clip(0, 100)
    comparison["overall_accuracy_pct"] = (
        0.55 * comparison["rain_accuracy_pct"]
        + 0.30 * comparison["temp_accuracy_pct"]
        + 0.15 * comparison["rain_event_hit"].astype(int) * 100
    )
    return comparison


def build_metrics(comparison: pd.DataFrame, actual_daily: pd.DataFrame) -> pd.DataFrame:
    if comparison.empty:
        return pd.DataFrame(
            [
                {
                    "actual_start_date": None,
                    "actual_last_date": None,
                    "weeks_compared": 0,
                    "complete_weeks": 0,
                    "rain_mae_mm": np.nan,
                    "temp_mae_c": np.nan,
                    "wind_mae_kmh": np.nan,
                    "rain_event_accuracy_pct": np.nan,
                    "overall_accuracy_pct": np.nan,
                }
            ]
        )

    complete = comparison[comparison["week_complete"]].copy()
    metric_source = complete if not complete.empty else comparison
    return pd.DataFrame(
        [
            {
                "actual_start_date": actual_daily["date"].min().date().isoformat(),
                "actual_last_date": actual_daily["date"].max().date().isoformat(),
                "weeks_compared": len(comparison),
                "complete_weeks": int(comparison["week_complete"].sum()),
                "rain_mae_mm": metric_source["rain_abs_error_mm"].mean(),
                "temp_mae_c": metric_source["temp_abs_error_c"].mean(),
                "wind_mae_kmh": metric_source["wind_abs_error_kmh"].mean(),
                "rain_event_accuracy_pct": metric_source["rain_event_hit"].mean() * 100,
                "overall_accuracy_pct": metric_source["overall_accuracy_pct"].mean(),
            }
        ]
    )


def main() -> None:
    forecast_path = OUTPUT_DIR / "khartoum_weather_forecast_weekly_jun_dec_2026.csv"
    forecast = pd.read_csv(forecast_path, parse_dates=["week_start", "week_end"])
    actual_daily = fetch_actual_weather()

    if actual_daily.empty:
        raise RuntimeError("No actual weather rows are available yet for the 2026 season.")

    actual_weekly = build_actual_weekly(actual_daily)
    comparison = forecast.merge(actual_weekly, on="week_index", how="inner")
    comparison = score_accuracy(comparison)
    metrics = build_metrics(comparison, actual_daily)

    actual_daily.to_csv(OUTPUT_DIR / "khartoum_actual_weather_daily_2026_to_date.csv", index=False)
    actual_weekly.to_csv(OUTPUT_DIR / "khartoum_actual_weather_weekly_2026_to_date.csv", index=False)
    comparison.to_csv(OUTPUT_DIR / "khartoum_forecast_vs_actual_weekly_2026_to_date.csv", index=False)
    metrics.to_csv(OUTPUT_DIR / "khartoum_forecast_accuracy_metrics_2026_to_date.csv", index=False)

    print(metrics.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
