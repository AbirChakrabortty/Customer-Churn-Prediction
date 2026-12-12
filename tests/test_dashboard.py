"""End-to-end checks for the ChurnScope dashboard and its FastAPI connection."""
import json
import os
from pathlib import Path
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from playwright.sync_api import expect, sync_playwright
from tests.server import local_server
from fastapi_app import ADD_ONS

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "sample.json").read_text())


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.url = cls.enterClassContext(local_server())
        engine = cls.enterClassContext(sync_playwright())
        cls.browser = engine.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = p = self.browser.new_page(viewport={"width":1360, "height":925})
        self.addCleanup(p.close)
        self.errors = []
        self.requests = []
        p.on("pageerror", lambda exc: self.errors.append(str(exc)))
        p.on("request", lambda req: self.requests.append(req))
        p.set_default_timeout(4500)
        p.goto(self.url)
        self.score("37%")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def score(self, value):
        expect(self.page.locator("#value")).to_have_text(value)
        expect(self.page.locator("#status")).to_have_text("Live")

    def example(self, title):
        self.page.click("#exampleBtn")
        self.page.get_by_role("button", name=title).click()

    def test_calls_python_and_keeps_model_private(self):
        posts = [r for r in self.requests if r.method == "POST"]
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0].url, self.url + "/predict?compare=true")
        self.assertEqual(set(posts[0].post_data_json), set(SAMPLE))
        self.assertTrue(all(req.url.startswith(self.url) for req in self.requests))
        for name in ["best_model.pkl", "encoder.pkl", "scaler.pkl", "static/forest.bin",
                     "static/model.mjs", "static/best_model.pkl", "fastapi_app.py"]:
            with self.assertRaises(HTTPError) as error:
                urlopen(self.url + "/" + name)
            self.assertEqual(error.exception.code, 404)
        with urlopen(self.url + "/health") as response:
            self.assertEqual(json.load(response), {"status":"ok"})
        if os.getenv("PREVIEW_DIR"):
            self.page.screenshot(path=os.getenv("PREVIEW_DIR") + "/desktop.png", full_page=True)

    def test_original_sample_and_all_contracts(self):
        with self.page.expect_response("**/predict?compare=true") as reply:
            self.example("New subscriber")
        self.assertEqual(reply.value.request.post_data_json, SAMPLE)
        self.assertEqual(reply.value.json(), {"prediction":"No Churn", "probability":0.255,
            "contracts":{"Month-to-month":0.255, "One year":0.21, "Two year":0.145}})
        self.score("25.5%")
        for i, (plan, expected) in enumerate([("One year","21%"),("Two year","14.5%")], 1):
            self.page.locator(".bar").nth(i).click()
            self.score(expected)
            expect(self.page.locator("#Contract")).to_have_value(plan)
        self.page.click("#reset")
        self.score("37%")

    def test_other_profiles(self):
        self.example("Long-term subscriber")
        self.score("0.5%")
        self.example("New fiber household")
        self.score("94.5%")
        expect(self.page.locator("#verdict")).to_have_text("Likely to leave")
        self.example("Fiber subscriber")
        self.score("37%")

    def test_services_and_reset(self):
        p = self.page
        self.example("Phone only")
        p.click("#sTab")
        for field in ADD_ONS:
            expect(p.locator("#"+field)).to_be_disabled()
        with p.expect_response("**/predict?compare=true") as reply:
            p.select_option("#PhoneService", "No")
        self.assertEqual(reply.value.status, 200)
        self.assertEqual(reply.value.request.post_data_json["MultipleLines"], "No phone service")
        for field in ADD_ONS:
            self.assertEqual(reply.value.request.post_data_json[field], "No internet service")
        p.click("#reset")
        self.score("37%")
        p.click("#sTab")
        for field in (*ADD_ONS,"MultipleLines"):
            expect(p.locator("#"+field)).to_be_enabled()

    def test_failed_request_and_retry(self):
        p = self.page
        p.route("**/predict?compare=true", lambda route: route.abort(), times=1)
        p.fill("#tenure", "24")
        expect(p.locator("#problem")).to_be_visible()
        expect(p.locator("#value")).to_have_text("—")
        p.click("#retry")
        self.score("36.5%")

    def test_invalid_data_and_rapid_edits(self):
        p = self.page
        p.fill("#MonthlyCharges","-1")
        expect(p.locator("#value")).to_have_text("—")
        expect(p.locator("#MonthlyChargesError")).to_be_visible()
        p.fill("#MonthlyCharges","69.50")
        p.fill("#tenure","4.2")
        expect(p.locator("#tenureError")).to_be_visible()
        p.fill("#tenure","11")
        p.fill("#tenure","32")
        p.fill("#tenure","12")
        self.score("37%")
        expect(p.locator("#tenureError")).to_be_empty()

    def test_personal_and_billing_inputs(self):
        p = self.page
        p.click("#pTab")
        with p.expect_response("**/predict?compare=true") as reply:
            p.select_option("#SeniorCitizen", "1")
        self.assertEqual(reply.value.request.post_data_json["SeniorCitizen"], 1)
        p.click("#bTab")
        with p.expect_response("**/predict?compare=true") as reply:
            p.get_by_role("switch").click()
        self.assertEqual(reply.value.request.post_data_json["PaperlessBilling"], "No")

    def test_mobile(self):
        p = self.page
        p.set_viewport_size({"width":360, "height":760})
        self.example("New subscriber")
        self.score("25.5%")
        self.assertLessEqual(p.locator("body").evaluate("e => e.scrollWidth"), 360)
        if os.getenv("PREVIEW_DIR"):
            p.screenshot(path=os.getenv("PREVIEW_DIR") + "/mobile.png", full_page=True)

    def test_in_flight_reset(self):
        p = self.page
        held = []
        p.route("**/predict?compare=true", lambda route: held.append(route), times=1)
        with p.expect_request("**/predict?compare=true"):
            p.fill("#tenure", "24")
        expect(p.locator("#status")).to_have_text("Updating")
        p.click("#reset")
        held[0].fulfill(json={"prediction":"Churn","probability":1,
                              "contracts":{"Month-to-month":1,"One year":1,"Two year":1}})
        self.score("37%")
