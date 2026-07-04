# Khartoum Rainfall Forecast 2026 Dashboard

## Project Overview

This public portfolio case study presents a statistical rainfall and weather forecast dashboard for Khartoum from June to December 2026. It uses historical weather patterns from 2016-2025 and summarizes weekly and monthly expected rainfall, temperature, wind, solar radiation, and uncertainty bands.

## What The Dashboard Shows

- Weekly expected rainfall in millimeters
- Expected number of rainy days
- Weekly probability of rainfall
- Temperature summaries
- Wind and solar radiation indicators
- Forecast uncertainty bands
- Forecast versus actual accuracy page when actual weather data is available

## Data Source

The project uses historical daily weather data from Open-Meteo Archive API for Khartoum coordinates.

## Methodology

The forecast is seasonal and statistical. It aggregates historical daily observations into weekly periods, compares multiple model families, applies backtesting, and blends model outputs based on historical error.

## Public Contents

- `web_dashboard/`: static Arabic dashboard
- `outputs/`: forecast CSVs, summaries, and generated figures
- `scripts/`: reproducible build scripts

## Important Note

This is not an official meteorological forecast. It is a portfolio analytics project showing time-series feature engineering, backtesting, uncertainty communication, and dashboard delivery.
