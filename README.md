# CAH Hospital API

A central hospital API built with Python and FastAPI. Shared configuration,
database connections, and authentication support independent service and reporting modules.

Available modules:

- **Reference Data**: hospital department codes and names from `kskdepartment`.
- **Thai Traditional Medicine** groups procedure activity, billing allocation, copay, and exclusions.
- **Pharmacy**: herbal medicine dispensing totals by drug and prescriber category.
- **Inpatient Care** groups IPD dashboard indicators by month and coverage.

Only implemented modules appear in `/api/v1/modules`. See [Adding a module](docs/adding-module.md)
to add outpatient, inpatient, or other hospital services, or extend the available modules.

## Requirements

- Python 3.11 or later.
- MySQL 8.0+ or MariaDB 10.2+ with common table expression (CTE) support.
- Access to the existing hospital database. The application does not create or alter its tables.

## Installation

Run these commands in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Edit `.env` with your database settings and set `API_KEY` to the generated secret.
Keep an existing `.env` when upgrading. Credentials must remain outside source control.
Use a database account with `SELECT` access only to the required tables.
Every database request runs in a read-only transaction; all current modules read data.

`DB_CHARSET` controls the client connection encoding. The default is `utf8mb4`.
Choose an encoding supported by the database and verify names are decoded correctly.
Passwords containing special characters do not require URL encoding in `DB_PASSWORD`.

## Running the server

Local development:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Network access:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Use `--reload` only during development. Open `http://<server-ip>:8000/docs` for Swagger UI.
`0.0.0.0` is the listening address; use the server's actual IP address in client URLs.
Use HTTPS through a reverse proxy when deploying the service.

## Authentication

Select **Authorize** in Swagger UI and enter the API key, or send the `X-API-Key` header.
Every `/api/v1` and `/api/v2` endpoint requires this header. `/health/ready` also requires authentication.
The current key grants access to all modules and departments; per-user and per-department
permissions are not implemented.

## API endpoints

| Method | Path | Description | API key |
|---|---|---|---|
| GET | `/` | Service name, version, and API links | No |
| GET | `/api/v1` | API version information | Yes |
| GET | `/api/v1/modules` | Available modules and endpoints | Yes |
| GET | `/api/v1/reference/departments` | Hospital department codes and names | Yes |
| GET | `/health` | Application health without a database query | No |
| GET | `/health/ready` | Database readiness using `SELECT 1` | Yes |
| GET | `/api/v1/reports/thai-medicine/summary` | Procedure, visit, patient, and base value totals | Yes |
| GET | `/api/v1/reports/thai-medicine/details` | Revenue allocation by provider, procedure, organ, and coverage | Yes |
| GET | `/api/v2/reports/thai-medicine/summary` | Thai procedure totals and all-service reconciliation | Yes |
| GET | `/api/v2/reports/thai-medicine/details` | Thai procedure billing allocation by provider, procedure, billing code, and coverage | Yes |
| GET | `/api/v2/reports/thai-medicine/copay` | UC and SSS visit counts and net fees | Yes |
| GET | `/api/v2/reports/thai-medicine/excluded-items` | Operation items outside the Thai procedure set | Yes |
| GET | `/api/v1/reports/pharmacy/herbal-medicines` | Herbal medicine dispensing by drug and prescriber category | Yes |
| GET | `/api/v1/reports/ipd/dashboard` | Monthly IPD cases, patient days, occupancy, Sum AdjRW, and CMI | Yes |
| GET | `/api/v1/reports/ipd/over-los` | Discharged stays above a minimum LOS, by AN | Yes |

Swagger groups endpoints under **API Directory**, **Reference Data**,
**Thai Traditional Medicine**, **Pharmacy**, **Inpatient Care**, and **Health**.

### Reference data

```powershell
$headers = @{ 'X-API-Key' = 'YOUR_API_KEY' }
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/modules' -Headers $headers
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/reference/departments' -Headers $headers
```

The department response has this structure:

```json
{
  "row_count": 1,
  "data": [{"code": "001", "name": "Department name from the database"}]
}
```

