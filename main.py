import calendar
import os
import time

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Locator,
    Page,
    Playwright,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from fake_data import generate_fake_data

TIMEOUT_MULTIPLIER = 1


class AccGen:
    def __init__(self, headless=False):
        self.headless = headless
        self.playwright: Playwright | None = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

    def require_page(self) -> Page:
        if self.page is None:
            raise RuntimeError("Browser page is not initialized. Call open_signup_page() first.")
        return self.page

    def open_signup_page(self):
        if self.playwright is None:
            self.playwright = sync_playwright().start()

        if self.browser is None:
            self.browser = self.playwright.chromium.launch(
                headless=self.headless,
                args=["--lang=en"],
            )

        if self.context is None:
            self.context = self.browser.new_context(locale="en-US")

        if self.page is None or self.page.is_closed():
            self.page = self.context.new_page()
            self.page.set_default_timeout(10_000 * TIMEOUT_MULTIPLIER)

        page = self.require_page()
        page.goto("https://www.google.com")
        page.wait_for_timeout(2_000 * TIMEOUT_MULTIPLIER)
        page.goto("https://signup.live.com/signup")
        page.wait_for_timeout(2_000 * TIMEOUT_MULTIPLIER)

    def click_next_button(self, timeout=10 * TIMEOUT_MULTIPLIER):
        page = self.require_page()
        deadline = time.monotonic() + timeout
        last_error = None

        while time.monotonic() < deadline:
            locators = [
                page.locator('button[data-testid="primaryButton"]').first,
                page.locator('button[type="submit"]').first,
                page.locator("#nextButton").first,
                page.get_by_role("button", name="Next").first,
                page.get_by_role("button", name="Successivo").first,
                page.get_by_role("button", name="Avanti").first,
            ]

            for locator in locators:
                try:
                    self.click_element(locator, timeout=750 * TIMEOUT_MULTIPLIER)
                    print("click_next_button: clicked next button")
                    return
                except Exception as e:
                    last_error = e

            page.wait_for_timeout(250 * TIMEOUT_MULTIPLIER)

        raise RuntimeError("Unable to find a clickable Next button.") from last_error

    def find_first_visible(self, selectors, timeout=10 * TIMEOUT_MULTIPLIER) -> Locator:
        page = self.require_page()
        deadline = time.monotonic() + timeout
        last_error = None

        while time.monotonic() < deadline:
            for selector in selectors:
                locator = page.locator(selector).first
                try:
                    locator.wait_for(
                        state="visible",
                        timeout=750 * TIMEOUT_MULTIPLIER,
                    )
                    return locator
                except Exception as e:
                    last_error = e

            page.wait_for_timeout(250 * TIMEOUT_MULTIPLIER)

        raise RuntimeError(f"Unable to find a visible element for selectors: {selectors}") from last_error

    def click_element(self, element: Locator, timeout=2_000 * TIMEOUT_MULTIPLIER):
        element.scroll_into_view_if_needed(timeout=timeout)

        try:
            element.click(timeout=timeout)
        except Exception:
            element.click(timeout=timeout, force=True)

    def is_any_visible(self, selectors, timeout_ms=1_000 * TIMEOUT_MULTIPLIER):
        page = self.require_page()
        for selector in selectors:
            locator = page.locator(selector).first
            try:
                locator.wait_for(state="visible", timeout=timeout_ms)
                return True
            except PlaywrightTimeoutError:
                continue
        return False

    def select_dropdown_value(
        self,
        element_id,
        value,
        visible_text=None,
        timeout=10 * TIMEOUT_MULTIPLIER,
    ):
        page = self.require_page()
        value = str(value)
        visible_text = str(visible_text if visible_text is not None else value)
        dropdown = page.locator(f"#{element_id}").first

        dropdown.wait_for(state="visible", timeout=timeout * 1_000)
        tag_name = dropdown.evaluate("(element) => element.tagName.toLowerCase()")

        if tag_name == "select":
            dropdown.select_option(value=value)
            return

        dropdown.focus()
        try:
            dropdown.press("Enter")
        except Exception:
            self.click_element(dropdown)

        popup_id = dropdown.get_attribute("aria-controls")
        candidates = []
        active_listbox = page.get_by_role("listbox").last

        if popup_id:
            popup = page.locator(f"#{popup_id}")
            candidates.extend(
                [
                    popup.locator(f'[role="option"][data-value="{value}"]').first,
                    popup.locator(f'[role="option"][value="{value}"]').first,
                    popup.get_by_role("option", name=visible_text).first,
                    popup.get_by_text(visible_text, exact=True).first,
                ]
            )

        candidates.extend(
            [
                active_listbox.get_by_role("option", name=visible_text, exact=True).first,
                active_listbox.get_by_text(visible_text, exact=True).first,
                page.locator(f'[role="option"][data-value="{value}"]').first,
                page.locator(f'[role="option"][value="{value}"]').first,
                page.get_by_role("option", name=visible_text).first,
                page.get_by_text(visible_text, exact=True).first,
            ]
        )

        last_error = None
        for option in candidates:
            try:
                option.wait_for(
                    state="visible",
                    timeout=1_000 * TIMEOUT_MULTIPLIER,
                )
                option.click(timeout=1_000 * TIMEOUT_MULTIPLIER, force=True)
                return
            except Exception as e:
                last_error = e

        try:
            index = int(value)
        except ValueError as e:
            raise RuntimeError(
                f"Unable to choose dropdown value {value!r} for #{element_id}."
            ) from last_error or e

        dropdown.press("Home")
        for _ in range(max(index - 1, 0)):
            dropdown.press("ArrowDown")
        dropdown.press("Enter")

    def save_credentials(self, email, password):
        with open("generated.txt", "a") as f:
            if os.path.exists("generated.txt") and os.path.getsize("generated.txt") > 0:
                f.write("\n")
            f.write(f"Email: {email}\n")
            f.write(f"Password: {password}\n")
        print("Email and password saved to generated.txt")

    def try_fill_name_step(self, first_name, last_name, timeout=3 * TIMEOUT_MULTIPLIER):
        try:
            first_name_input = self.find_first_visible(
                [
                    "#firstNameInput",
                    "#FirstName",
                    "#FirstNameInput",
                    "#FirstNameInput_0",
                ],
                timeout=timeout,
            )
            last_name_input = self.find_first_visible(
                [
                    "#lastNameInput",
                    "#LastName",
                    "#LastNameInput",
                    "#LastNameInput_0",
                ],
                timeout=timeout,
            )
        except RuntimeError:
            return False

        first_name_input.fill(first_name)
        last_name_input.fill(last_name)
        self.click_next_button()
        return True

    def try_fill_birth_step(self, birth_date, timeout=3 * TIMEOUT_MULTIPLIER):
        page = self.require_page()
        birth_day_dropdown = page.locator("#BirthDayDropdown").first

        try:
            birth_day_dropdown.wait_for(state="visible", timeout=timeout * 1_000)
        except PlaywrightTimeoutError:
            return False

        self.select_dropdown_value(
            "BirthMonthDropdown",
            birth_date.month,
            calendar.month_name[birth_date.month],
            timeout=timeout,
        )
        self.select_dropdown_value(
            "BirthDayDropdown",
            birth_date.day,
            str(birth_date.day),
            timeout=timeout,
        )

        birth_year_input = self.find_first_visible(
            [
                'input[name="BirthYear"]',
                'input[aria-label="Birth year"]',
                "#BirthYear",
            ],
            timeout=timeout,
        )
        birth_year_input.fill(str(birth_date.year))
        self.click_next_button()
        return True

    def fill_signup_form(self):
        page = self.require_page()
        print("FillSignup")

        email_input = self.find_first_visible(
            ['input[type="email"]'],
            timeout=30 * TIMEOUT_MULTIPLIER,
        )
        email_input.click()
        print("Element found")

        login, password, first_name, last_name, birth_date = generate_fake_data()
        email = login + "@outlook.com"
        email_input.fill(email)
        self.click_next_button()

        password_input = self.find_first_visible(['input[type="password"]'])
        password_input.fill(password)
        self.click_next_button()

        try:
            page.locator("#PasswordError").wait_for(
                state="visible",
                timeout=2_000 * TIMEOUT_MULTIPLIER,
            )
            print("Password error appeared. Restarting the registration process ...")
            page.goto("https://signup.live.com/signup")
            return self.fill_signup_form()
        except PlaywrightTimeoutError:
            pass

        for _ in range(4):
            if self.is_any_visible(["#BirthMonthDropdown", "#BirthDayDropdown"]):
                if self.try_fill_birth_step(birth_date):
                    continue

            if self.is_any_visible(
                [
                    "#firstNameInput",
                    "#FirstName",
                    "#FirstNameInput",
                    "#FirstNameInput_0",
                ]
            ):
                if self.try_fill_name_step(first_name, last_name):
                    continue

            if self.try_fill_birth_step(birth_date):
                continue
            if self.try_fill_name_step(first_name, last_name):
                continue
            break

        try:
            page.locator('xpath=//label[contains(text(), "Phone number")]').first.wait_for(
                state="visible",
                timeout=10_000 * TIMEOUT_MULTIPLIER,
            )
            print("SMS verification required. Please change your proxy.")
            if self.browser is not None:
                self.browser.close()
            return
        except PlaywrightTimeoutError:
            pass

        print("Captcha handling has been removed from the script.")
        print("If a captcha appears, solve it manually in the open browser.")
        self.save_credentials(email, password)

    def create_account(self):
        self.open_signup_page()

        while True:
            try:
                self.fill_signup_form()
                break
            except PlaywrightTimeoutError:
                print("Timeout occurred. Restarting the account creation process ...")
                self.require_page().goto("https://signup.live.com/signup")
            except Exception as e:
                print(
                    f"An error occurred: {e}. Restarting the account creation process ..."
                )
                self.require_page().goto("https://signup.live.com/signup")


if __name__ == "__main__":
    acc_gen = AccGen()
    acc_gen.create_account()
