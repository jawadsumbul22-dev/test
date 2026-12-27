# Forecast model card

Owner: Jawad Ahmad. Intended use: local inventory decision support, not automatic purchasing.

The Forecasting workspace exports a CSV template/history, imports validated daily sales, runs a one-to-thirty-day horizon, and displays daily predictions, comparison metrics and replenishment recommendations. Import columns are sku, warehouse_code, sale_date and quantity. The importer validates all rows before updating supplied date keys. Files are limited to 2 MB and 20,000 rows; duplicate keys, future dates and unknown catalogue codes are rejected.

Sales history is a separate seeded or imported dataset. Creating or delivering an order does not automatically append a training sale. Importing history clears current forecasts and recommendations, while previous evaluation records remain. New order activity changes live stock; recommendations remain labelled with the stock snapshot from their run until forecasting is rerun.

Eligible product/warehouse series need at least 35 daily observations, with latest history within 90 days. Missing calendar days mean zero demand. The earlier 80 percent of history trains the model and the later 20 percent evaluates it. Features use lag 1, 7 and 14, a shifted seven-day mean, weekday and trend.

Random Forest predictions are evaluated recursively from a fixed origin without substituting future holdout actuals into later predictions. A seasonal-naive baseline repeats the last seven training days. The lower holdout MAE selects the model. The model is refitted on all eligible history, stale dates are bridged, and future output starts tomorrow.

MAE is average absolute unit error; RMSE penalizes larger misses. Ranges use historical residuals and a widening heuristic; they are illustrative, not calibrated 95 percent confidence intervals. Replenishment is max(0, ceiling(predicted demand + safety stock - available stock)). Safety stock is a heuristic based on error and horizon.

The same holdout selects the model, so its metrics are not an independent final test. Synthetic data cannot establish real commercial accuracy. A deployment needs real-data rolling-origin evaluation, drift monitoring, supplier lead times and calibrated inventory policies. Recommendations never create purchase orders automatically; a person must review them.


Evidence: reports/verification/forecast-evaluation.json records an isolated synthetic seed run, per-series holdout dates, actuals, Random Forest predictions, baseline predictions, metrics and selected model. The UI evaluation is for the most recent local run and can differ from this saved evidence.
