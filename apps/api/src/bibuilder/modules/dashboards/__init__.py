"""Dashboards: saved charts that rerun on current data each time they are opened."""

from bibuilder.modules.dashboards._router import router
from bibuilder.modules.dashboards._service import give_ownerless_to, using_connection

__all__ = ["give_ownerless_to", "router", "using_connection"]
