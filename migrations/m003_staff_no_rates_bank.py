"""
Per-owner staff numbers, customer-wise fixed rates for the FAT/SNF system,
and customer bank name / branch.

Additive and re-runnable, like 001/002:

* staff.staff_no: the staff ID shown to the owner. `staff.id` stays the
  global primary key (milk entries, sessions and audit rows point at it), so
  nothing that references a staff member changes. Existing staff are
  numbered 1, 2, 3... per owner in their original creation order, and a
  UNIQUE (owner_id, staff_no) index keeps every owner's sequence separate.
* vendor_milk_rates.calc_mode: the same customer-wise rate table now serves
  both systems. Existing rows are 'general' (the simple system), so FAT/SNF
  pricing does not change until the owner sets a FAT/SNF customer rate.
* fat_snf_milk_collection.chart_id becomes NULL-able: an entry priced by a
  customer's fixed rate does not need a rate chart.
* vendors.bank_name / vendors.branch_name for the Customer Details report.
"""
from migrations.runner import Step

VERSION = "003"
DESCRIPTION = "Per-owner staff numbers, FAT/SNF customer-wise rates, customer bank name/branch"


def _col(table, column, ddl):
    return Step(
        description=f"add {table}.{column}",
        sql=f"ALTER TABLE `{table}` ADD COLUMN {ddl}",
        applied=lambda s: s.column_exists(table, column),
    )


STEPS = [
    # ---------------------------------------------------------------
    # Staff numbers per owner
    # ---------------------------------------------------------------
    _col("staff", "staff_no", "`staff_no` int DEFAULT NULL AFTER `owner_id`"),
    Step(
        description="number existing staff 1..n per owner (creation order)",
        sql="""UPDATE `staff` s
JOIN (
  SELECT id, ROW_NUMBER() OVER (PARTITION BY owner_id ORDER BY id) AS rn
  FROM `staff`
) n ON n.id = s.id
SET s.staff_no = n.rn
WHERE s.staff_no IS NULL""",
        applied=lambda s: (s.column_exists("staff", "staff_no") and
                           s.count("SELECT COUNT(*) FROM staff WHERE staff_no IS NULL") == 0),
    ),
    Step(
        description="index staff.uq_staff_owner_no",
        sql="ALTER TABLE `staff` ADD UNIQUE INDEX `uq_staff_owner_no` (`owner_id`, `staff_no`)",
        applied=lambda s: s.index_exists("staff", "uq_staff_owner_no"),
    ),

    # ---------------------------------------------------------------
    # Customer-wise rates for the FAT/SNF system (same table)
    # ---------------------------------------------------------------
    _col("vendor_milk_rates", "calc_mode",
         "`calc_mode` enum('general','fat_snf') NOT NULL DEFAULT 'general'"),
    Step(
        description="index vendor_milk_rates.idx_vendor_rates_mode",
        sql="ALTER TABLE `vendor_milk_rates` ADD INDEX `idx_vendor_rates_mode` "
            "(`user_id`, `calc_mode`, `vendor_id`, `date_from`)",
        applied=lambda s: s.index_exists("vendor_milk_rates", "idx_vendor_rates_mode"),
    ),
    Step(
        description="allow fat_snf_milk_collection.chart_id NULL (fixed customer rate)",
        sql="ALTER TABLE `fat_snf_milk_collection` MODIFY `chart_id` int unsigned DEFAULT NULL",
        applied=lambda s: s.count(
            "SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = 'fat_snf_milk_collection' AND COLUMN_NAME = 'chart_id' "
            "AND IS_NULLABLE = 'YES'") == 1,
    ),

    # ---------------------------------------------------------------
    # Customer bank name and branch
    # ---------------------------------------------------------------
    _col("vendors", "bank_name", "`bank_name` varchar(100) DEFAULT NULL"),
    _col("vendors", "branch_name", "`branch_name` varchar(100) DEFAULT NULL"),
]
