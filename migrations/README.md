# Migrations

Place numbered SQL migration files here, e.g. `0001_initial.sql`, `0002_add_index.sql`.
Run with:

    python scripts/migrate.py

The runner tracks applied versions in the `schema_migrations` table and is idempotent.