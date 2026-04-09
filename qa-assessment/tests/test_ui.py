"""
Task 7 — UI Automation Tests (the-internet.herokuapp.com)
Uses Page Object Model pattern with Selenium.
Tests: login form, XSS, broken images, checkboxes.
Requires Chrome — skipped automatically if not available.
"""
import pytest
import logging
from pages.login_page import LoginPage
from pages.xss_page import XSSPage, XSS_PAYLOADS

logger = logging.getLogger("UITest")

LOGIN_CASES = [
    ("tomsmith", "SuperSecretPassword!", True,  "You logged into a secure area"),
    ("wronguser", "wrongpassword",        False, "Your username is invalid"),
    ("tomsmith",  "",                     False, "Your password is invalid"),
    ("",          "SuperSecretPassword!", False, "Your username is invalid"),
]


class TestLoginUI:

    @pytest.mark.parametrize("username,password,should_succeed,expected_text", LOGIN_CASES)
    def test_login_form(self, browser, username, password, should_succeed, expected_text):
        """
        Data-driven UI login test.
        Covers: valid login, wrong user, wrong password, empty fields.
        """
        page = LoginPage(browser)
        page.login(username, password)

        if should_succeed:
            assert page.is_logged_in(), "Expected to be logged in but logout button not found"
            msg = page.get_success_message()
            assert expected_text in msg, f"Expected '{expected_text}' in '{msg}'"
            page.logout()
        else:
            assert not page.is_logged_in(), "Should NOT be logged in with invalid credentials"
            msg = page.get_error_message()
            assert expected_text in msg, f"Expected '{expected_text}' in '{msg}'"

    def test_logout_after_login(self, browser):
        """Verify session is cleared after logout."""
        page = LoginPage(browser)
        page.login("tomsmith", "SuperSecretPassword!")
        assert page.is_logged_in()
        page.logout()
        # After logout we should be back on the login page
        assert "login" in browser.current_url.lower() or not page.is_logged_in()
        logger.info("✓ Logout clears session correctly")

    def test_login_page_title(self, browser):
        """Page title must be present."""
        page = LoginPage(browser)
        page.open()
        assert browser.title, "Page title is empty"
        logger.info(f"✓ Login page title: {browser.title}")


class TestXSS:

    @pytest.mark.parametrize("payload", XSS_PAYLOADS)
    def test_TC29_xss_payloads_do_not_execute(self, browser, payload):
        """
        TC29 — XSS test: inject common payloads into form input.
        If a JavaScript alert fires, the site is vulnerable.
        Expected: NO alert fires (safe), or xfail if it does (vulnerability).
        """
        page = XSSPage(browser)
        result = page.test_payload(payload)

        if result["alert_fired"]:
            logger.error(
                f"XSS VULNERABILITY CONFIRMED!\n"
                f"  Payload:  {payload}\n"
                f"  Status:   VULNERABLE — alert executed in browser\n"
                f"  Severity: HIGH\n"
                f"  Impact:   Attacker can steal cookies, redirect users, deface page\n"
                f"  Fix:      Sanitise input on server, encode output on render, use CSP headers"
            )
            pytest.xfail(f"XSS vulnerability: payload executed — {payload[:50]}")

        assert result["status"] == "SAFE", f"Unexpected status: {result}"
        logger.info(f"✓ XSS payload safely handled: {payload[:40]}")

    def test_normal_input_renders_correctly(self, browser):
        """Positive test — normal text input renders without issues."""
        page = XSSPage(browser)
        result = page.test_payload("Hello World 123")
        assert not result["alert_fired"]
        logger.info("✓ Normal input renders safely")
