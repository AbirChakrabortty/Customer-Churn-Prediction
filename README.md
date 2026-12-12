# ChurnScope · Customer Churn Prediction

This project estimates whether a telecom customer will leave the service. Enter 19 details about the customer, their contract, services and charges. The app returns **Churn** or **No Churn** and a score for the chance of leaving.

The web form uses **FastAPI** and a **Random Forest** with 200 trees. The trained model, encoders and scaler are included, so you can try a prediction without downloading the dataset or retraining the model.

## Run the app locally

Extract the ZIP first. Open a terminal in the extracted folder containing `app.py`. Use Python 3.12. The commands below install only the dependencies needed for prediction.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
.\.venv\Scripts\python.exe app.py
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-app.txt
.venv/bin/python app.py
```

Open [ChurnScope](http://127.0.0.1:8000/). The dashboard starts with a sample customer at **37%** churn risk. Choose **Load example** and then **New subscriber** to reproduce the notebook result. Change a field or select a contract bar to refresh the estimate. **Reset** restores the starting profile. Press **Ctrl+C** in the terminal to stop the server.

The **Billing**, **Services** and **Personal** tabs cover the 19 inputs. The dashboard accepts 0–72 whole months and nonnegative charges up to $99,999,999 with at most two decimals. Switching off phone or internet service automatically fills the dependent fields. For the previous form with a manual Predict button, open [Classic](http://127.0.0.1:8000/classic).

## How ChurnScope uses the Python code

The dashboard sends the 19 values to `POST /predict?compare=true`. The FastAPI handler validates the profile and calls the same `make_prediction` function for each of the three contract types. The response includes the selected prediction, its probability and a `contracts` object. The other 18 inputs stay fixed. The comparison shows how the model scores each scenario and cannot establish a causal effect.

The server loads the original pickle files once. JavaScript updates the display and does not calculate a prediction. This app has no database and does not store submitted profiles. Use fictional customer data for demonstrations.

## Try one prediction

Open the [interactive API docs](http://127.0.0.1:8000/docs), expand **POST /predict**, and select **Try it out**. Replace the request body with the notebook example below and select **Execute**.

```json
{
  "gender": "Female",
  "SeniorCitizen": 0,
  "Partner": "Yes",
  "Dependents": "No",
  "tenure": 1,
  "PhoneService": "No",
  "MultipleLines": "No phone service",
  "InternetService": "DSL",
  "OnlineSecurity": "No",
  "OnlineBackup": "Yes",
  "DeviceProtection": "No",
  "TechSupport": "No",
  "StreamingTV": "No",
  "StreamingMovies": "No",
  "Contract": "Month-to-month",
  "PaperlessBilling": "Yes",
  "PaymentMethod": "Electronic check",
  "MonthlyCharges": 29.85,
  "TotalCharges": 29.85
}
```

The included model returns the following response.

```json
{
  "prediction": "No Churn",
  "probability": 0.255
}
```

The dashboard displays **25.5%** and the classic form displays **25.50%**. The score always refers to **churn**, even when the predicted label is **No Churn**. Treat it as a risk estimate. Calibration has not been evaluated.

## How the prediction works

1. The form sends customer details as JSON to `POST /predict`. FastAPI checks all 19 required fields. Send JSON numbers for tenure, senior status (0 or 1) and charges. Use the exact dropdown values for categories. Invalid requests return HTTP 422 with the affected field in `detail[].loc`. When phone service is off, multiple lines must be `No phone service`. When internet service is off, all six add-ons must be `No internet service`. With service enabled, choose `Yes` or `No` for its related fields.
2. The saved encoders convert 15 text fields into numeric values. The scaler standardizes `tenure`, `MonthlyCharges` and `TotalCharges`. The senior citizen flag is already numeric.
3. The Random Forest predicts the label and estimates the probability of class 1, meaning churn. The browser converts that score to a percentage.

## Model results

The training notebook uses 7,043 telecom customer records. It removes the customer ID, converts blank total charges to zero and uses an 80/20 split with `random_state=42`. It applies SMOTE to the training data, then compares Random Forest and XGBoost using five-fold grid search.

The saved Random Forest identified **250 of the 373 customers who left** in the 1,409-row test split. It also flagged 190 customers who stayed.

| Metric | Saved model |
| --- | ---: |
| Accuracy | 77.79% |
| Precision for churn | 56.82% |
| Recall for churn | 67.02% |
| F1 for churn | 61.50% |
| ROC AUC using churn probabilities | 0.8325 |

The notebook prints 0.7434 for ROC AUC because it passes class labels to the scoring function. The table uses `roc_auc_score(y_test, y_test_prob)` for the same saved model and split.

**Evaluation limits.** The notebook fits encoders and the scaler before splitting the data, then performs oversampling before cross-validation. This can affect evaluation scores. For a cleaner comparison, split first, fit preprocessing and resampling within each training fold, and evaluate the final model on untouched test data.

## Reproduce the training workflow

For the original training notebook, activate the virtual environment and run `python -m pip install -r requirements.txt`. The CSV is only needed for training. The repository excludes CSV files.

1. Download the [IBM Telco Customer Churn CSV](https://raw.githubusercontent.com/IBM/watsonx-ai-samples/master/cpd4.5/data/customer_churn/WA_FnUseC_TelcoCustomerChurn.csv).
2. Save it in the project root as `WA_Fn-UseC_-Telco-Customer-Churn.csv`. The notebook expects this exact filename.
3. Open `Customer Churn Prediction .ipynb` in VS Code with the Jupyter extension, or another Jupyter client. Select the project’s `.venv` Python kernel.
4. Run the cells in order. The notebook writes `best_model.pkl`, `encoder.pkl` and `scaler.pkl`. Use a separate copy of the folder to preserve the included model.
5. Restart the FastAPI server to load the new files. Retraining can produce slightly different scores.

## Repository guide

| File | Purpose |
| --- | --- |
| `fastapi_app.py` | Serves the form at `GET /` and handles JSON at `POST /predict`. |
| `templete/dashboard.html`, `templete/static/` | ChurnScope dashboard, browser controls, styles, logo and local font. |
| `templete/index.html` | Original form at `/classic`. |
| `render.yaml` | Render service configuration for the FastAPI version. |
| `requirements-app.txt` | Dependencies for inference and serving the dashboard. |
| `best_model.pkl`, `encoder.pkl`, `scaler.pkl` | Saved model and preprocessing objects built with scikit-learn 1.7.1. |
| `Customer Churn Prediction .ipynb` | Data exploration, model tuning, evaluation and export. |
| `requirements.txt` | Python dependencies for the app and notebook. |
| `app.py` | Local launcher for the same FastAPI service. This replaces the old Flask prototype. |

## Usage notes

- Start the app with `python app.py`. Opening the HTML file directly bypasses the server.
- Load pickle files only from a trusted source. Use sample records when demonstrating the app.

## Run the tests

Run these commands from the extracted folder with the Python environment activated. The tests start their own local server on a free port. The browser tests need Playwright and Chromium.

```bash
python -m unittest -v tests.test_api
python -m pip install playwright==1.62.0
python -m playwright install chromium
python -m unittest -v tests.test_form tests.test_dashboard
```

The example test checks the bundled model's original probability. Retraining can change it.

## Deploy the Python app

The included [Render Blueprint](https://render.com/docs/blueprint-spec) specifies one web service on the free plan. Put the contents of this folder at the root of a GitHub branch, including all three pickle files and `render.yaml`. Create a Blueprint from that branch and review the plan before deploying. Do not commit virtual environments, credentials or customer records.

For a [manual FastAPI deployment](https://render.com/docs/deploy-fastapi), use Python 3.12 and the following commands.

| Setting | Value |
| --- | --- |
| Build | `python -m pip install -r requirements-app.txt` |
| Start | `python -m uvicorn fastapi_app:app --host 0.0.0.0 --port $PORT --workers 1` |
| Health check | `/health` |

Before adding a link to a résumé, open it in a signed-out browser and check that the **New subscriber** example returns **25.5%**.

## Source

This copy updates the web app from [commit 7768280](https://github.com/AbirChakrabortty/Customer-Churn-Prediction/tree/7768280d52d3f482a330a145510857f1ff6126bd). It preserves the original training notebook, model, encoders and scaler.
