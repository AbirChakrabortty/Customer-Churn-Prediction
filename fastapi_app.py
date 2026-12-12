"""Prediction API for the bundled telecom churn model."""
from pathlib import Path
import pickle
from typing import Literal

import pandas as pd
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Customer Churn Prediction")


def load_artifact(filename):
    # Load only the trusted model files distributed with this project.
    with (ROOT / filename).open("rb") as stream:
        return pickle.load(stream)


loaded_model = load_artifact("best_model.pkl")
encoders = load_artifact("encoder.pkl")
scaler_data = load_artifact("scaler.pkl")
YesNo = Literal["Yes", "No"]
InternetOption = Literal["Yes", "No", "No internet service"]
ADD_ONS = ("OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
           "StreamingTV", "StreamingMovies")


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    gender: Literal["Male", "Female"]
    SeniorCitizen: int = Field(ge=0, le=1)
    Partner: YesNo
    Dependents: YesNo
    tenure: int = Field(ge=0, le=2**31 - 1, description="Whole months")
    PhoneService: YesNo
    MultipleLines: Literal["Yes", "No", "No phone service"]
    InternetService: Literal["DSL", "Fiber optic", "No"]
    OnlineSecurity: InternetOption
    OnlineBackup: InternetOption
    DeviceProtection: InternetOption
    TechSupport: InternetOption
    StreamingTV: InternetOption
    StreamingMovies: InternetOption
    Contract: Literal["Month-to-month", "One year", "Two year"]
    PaperlessBilling: YesNo
    PaymentMethod: Literal["Electronic check", "Mailed check",
                           "Bank transfer (automatic)", "Credit card (automatic)"]
    # Keep values representable by the tree model's float32 inputs.
    MonthlyCharges: float = Field(ge=0, le=3.4e38)
    TotalCharges: float = Field(ge=0, le=3.4e38)

    @field_validator("MultipleLines", *ADD_ONS)
    @classmethod
    def service_dependency(cls, value: str, info: ValidationInfo) -> str:
        # Parent fields are validated first. Report the error on each child.
        if info.field_name == "MultipleLines":
            parent, missing = "PhoneService", "No phone service"
        else:
            parent, missing = "InternetService", "No internet service"
        service = info.data.get(parent)
        if service == "No" and value != missing:
            raise ValueError(f"Choose '{missing}' when the service is off.")
        if service in ("Yes", "DSL", "Fiber optic") and value == missing:
            raise ValueError("Choose Yes or No when the service is active.")
        return value


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Raw values such as Infinity cannot be serialized back into valid JSON.
    errors = [{key: item[key] for key in ("type", "loc", "msg")} for item in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


def make_prediction(input_data):
    frame = pd.DataFrame([input_data], columns=loaded_model.feature_names_in_)
    for name, encoder in encoders.items():
        frame[name] = encoder.transform(frame[name])
    numeric = list(scaler_data.feature_names_in_)
    frame[numeric] = scaler_data.transform(frame[numeric])
    probabilities = loaded_model.predict_proba(frame)[0]
    label = loaded_model.classes_[probabilities.argmax()]
    risk = float(probabilities[list(loaded_model.classes_).index(1)])
    return ("Churn" if label == 1 else "No Churn"), risk


# Serve only the public files. The pickle files stay outside the static directory.
app.mount("/static", StaticFiles(directory=ROOT / "templete" / "static"), name="static")


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(ROOT / "templete" / "dashboard.html")


@app.get("/classic", include_in_schema=False)
def home():
    return FileResponse(ROOT / "templete" / "index.html")


@app.post("/predict")
def predict(data: PredictionRequest, compare: bool = False):
    """Keep the original two response fields unless comparison is requested."""
    profile = data.model_dump()
    prediction, probability = make_prediction(profile)
    result = {"prediction": prediction, "probability": probability}
    if compare:
        # Score each alternative with the same validated profile and saved model.
        result["contracts"] = {
            plan: probability if plan == data.Contract
            else make_prediction({**profile, "Contract": plan})[1]
            for plan in ("Month-to-month", "One year", "Two year")
        }
    return result