Codes preserve leading zeros and can be used as report `main_dep` values.
The endpoint returns all department records from `kskdepartment`, without filtering active status.

### Over-LOS

`GET /api/v1/reports/ipd/over-los?start_date=2025-10-01&end_date=2026-10-01&min_days=5`
uses the same API key and discharge date range as the dashboard. The end date is
exclusive. The optional nonnegative `min_days` defaults to zero. Only stays
strictly above this value are returned. LOS follows the dashboard fallback
rules and stays without usable dates or LOS are excluded.

The response contains `filters`, `row_count` and `data` with one row per AN.
In addition to the dashboard schema, verify `ipt.ward`, `ipt.drg`, `ipt.rw`
and `pttype.name` against the installed hospital database. Missing weights
remain null. The CMI service applies DRG-specific thresholds after retrieval.

### Inpatient dashboard

Request one date range per fiscal year to populate the three-year comparison. For Buddhist
fiscal year `Y`, use October 1 of Gregorian year `Y - 544` as the inclusive start date
and October 1 of Gregorian year `Y - 543` as the exclusive end date. The shared
`MAX_REPORT_DAYS` limit applies. `beds` is a positive integer with a default of 120.

```powershell
$headers = @{ 'X-API-Key' = 'YOUR_API_KEY' }
$query = 'start_date=2025-10-01&end_date=2026-10-01&beds=120'
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/reports/ipd/dashboard?$query" -Headers $headers
```

The response includes `filters`, `row_count`, an overall `summary`, and one entry in
`data` for each calendar month in the range, including empty months. Each entry
contains `fiscal_year` in Buddhist Era, `month` from 1 to 12, the inclusive
`start_date`, the exclusive `end_date`, and `stats`. Both `stats` and `summary`
contain `calendar_days`, `bed_occupancy_rate`, hospital-wide `totals`, and
`schemes` keyed by `UCS`, `OFC`, `SSS`, `LGO`, `PAY`, and `OTH`.
Partial months use only the calendar days in the requested range.

- `cases` counts inpatient stays by `ipt.dchdate`. `adj_rw` sums `ipt.adjrw`,
  treating missing weights as zero.
- `patient_days` sums `an_stat.los` for those discharges. When LOS is missing or
  negative, it uses the admission and discharge dates, counting same-day stays
  as one day and missing or reversed dates as zero. The full stay is assigned
  to the discharge month.
- `cmi` divides Sum AdjRW by cases. `average_length_of_stay` divides patient days
  by cases. Both are zero when there are no cases.
- `bed_occupancy_rate` is hospital-wide patient days × 100 ÷ (beds × calendar days).
  This calculation follows the dashboard's discharge-based method. An ongoing stay
  contributes to this indicator in its discharge month.
- Coverage uses `ipt.pttype` and the linked `pttype` reference. The local self-pay
  combination `A1` / `9100` with HIPDATA `A1` or `SSS` maps to `PAY`.
  Other `A1` and `A9` groups and standard codes `6100`, `8100`, `8301`, and `8400`
  map to `OTH`. The remaining groups use HIPDATA, with `WEL` grouped under `UCS`,
  `SSI` under `SSS`, and unmatched codes under `OTH`.

The dashboard can index the returned rows by `fiscal_year` and `month`.
Map `stats.calendar_days` to `daysInMonth` and `stats.totals` fields `cases`,
`patient_days`, and `adj_rw` to `totalCases`, `totalPatientDays`, and `totalAdjRw`.
Within each scheme, use `adj_rw` for `adjRw` and `patient_days` for `patientDays`.
All metric values are JSON numbers.

### Thai traditional medicine reports (v1)

Both reports accept the same query parameters:

| Parameter | Type | Meaning |
|---|---|---|
| `start_date` | Date | Inclusive start date in Gregorian `YYYY-MM-DD` format |
| `end_date` | Date | Exclusive end date; must be after `start_date` |
| `main_dep` | String | Department code, preserving leading zeros, such as `001` |

The default maximum date range is 366 days, configurable with `MAX_REPORT_DAYS`.
For January 2026, use `2026-01-01` through `2026-02-01`.

