"""The domain layer: plain data types, errors and repository interfaces.

Nothing here imports SQLAlchemy or FastAPI. Services depend on these abstractions; the
`app.repositories` package implements them for Postgres, and tests implement them in memory
(Dependency Inversion: high-level code owns the interface, low-level code plugs into it).
"""
