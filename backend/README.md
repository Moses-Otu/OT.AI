# Overtime Intelligence backend

This holds the database tables and the loader that fills them from customer files. There is no API, screen or background worker yet. The design is in [`docs/`](../docs/architecture/system-architecture.md).

## Load the sample data

You need Docker and Python 3.12 or later. From this folder:

```bash
docker compose up -d --wait
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
python -m app.sample_data
```

The last command creates a fictional customer, loads the [synthetic files](../docs/examples/synthetic-data/README.md) and prints how many rows were loaded and held. To start again, run `docker compose down -v` and repeat from the first line.

## Run the tests

```bash
pytest
```

The tests use the same database server, but create their own database and delete it afterwards.

## Find your way around

| Path | Holds |
| --- | --- |
| `migrations/versions/0001_first_tables.py` | The 36 tables |
| `migrations/versions/0002_security_and_views.py` | Customer separation, database roles and the report views |
| `app/modules/*/models.py` | The same tables as Python classes |
| `app/modules/transformation/service.py` | Loads one file version, start here |
| `app/modules/transformation/conversions.py` | The fixed list of conversions a mapping may use |
| `app/modules/transformation/entities.py` | Loads sites, departments, employees and staff number links |
| `app/modules/transformation/events.py` | Loads shifts, attendance, overtime, payroll and production |
| `app/sample_data.py` | The mappings a user would approve for the synthetic files |

To change a table, edit its model and run `alembic revision --autogenerate -m "what changed"`. Read the generated file before running it. A new table that holds customer data also needs a separation policy, and a test fails if it has none.

## Settings

| Variable | Default |
| --- | --- |
| `OTI_DATABASE_URL` | The `oti_api` login on the local container. It owns no tables, so customer separation applies to it |
| `OTI_MIGRATION_DATABASE_URL` | The `oti_owner` login, used only for migrations |
| `OTI_FILE_STORAGE_DIR` | `var/files` |

The default passwords are for the local container only.

## Not built yet

- Profiling and mapping suggestions. Their tables exist but nothing fills them.
- Screens to approve mappings and resolve held rows. `app/sample_data.py` stands in for approval.
- Choosing between two datasets that describe the same employee. The most recent load wins for now, and `attribute_priority` is not used.
- Payments to someone who left before the pay period started. Those rows are held as `unknown_employee`.
