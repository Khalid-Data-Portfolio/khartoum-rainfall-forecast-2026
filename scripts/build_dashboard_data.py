from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_DIR / "outputs"
DASHBOARD_DIR = PROJECT_DIR / "web_dashboard"
DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)


def rounded_records(path: Path, digits: int = 2) -> list[dict]:
    if not path.exists():
        return []
    df = pd.read_csv(path)
    for column in df.select_dtypes(include="number").columns:
        df[column] = df[column].round(digits)
    return df.to_dict(orient="records")


def main() -> None:
    weekly = rounded_records(OUTPUT_DIR / "khartoum_weather_forecast_weekly_jun_dec_2026.csv", 2)
    monthly = rounded_records(OUTPUT_DIR / "khartoum_weather_forecast_monthly_jun_dec_2026.csv", 2)
    diagnostics = rounded_records(OUTPUT_DIR / "khartoum_weather_model_backtest_diagnostics.csv", 3)
    accuracy_weekly = rounded_records(OUTPUT_DIR / "khartoum_forecast_vs_actual_weekly_2026_to_date.csv", 2)
    accuracy_metrics = rounded_records(OUTPUT_DIR / "khartoum_forecast_accuracy_metrics_2026_to_date.csv", 2)

    payload = {
        "meta": {
            "location": "ولاية الخرطوم - السودان",
            "coordinates": "15.5007, 32.5599",
            "dataSource": "Open-Meteo Archive API",
            "historyWindow": "يونيو إلى ديسمبر، 2016-2025",
            "forecastWindow": "يونيو إلى ديسمبر 2026",
        },
        "weekly": weekly,
        "monthly": monthly,
        "diagnostics": diagnostics,
        "accuracyWeekly": accuracy_weekly,
        "accuracyMetrics": accuracy_metrics,
    }

    data_js = "window.KHARTOUM_WEATHER_DATA = "
    data_js += json.dumps(payload, ensure_ascii=False, indent=2)
    data_js += ";\n"
    (DASHBOARD_DIR / "data.js").write_text(data_js, encoding="utf-8")
    print(f"Saved dashboard data to {DASHBOARD_DIR / 'data.js'}")


if __name__ == "__main__":
    main()
