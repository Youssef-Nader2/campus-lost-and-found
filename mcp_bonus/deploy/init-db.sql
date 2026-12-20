-- Runs once on the isolated demo volume during PostgreSQL initialization.
\set migrator_password `cat /run/secrets/mcp_migrator_password`
\set runtime_password `cat /run/secrets/mcp_runtime_password`

CREATE ROLE mcp_migrator LOGIN PASSWORD :'migrator_password';
CREATE ROLE mcp_runtime LOGIN PASSWORD :'runtime_password';
REVOKE CONNECT, TEMPORARY ON DATABASE campus_mcp_demo FROM PUBLIC;
GRANT CONNECT ON DATABASE campus_mcp_demo TO mcp_migrator, mcp_runtime;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO mcp_migrator;
GRANT USAGE ON SCHEMA public TO mcp_runtime;
