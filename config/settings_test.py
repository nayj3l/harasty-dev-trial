from config.settings import *  # noqa: F403
from config.settings import INSTALLED_APPS

INSTALLED_APPS = [*INSTALLED_APPS, "tests.testapp"]

# Keep an exported AI_PROVIDER from changing test results.
AI_PROVIDER = "fake"
