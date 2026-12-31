-- Development logins. oti_owner owns the tables and runs migrations. oti_api is what the application
-- uses; it owns nothing, so row-level security applies to it.
CREATE ROLE oti_app NOLOGIN;
CREATE ROLE oti_owner LOGIN CREATEROLE PASSWORD 'oti_owner_dev';
CREATE ROLE oti_api LOGIN PASSWORD 'oti_api_dev' IN ROLE oti_app;
CREATE DATABASE oti OWNER oti_owner;