```powershell
$headers = @{ 'X-API-Key' = 'YOUR_API_KEY' }
$query = 'start_date=2026-01-01&end_date=2026-02-01&main_dep=001'
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/reports/thai-medicine/summary?$query" -Headers $headers
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/reports/thai-medicine/details?$query" -Headers $headers
```

Example summary with synthetic values:

```json
{
  "filters": {"start_date": "2026-01-01", "end_date": "2026-02-01", "main_dep": "001"},
  "data": {
    "total_procedures": 9,
    "total_visits": 7,
    "total_patients": 6,
    "base_value": "850.00"
  }
}
```

Details return `filters`, `row_count`, and a `data` array. Each row includes provider,
procedure, organ, billing code, coverage, procedure/visit/patient counts, base value,
allocated revenue, issue count, and allocation status. All groups are returned without pagination.
Monetary values use `Decimal` and are serialized as JSON strings to preserve precision.
Allocated revenue is rounded to two decimal places in SQL. Rounding individual groups
can introduce a small difference from the original billed total.

### Organ breakdown

Version 0.5.0 adds `organ_id` and `organ_name` to the existing details endpoint.
Rows are grouped by provider, procedure, organ, billing code, and coverage.
The summary endpoint retains its original totals and response fields.

`organ_id` preserves the source `health_med_organ_id`, including distinct zero and null values.
Organ names come from the `health_med_organ` lookup table:

- ID zero uses `Unspecified organ code`, even if a lookup record exists for zero.
- A null ID, missing lookup record, or null lookup name uses `Organ not found`.
- Other names retain their original database text.

The allocation denominator remains the total base value for the entire `(vn, billing_icode)`
package across all organs and procedures. Adding organ groups does not allocate the full bill
again to each organ. Distinct visit and patient counts are calculated within each group.
Splitting groups may introduce small differences in summed rounded revenue;
the underlying allocation formula is unchanged.
Results are ordered by allocated revenue descending, then provider, procedure, and organ name.

### Allocation status and language

API descriptions, module names, generated messages, fallback labels, and documentation use English.
Machine-readable `allocation_status` values are:

- `allocated`: every procedure in the group was allocated successfully.
- `requires_review`: at least one procedure in the group requires review; see `issue_count`.

Missing provider and procedure names use `Unspecified provider` and `Unspecified procedure`.
Names originating in the hospital database, including Thai names, are returned as stored.
The API does not translate or modify those source records.

### Thai traditional medicine reports (v2)

Send Gregorian `start_date` and `end_date` in `YYYY-MM-DD` format. Both dates are inclusive,
so the same start and end date selects one day. The range is limited by `MAX_REPORT_DAYS`
(366 by default). Set `main_dep` to the exact department code from `ovst.main_dep`,
preserving leading zeros. Omit it or leave it blank for all departments. The date filter
uses `health_med_service.service_date` and includes services linked to inpatient visits.

```powershell
$headers = @{ 'X-API-Key' = 'YOUR_API_KEY' }
$query = 'start_date=2026-01-01&end_date=2026-01-31&main_dep=001'
Invoke-RestMethod "http://127.0.0.1:8000/api/v2/reports/thai-medicine/copay?${query}&scope=thai_items" -Headers $headers
```

- `summary` returns a `data` object with counts, procedure minutes, and base values for
  the selected Thai procedure items. The `all_*` fields include all services in the filter,
  including services with no operation. `unmatched_services` counts services with no
  matching visit record. `all_procedures` equals `total_procedures + excluded_procedures`.
- `details` returns a row per provider, procedure, billing code, and coverage group.
  The billed amount is allocated across all operations sharing that visit and billing code,
  including operations outside the report dates and Thai procedure set. `issue_count`
  counts operations with a missing visit number, billing code, or bill, or a package
  weight of zero or less.
- `copay` defaults to `scope=thai_items`, which requires at least one selected Thai
  procedure on an eligible service. Use `scope=all_services` to include services with
  any or zero operations. The report nets billing item `3002645` per visit before grouping
  UC and SSS into positive and non-positive payment groups. `data` has four rows and
  `summary` has the combined figures, with distinct patients counted across groups.
  `avg_fee_per_visit` is null for an empty group.
