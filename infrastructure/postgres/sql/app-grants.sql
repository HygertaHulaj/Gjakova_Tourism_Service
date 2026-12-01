-- Rows-only access for the API role (ADR-43). Applied when the database is created (init/10-app-role.sh) and
-- again by infrastructure/backup/restore.sh after a database is recreated. Safe to run more than once.
-- Run as the owner (POSTGRES_USER), with:  -v owner=<POSTGRES_USER>
SELECT format('GRANT CONNECT ON DATABASE %I TO stacknova_app', current_database()) \gexec
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO stacknova_app;
-- Everything the owner creates from now on (all migrations) is usable by the API, rows only.
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO stacknova_app;
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO stacknova_app;
-- Anything that already exists (e.g. restored tables).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO stacknova_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO stacknova_app;
