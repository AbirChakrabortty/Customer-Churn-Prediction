"""Browser regression tests. See README for the optional Playwright installation."""
import os
import unittest
from playwright.sync_api import sync_playwright, expect
from tests.server import local_server
from fastapi_app import ADD_ONS, encoders


class FormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.url = cls.enterClassContext(local_server())
        engine = cls.enterClassContext(sync_playwright())
        cls.browser = engine.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = p = self.browser.new_page(viewport={"width":1280, "height":960})
        self.addCleanup(p.close)
        self.errors = []
        p.on("pageerror", lambda e: self.errors.append(str(e)))
        p.set_default_timeout(4000)
        p.goto(self.url + "/classic")
        self.result = p.locator("#resultContainer")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def example(self):
        self.page.click("#sample")
        self.page.click("#predictBtn")
        expect(self.result).to_be_visible()
        expect(self.page.locator("#predictionResult")).to_have_text("No Churn")
        expect(self.page.locator("#probabilityResult")).to_have_text("25.50%")

    def test_dropdowns_and_example(self):
        for name, encoder in encoders.items():
            choices = self.page.locator(f"#{name} option").all_text_contents()
            self.assertEqual(set(choices), set(encoder.classes_))
        self.example()
        if os.getenv("FORM_PREVIEW"):
            self.page.screenshot(path=os.getenv("FORM_PREVIEW"), full_page=True)

    def test_reset_after_success_and_services_off(self):
        p = self.page
        self.example()
        p.select_option("#InternetService", "No")
        expect(self.result).to_be_hidden()
        for name in ADD_ONS:
            expect(p.locator("#"+name)).to_be_disabled()
            expect(p.locator("#"+name)).to_have_value("No internet service")
        expect(p.locator("#MultipleLines")).to_be_disabled()
        with p.expect_response("**/predict") as response:
            p.click("#predictBtn")
        self.assertEqual(response.value.status, 200)
        expect(self.result).to_be_visible()
        p.click("#resetBtn")
        expect(self.result).to_be_hidden()
        for name in (*ADD_ONS, "MultipleLines"):
            expect(p.locator("#"+name)).to_be_enabled()
            expect(p.locator("#"+name)).to_have_value("Yes")
        for name in ("tenure", "MonthlyCharges", "TotalCharges"):
            expect(p.locator("#"+name)).to_have_value("")

    def test_toggle_services_back_on(self):
        p = self.page
        p.click("#sample")
        p.select_option("#InternetService", "No")
        p.select_option("#InternetService", "Fiber optic")
        p.select_option("#PhoneService", "Yes")
        for name in (*ADD_ONS, "MultipleLines"):
            expect(p.locator("#"+name)).to_be_enabled()
            expect(p.locator("#"+name)).to_have_value("No")
            expect(p.locator("#"+name+" option").last).to_be_disabled()
        p.click("#predictBtn")
        expect(self.result).to_be_visible()

    def test_invalid_inputs_and_reset(self):
        p = self.page
        self.example()
        for name, value in (("tenure", "-1"), ("tenure", "2.5"), ("MonthlyCharges", "-1"),
                            ("TotalCharges", ""), ("TotalCharges", "0.001")):
            p.fill("#"+name, value)
            p.click("#predictBtn")
            expect(p.locator("#"+name)).to_have_attribute("aria-invalid", "true")
            expect(self.result).to_be_hidden()
            p.click("#resetBtn")
            expect(p.locator("#error")).to_be_empty()
            expect(p.locator("[aria-invalid=true]")).to_have_count(0)
            p.click("#sample")

    def test_failed_submission_clears_old_result(self):
        p = self.page
        self.example()
        p.route("**/predict", lambda route: route.fulfill(status=422, json={
            "detail":[{"loc":["body","Contract"], "msg":"Unknown contract"}]}), times=1)
        p.click("#predictBtn")
        expect(p.locator("#Contract-error")).to_have_text("Unknown contract")
        expect(self.result).to_be_hidden()
        expect(p.locator("#probabilityResult")).to_be_empty()
        self.example()
        p.route("**/predict", lambda route: route.abort(), times=1)
        p.click("#predictBtn")
        expect(p.locator("#error")).to_contain_text("Could not reach")
        expect(self.result).to_be_hidden()
        expect(p.locator("#predictBtn")).to_be_enabled()

    def test_reset_during_prediction(self):
        p = self.page
        held = []
        p.route("**/predict", lambda route: held.append(route), times=1)
        p.click("#sample")
        with p.expect_request("**/predict"):
            p.click("#predictBtn")
        expect(p.locator("#predictBtn")).to_be_disabled()
        p.click("#resetBtn")
        held[0].fulfill(json={"prediction":"Churn", "probability":1})
        expect(p.locator("#predictBtn")).to_be_enabled()
        expect(self.result).to_be_hidden()
        self.example()

    def test_mobile(self):
        p = self.page
        p.set_viewport_size({"width":360, "height":760})
        self.example()
        self.assertLessEqual(p.locator("main").bounding_box()["width"], 360)
        self.assertLessEqual(p.locator("body").evaluate("e => e.scrollWidth"), 360)
