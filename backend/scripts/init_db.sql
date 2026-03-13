-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create compression policy function (will be called after tables are created by Alembic)
-- Note: Actual hypertable creation and compression policies are managed by Alembic migrations
