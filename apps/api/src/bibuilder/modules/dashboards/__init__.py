"""Dashboards: saved charts that rerun on current data each time they are opened."""

from bibuilder.modules.dashboards._router import router
from bibuilder.modules.dashboards._service import using_connection

__all__ = ["router", "using_connection"]
