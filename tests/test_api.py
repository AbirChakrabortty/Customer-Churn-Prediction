"""Run with python -m unittest tests.test_api."""
import json
from tests.server import local_server
from pathlib import Path
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi_app import ADD_ONS, PredictionRequest, encoders, loaded_model

def setUpModule():
    global BASE
    BASE = unittest.enterModuleContext(local_server())

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "sample.json").read_text())


def predict(payload):
    req = Request(BASE + "/predict", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=10) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        return exc.code, json.load(exc)


class APITests(unittest.TestCase):
    def assert_rejected(self, payload, field):
        status, data = predict(payload)
        self.assertEqual(status, 422, data)
        self.assertIn(["body", field], [item["loc"] for item in data["detail"]])

    def test_routes(self):
        for path in ("/", "/docs", "/openapi.json"):
            with urlopen(BASE + path, timeout=10) as response:
                self.assertEqual(response.status, 200)

    def test_training_schema(self):
        self.assertEqual(list(loaded_model.feature_names_in_), list(PredictionRequest.model_fields))
        for name, encoder in encoders.items():
            options = PredictionRequest.model_json_schema()["properties"][name]["enum"]
            self.assertEqual(set(options), set(encoder.classes_))

    def test_example_and_reordered_keys(self):
        for sample in (SAMPLE, dict(reversed(list(SAMPLE.items())))):
            self.assertEqual(predict(sample), (200, {"prediction":"No Churn", "probability":0.255}))

    def test_all_missing_fields(self):
        for field in SAMPLE:
            with self.subTest(field=field):
                self.assert_rejected({k:v for k,v in SAMPLE.items() if k != field}, field)

    def test_all_unknown_categories(self):
        for field in encoders:
            with self.subTest(field=field):
                self.assert_rejected(SAMPLE | {field:"Weekly"}, field)

    def test_numbers(self):
        bad = {"SeniorCitizen": [-1, 2, 9, True, 0.5], "tenure": [-1, 1.1, False, "abc", 10**100]}
        for field in ("MonthlyCharges", "TotalCharges"):
            bad[field] = [-1, None, "abc", float("inf"), float("-inf"), float("nan"), 1e200, True]
        for field, values in bad.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assert_rejected(SAMPLE | {field:value}, field)

    def test_phone_conflicts(self):
        for parent, lines in (("No","Yes"),("No","No"),("Yes","No phone service")):
            self.assert_rejected(SAMPLE | {"PhoneService":parent, "MultipleLines":lines}, "MultipleLines")

    def test_internet_conflicts(self):
        for field in ADD_ONS:
            for service in ("DSL", "Fiber optic"):
                self.assert_rejected(SAMPLE | {"InternetService":service, field:"No internet service"}, field)
            for option in ("Yes", "No"):
                self.assert_rejected(SAMPLE | {"InternetService":"No"} |
                                     dict.fromkeys(ADD_ONS, "No internet service") | {field:option}, field)

    def test_valid_service_combinations_and_zero_charges(self):
        for phone in ("Yes", "No"):
            for internet in ("DSL", "Fiber optic", "No"):
                payload = SAMPLE | {"PhoneService":phone, "InternetService":internet,
                                    "MonthlyCharges":0, "TotalCharges":0, "tenure":0, "SeniorCitizen":1}
                if phone == "Yes":
                    payload["MultipleLines"] = "No"
                if internet == "No":
                    payload.update(dict.fromkeys(ADD_ONS, "No internet service"))
                status, data = predict(payload)
                self.assertEqual(status, 200, data)
                self.assertTrue(0 <= data["probability"] <= 1)
