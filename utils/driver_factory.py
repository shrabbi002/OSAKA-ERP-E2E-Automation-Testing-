"""Creates browsers. Selenium Manager (built into Selenium 4) finds the driver."""
from selenium import webdriver

from config import settings


def create_driver():
    if settings.BROWSER in {"chrome", "edge"}:
        options = webdriver.ChromeOptions() if settings.BROWSER == "chrome" else webdriver.EdgeOptions()
        if settings.HEADLESS:
            options.add_argument("--headless=new")
        options.add_argument(f"--window-size={settings.WINDOW_SIZE}")
        options.add_argument("--disable-notifications")
        options.add_experimental_option("prefs", {
            "credentials_enable_service": False,
            "profile.password_manager_enabled": False,
            "profile.password_manager_leak_detection": False,
        })
        logging_key = "goog:loggingPrefs" if settings.BROWSER == "chrome" else "ms:loggingPrefs"
        options.set_capability(logging_key, {"browser": "ALL"})
        cls = webdriver.Chrome if settings.BROWSER == "chrome" else webdriver.Edge
    elif settings.BROWSER == "firefox":
        options = webdriver.FirefoxOptions()
        if settings.HEADLESS:
            options.add_argument("-headless")
        width, height = settings.WINDOW_SIZE.split(",")
        options.add_argument(f"--width={width}")
        options.add_argument(f"--height={height}")
        cls = webdriver.Firefox
    else:
        raise settings.ConfigError(f"Unsupported BROWSER: {settings.BROWSER!r}")
    driver = cls(options=options)
    driver.set_page_load_timeout(settings.PAGE_LOAD_TIMEOUT)
    return driver


def browser_label(driver):
    caps = driver.capabilities
    return f"{caps.get('browserName', '?')} {caps.get('browserVersion', '?')}"


def console_errors(driver):
    """SEVERE browser console entries since the last call. Firefox does not expose them."""
    if settings.BROWSER == "firefox":
        return []
    return [e["message"] for e in driver.get_log("browser") if e["level"] == "SEVERE"]
