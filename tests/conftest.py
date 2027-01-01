"""No project test may use the network. Importing the plugin blocks it."""

import scripts.cases.pytest_plugins.no_network  # noqa: F401
