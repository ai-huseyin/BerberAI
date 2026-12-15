-- Initialize PostGIS and isolated test database on first Postgres container boot.
CREATE EXTENSION IF NOT EXISTS postgis;

SELECT 'CREATE DATABASE barber_test'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'barber_test')\gexec

\c barber_test
CREATE EXTENSION IF NOT EXISTS postgis;
