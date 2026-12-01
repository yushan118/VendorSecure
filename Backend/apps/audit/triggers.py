"""Database-level protection for the audit log (NFR4).

A trigger raises an error on UPDATE, DELETE or TRUNCATE of audit_log, so even code running with the
application's database credentials cannot alter history. Installed after migrations; PostgreSQL only.
For defence in depth, also see db/audit_role.sql (insert/select-only database role).
"""
from django.db import connections

SQL = """
CREATE OR REPLACE FUNCTION audit_log_block_change() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS audit_log_no_row_change ON audit_log;
CREATE TRIGGER audit_log_no_row_change BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_block_change();

DROP TRIGGER IF EXISTS audit_log_no_truncate ON audit_log;
CREATE TRIGGER audit_log_no_truncate BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_log_block_change();
"""


def install_append_only_trigger(sender=None, using="default", **kwargs):
    connection = connections[using]
    if connection.vendor != "postgresql":
        return
    if "audit_log" not in connection.introspection.table_names():
        return  # e.g. migrating a single app before the audit migration has run
    with connection.cursor() as cursor:
        cursor.execute(SQL)