- `excluded-items` groups operations outside the Thai item set by operation and type,
  including null operation IDs.

Each response returns the applied `filters`. List responses include `row_count`.
Monetary amounts and fee quantities are serialized as decimal strings.

Version 0.3.0 changes allocation status values and fallback labels to English.
Existing endpoint URLs and numeric calculations remain the same.
Clients comparing status strings should use the codes listed above.

## Report calculations

The following calculation rules apply to the Thai traditional medicine procedure reports.
For pharmacy report rules and response fields, see [Herbal medicine dispensing](docs/herbal-medicines.md).

- Include only visits matching `ovst.main_dep` with `an` equal to `NULL` or an empty string.
- Filter services using `hms.service_date` and billing using `ovst.vstdate`.
  A service and its visit date in different periods can result in no matching bill.
- Map procedure IDs 8/9 to billing code `3002651`, 7 to `3002653`, and 10 to `3002654`.
  Other procedures use the trimmed `service_icode`.
- Aggregate bills by `(vn, icode)` before joining to avoid duplicating billed amounts.
- Allocate revenue by each group's share of base value within `(vn, billing_icode)`,
  with one shared denominator across every procedure and organ in that package.
- Count procedures with unsuccessful allocation in `issue_count`, using the supplied SQL rules.
- Visit and patient counts are distinct within each detail group. Summing them across groups
  does not produce the overall distinct visit or patient total.
- `base_value` is the procedure base value. `allocated_revenue` derives from
  `opitemrece.sum_price`; neither field represents confirmed cash receipts.

## Errors and data handling

SQLAlchemy binds parameters instead of interpolating client input into SQL.
An empty result returns zero summary totals or an empty details array.

| HTTP status | Meaning |
|---|---|
| `401` | Missing or invalid API key |
| `422` | Invalid query parameters or date range |
| `503` | Database unavailable or a database request failed |

Database errors do not expose SQL or connection credentials. Responses include
`Cache-Control: no-store`.

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m ruff format --check app tests
```

Automated tests execute the report SQL against synthetic SQLite data to check counting,
date boundaries, revenue allocation, missing data, authentication, and error responses.
Database-specific behavior and performance must also be checked on MySQL or MariaDB.
Use `/health/ready` to verify connectivity and compare reports with the source SQL.

Before adding indexes, inspect existing indexes and use `EXPLAIN` on a reporting or test database.
Relevant columns include `health_med_service(service_date, vn)`,
`health_med_service_operation(health_med_service_id)`, `ovst(vn)`,
`ovst(main_dep, vstdate)`, and `opitemrece(vn, icode)`.
The application does not create indexes automatically.

## Project structure

```text
app/
  main.py                     # Application factory, lifecycle, and error handler
  core/
    config.py                 # Environment settings
    database.py               # Connection pool and read-only transactions
    security.py               # Shared API key authentication
  common/
    schemas.py                # Shared report filters
    dependencies.py           # Report date range validation
  api/
    health.py                 # Health and readiness endpoints
    schemas.py                # Service and catalog models
    v1/router.py              # Module registry and /api/v1 authentication
  modules/
    reference/                # Shared reference data
    thai_medicine/            # Thai traditional medicine reports
      sql/                    # Summary and detail queries
    pharmacy/                 # Herbal medicine dispensing reports and SQL
    ipd/                      # Inpatient dashboard reports and SQL
docs/adding-module.md          # Module development guide
docs/herbal-medicines.md        # Herbal medicine filters, fields, and classification rules
tests/                        # Synthetic fixtures and automated tests
```

## References

- [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/)
- [SQLAlchemy bound parameters](https://docs.sqlalchemy.org/en/20/core/sqlelement.html#sqlalchemy.sql.expression.text)
- [MySQL CTEs](https://dev.mysql.com/doc/refman/8.0/en/with.html)
- [MariaDB WITH](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/common-table-expressions/with)
