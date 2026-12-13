"""SQL guard: text in, one read-only query with a row limit out, or a rejection."""

from bibuilder.modules.sqlguard._guard import GuardedQuery, guard

__all__ = ["GuardedQuery", "guard"]
