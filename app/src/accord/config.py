"""Runtime config — everything resolved from env (set in app.yaml), never hardcoded in logic.

Defaults mirror the SLED demo env so local `streamlit run` works too; in the deployed app the
app.yaml env vars win. No secrets here — auth is the app service principal's managed OAuth.
"""
import os


class Config:
    catalog = os.environ.get("ACCORD_CATALOG", "accord_febar_catalog")
    schema_suffix = os.environ.get("ACCORD_SCHEMA_SUFFIX", "")
    warehouse_id = os.environ.get("ACCORD_WAREHOUSE_ID", "a94a22f8652d85c1")
    endpoint = os.environ.get("ACCORD_SERVING_ENDPOINT", "accord-holdrecommender")
    genie_space_id = os.environ.get("ACCORD_GENIE_SPACE_ID", "01f1e38f038a1c7495f2fd6c5fe49ca9")

    @property
    def host(self):
        # In a Databricks App, DATABRICKS_HOST is injected as a bare hostname (no scheme); locally
        # the SDK/.databrickscfg provides a full https:// URL. Normalize so links always work.
        h = os.environ.get("DATABRICKS_HOST", "https://adb-3438839487639471.11.azuredatabricks.net")
        if h and not h.startswith("http"):
            h = f"https://{h}"
        return h.rstrip("/")

    # fully-qualified table names
    @property
    def gold(self):
        return f"{self.catalog}.gold{self.schema_suffix}"

    @property
    def silver(self):
        return f"{self.catalog}.silver{self.schema_suffix}"

    @property
    def ml(self):
        return f"{self.catalog}.ml{self.schema_suffix}"

    @property
    def match_result(self):
        return f"{self.gold}.invoice_match_result"

    @property
    def vendor_master(self):
        return f"{self.silver}.vendor_master"

    @property
    def invoice_scored(self):
        return f"{self.ml}.invoice_scored"

    @property
    def audit_table(self):
        return os.environ.get("ACCORD_AUDIT_TABLE", f"{self.catalog}.app.decisions_audit")


CFG = Config()
