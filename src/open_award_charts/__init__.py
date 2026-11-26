"""Open award charts: a sourced dataset of airline award charts, a calculator and an MCP server."""

__version__ = "0.1.0"

from .calculator import price_route, value_per_point  # noqa: E402
from .charts import load_programs  # noqa: E402

__all__ = ["__version__", "load_programs", "price_route", "value_per_point"]
