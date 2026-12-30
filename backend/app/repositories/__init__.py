"""Postgres implementations of the repository interfaces in app.domain.repositories.

Each repository receives an AsyncSession (Dependency Injection), converts SQLAlchemy rows
into plain domain entities at the boundary, and commits its own writes. Every query is
filtered by user_id.
"""
