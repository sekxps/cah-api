# Adding a hospital API module

A module groups related services, such as reference data, outpatient care, pharmacy,
or departmental reports. Modules are registered in `app/api/v1/router.py`
and share application settings, database access, and authentication.

## Module structure

Create a package under `app/modules/<module_name>/`:

```text
app/modules/<module_name>/
  __init__.py
  router.py       # Endpoints and HTTP parameters
  schemas.py      # Request and response models
  repository.py   # Database queries and result mapping
  sql/            # Optional SQL files for larger queries
```

Use `app/modules/reference` as an example of a reference data API.
Use `app/modules/thai_medicine` for reports with multiple SQL processing stages.

## Routing and registration

Choose a module router prefix such as `/reference`, `/reports/opd`, or `/pharmacy`.
The central router adds `/api/v1`; do not repeat that prefix inside a module.
These example prefixes describe naming conventions, not currently available modules.

When the endpoints are implemented, import the router and add an entry to `MODULES`:

```python
from app.modules.opd.router import router as opd_router

# Add this entry to the MODULES tuple in app/api/v1/router.py.
ModuleRegistration(
    id="opd",
    name="Outpatient Care",
    description="Outpatient services and reports.",
    router=opd_router,
)
```

The same registry controls endpoint registration and the `/api/v1/modules` catalog.
Assign English `tags` and endpoint summaries to the module router, then add the tag
and its description to `openapi_tags` in `app/main.py`.

## Naming and language conventions

- Use English for code, comments, docstrings, API metadata, messages, and documentation.
- Use `snake_case` for Python identifiers, JSON fields, and machine-readable status codes.
- Use lowercase URL segments, with hyphens for multiple words, such as `thai-medicine`.
- Use concise English display labels, such as `Reference Data`.
- Return source database text as stored, preserving Unicode names and leading zeros in codes.
- Define response models and document filters, units, null handling, and aggregation rules.

## Shared components

- Settings and credentials: `app.core.config.Settings`, loaded from `.env`.
- Database access: inject `app.core.database.get_connection` with `Depends`.
- Authentication: the `/api/v1` router applies API key validation to all registered modules.
- Departmental date filters: reuse `app.common.schemas.ReportFilters` and
  `app.common.dependencies.report_filters` when their semantics match the module.
  For hospital-wide date-only reports, use `DateRangeFilters` and `date_range_filters` instead.
  Both enforce the configured maximum date range. Define module-specific schemas for other filters.
- Monetary fields: use `Decimal` to preserve precision.
- SQL: load larger queries with `importlib.resources.files` and bind parameters using
  SQLAlchemy `text`. Package data already includes `app/modules/*/sql/*.sql`.

Shared connections use read-only transactions. A write service needs a separately designed
authorization model, input validation, and transaction lifecycle.

## Validation

Add synthetic tests for calculations, query filters, empty results, and any domain-specific rules.
The shared tests check API key enforcement for every documented `/api/v1` endpoint.

```powershell
python -m pytest -q
python -m ruff check app tests
python -m ruff format --check app tests
```

Check that the module appears under the correct Swagger tag and that catalog paths match
registered routes. Verify SQL behavior against the target database using a limited data range
before enabling the new module.
