# Cost Forecasting — OpsSentinel AI

- Fits linear trend forecasting (`np.polyfit`) over chronological `BillingRecord` periods.
- Evaluates on a chronological holdout (`[:-1]` train, `[-1]` test) reporting `MAE` and `RMSE` in USD.
- Explicitly labels all forecasts as estimates (`is_estimate = True`).
