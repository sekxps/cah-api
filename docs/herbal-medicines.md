# Herbal medicine dispensing report

`GET /api/v1/reports/pharmacy/herbal-medicines`

Requires the `X-API-Key` header. This report implements the supplied herbal medicine SQL
with English field names and bound date parameters.

## Filters

| Parameter | Required | Description |
|---|---|---|
| `start_date` | Yes | Inclusive visit date in Gregorian `YYYY-MM-DD` format |
| `end_date` | Yes | Exclusive visit date; must be after `start_date` |

The default maximum range is 366 days, controlled by `MAX_REPORT_DAYS`.
The report covers all departments. It does not accept a `main_dep` filter or apply an admission-status
filter. Only dispensing rows joined to an existing `ovst.vn` are included.

Example for October 2026:

```powershell
$headers = @{ 'X-API-Key' = 'YOUR_API_KEY' }
$query = 'start_date=2026-10-01&end_date=2026-11-01'
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/reports/pharmacy/herbal-medicines?$query" -Headers $headers
```

## Response fields

The response contains `filters`, `row_count`, and a `data` array, with one row per
drug code and drug name. Rows are ordered by `total_amount` descending.
All groups are returned without pagination.

| Field | Meaning |
|---|---|
| `drug_code` | Source `opitemrece.icode` |
| `drug_name` | Source `drugitems.name`; null if no matching name is available |
| `dispensing_count` | Number of dispensing rows (`COUNT(*)`) |
| `visit_count` | Distinct visit numbers within this drug group |
| `total_quantity` | Sum of quantity, treating null as zero |
| `average_unit_price` | Unweighted average of non-null row unit prices, rounded to two decimals |
| `total_amount` | Sum of dispensing amounts, treating null as zero |
| `physician_dispensing_count` | Number of dispensing rows classified as physician |
| `physician_quantity` | Quantity classified as physician |
| `nurse_dispensing_count` | Number of dispensing rows classified as nurse |
| `nurse_quantity` | Quantity classified as nurse |
| `thai_medicine_dispensing_count` | Number of dispensing rows classified as Thai medicine |
| `thai_medicine_quantity` | Quantity classified as Thai medicine |

Quantities and monetary values are JSON strings backed by `Decimal`.
`average_unit_price` is null if all unit prices in the group are null.
Negative quantities and amounts retain their source signs, as in the supplied SQL.
Quantities remain in the source drug units; the report does not convert units or pack sizes.
Drug names retain their original database text, including Unicode names.

Example using synthetic values:

```json
{
  "filters": {"start_date": "2026-10-01", "end_date": "2026-11-01"},
  "row_count": 1,
  "data": [
    {
      "drug_code": "1590034",
      "drug_name": "Herb A",
      "dispensing_count": 6,
      "visit_count": 2,
      "total_quantity": "9.00",
      "average_unit_price": "30.00",
      "total_amount": "190.00",
      "physician_dispensing_count": 2,
      "physician_quantity": "3.00",
      "nurse_dispensing_count": 1,
      "nurse_quantity": "3.00",
      "thai_medicine_dispensing_count": 1,
      "thai_medicine_quantity": "2.00"
    }
  ]
}
```

## Classification and query scope

Classification follows this priority, matching the supplied CASE expression:

1. **Thai medicine**: `opitemrece.doctor` is `238`, `0268`, `0269`, or `0270`,
   regardless of license, position, or active status.
2. **Nurse**: `doctor.position_id` is 5, 42, or 43, regardless of active status or license.
3. **Physician**: `doctor.licenseno` starts with the hospital's Thai license marker
   `U+0E27` and `doctor.active` is `Y`.
4. **Unclassified**: every other prescriber, including missing doctor records.

Overall totals include unclassified prescribers. Only the three requested categories have separate
columns, so their counts and quantities may not add up to the overall totals.
Average unit price is not weighted by quantity. Distinct visits are calculated per drug;
summing visit counts across drugs does not give a hospital-wide distinct visit count.

The report uses the exact 35 drug codes from the supplied query. The complete list is in
[herbal_medicines.sql](../app/modules/pharmacy/sql/herbal_medicines.sql).
The report filters `ovst.vstdate`, not a dispensing timestamp, and preserves the original joins.
`total_amount` represents recorded dispensing value from `opitemrece.sum_price`, not cash received.

No matching rows return `{"filters": {...}, "row_count": 0, "data": []}`.
Invalid filters return `422`; missing or invalid keys return `401`; database errors return `503`.
