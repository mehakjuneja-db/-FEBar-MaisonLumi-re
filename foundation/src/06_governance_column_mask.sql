-- Governance (run once): enforced Unity Catalog column mask on the vendor remit-to / bank (IBAN)
-- field. Non-privileged users see '****' + last 2 chars; the catalog owner and `admins` see the
-- full value, so the SDP pipeline (which runs as the owner) and the gold match are unaffected.
-- Applied to the SDP-managed materialized view silver.vendor_master.
--
-- Verify:  SELECT * FROM accord_febar_catalog.information_schema.column_masks WHERE table_name='vendor_master';

CREATE OR REPLACE FUNCTION accord_febar_catalog.silver.mask_remit(remit STRING)
  RETURNS STRING
  RETURN CASE
    WHEN is_account_group_member('admins') OR current_user() = 'mehak.juneja@databricks.com'
    THEN remit
    ELSE concat('****', right(remit, 2))
  END;

ALTER MATERIALIZED VIEW accord_febar_catalog.silver.vendor_master
  ALTER COLUMN remit_to SET MASK accord_febar_catalog.silver.mask_remit;
