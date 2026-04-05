-- ============================================
-- CC Discord Bot - Supabase PostgreSQL Schema (JSONB)
-- Run this SQL in your Supabase SQL Editor
-- ============================================
-- Using JSONB for flexibility - easy to add new fields without migrations

-- User Data (economy, levels, stats combined)
CREATE TABLE IF NOT EXISTS user_data (
    guild_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (guild_id, user_id)
);

-- Example user_data.data structure:
-- {
--   "balance": 1000,
--   "bank": 500,
--   "xp": 150,
--   "level": 2,
--   "messages": 50,
--   "last_daily": "2024-01-15T12:00:00Z",
--   "last_work": "2024-01-15T10:00:00Z",
--   "last_xp_time": "2024-01-15T12:30:00Z",
--   "gamble_wins": 5,
--   "gamble_losses": 3,
--   "total_earned": 5000,
--   "total_spent": 2000
-- }

-- User Warnings (history-based, separate table)
CREATE TABLE IF NOT EXISTS user_warnings (
    id SERIAL PRIMARY KEY,
    guild_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Example: {"reason": "Spamming", "moderator_id": 123456789}

-- User Notes (history-based, separate table)
CREATE TABLE IF NOT EXISTS user_notes (
    id SERIAL PRIMARY KEY,
    guild_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Example: {"note": "Friendly user", "moderator_id": 123456789}

-- Guild Settings (dynamic runtime config)
CREATE TABLE IF NOT EXISTS guild_settings (
    guild_id BIGINT PRIMARY KEY,
    settings JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Example: {"welcome_channel": 123, "features": {"leveling": true}}

-- Reaction Roles
CREATE TABLE IF NOT EXISTS reaction_roles (
    guild_id BIGINT NOT NULL,
    message_id BIGINT NOT NULL,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (guild_id, message_id)
);
-- Example: {"emoji_to_role": {"🎮": 123456, "🎵": 789012}}

-- Custom Commands
CREATE TABLE IF NOT EXISTS custom_commands (
    guild_id BIGINT NOT NULL,
    name TEXT NOT NULL,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (guild_id, name)
);
-- Example: {"response": "Hello!", "enabled": true}

-- Giveaways
CREATE TABLE IF NOT EXISTS giveaways (
    id SERIAL PRIMARY KEY,
    guild_id BIGINT NOT NULL,
    message_id BIGINT UNIQUE,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Example: {"channel_id": 123, "prize": "Nitro", "winners": 1, "ends_at": "...", "participants": []}

-- Level Rewards (milestone rewards)
CREATE TABLE IF NOT EXISTS level_rewards (
    guild_id BIGINT NOT NULL,
    level INT NOT NULL,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (guild_id, level)
);
-- Example: {"role_id": 123456, "coins": 1000}

-- ============================================
-- Indexes for better query performance
-- ============================================

-- Index on user_data for queries by guild
CREATE INDEX IF NOT EXISTS idx_user_data_guild ON user_data(guild_id);

-- Expression indexes for JSONB fields (leaderboard queries)
CREATE INDEX IF NOT EXISTS idx_user_data_xp ON user_data(guild_id, ((data->>'xp')::bigint) DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_user_data_level ON user_data(guild_id, ((data->>'level')::int) DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_user_data_balance ON user_data(guild_id, ((data->>'balance')::bigint) DESC NULLS LAST);

-- Index for warnings/notes queries
CREATE INDEX IF NOT EXISTS idx_user_warnings_guild_user ON user_warnings(guild_id, user_id);
CREATE INDEX IF NOT EXISTS idx_user_notes_guild_user ON user_notes(guild_id, user_id);

-- Index for reaction roles lookup by message
CREATE INDEX IF NOT EXISTS idx_reaction_roles_message ON reaction_roles(message_id);

-- GIN index for JSONB full-text search (optional, for complex queries)
CREATE INDEX IF NOT EXISTS idx_user_data_gin ON user_data USING GIN (data);
CREATE INDEX IF NOT EXISTS idx_guild_settings_gin ON guild_settings USING GIN (settings);

-- ============================================
-- Trigger to auto-update updated_at
-- ============================================

CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply trigger to tables with updated_at
DROP TRIGGER IF EXISTS user_data_updated_at ON user_data;
CREATE TRIGGER user_data_updated_at
    BEFORE UPDATE ON user_data
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

DROP TRIGGER IF EXISTS guild_settings_updated_at ON guild_settings;
CREATE TRIGGER guild_settings_updated_at
    BEFORE UPDATE ON guild_settings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================
-- Helper functions for common operations
-- ============================================

-- Get or create user data
CREATE OR REPLACE FUNCTION get_or_create_user(p_guild_id BIGINT, p_user_id BIGINT)
RETURNS JSONB AS $$
DECLARE
    result JSONB;
BEGIN
    SELECT data INTO result FROM user_data WHERE guild_id = p_guild_id AND user_id = p_user_id;
    IF result IS NULL THEN
        INSERT INTO user_data (guild_id, user_id, data) 
        VALUES (p_guild_id, p_user_id, '{"balance":0,"bank":0,"xp":0,"level":0,"messages":0}'::jsonb)
        RETURNING data INTO result;
    END IF;
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- Add balance to user (atomic operation)
CREATE OR REPLACE FUNCTION add_balance(p_guild_id BIGINT, p_user_id BIGINT, p_amount BIGINT, p_to_bank BOOLEAN DEFAULT FALSE)
RETURNS JSONB AS $$
DECLARE
    result JSONB;
    field_name TEXT;
BEGIN
    field_name := CASE WHEN p_to_bank THEN 'bank' ELSE 'balance' END;
    
    INSERT INTO user_data (guild_id, user_id, data)
    VALUES (p_guild_id, p_user_id, jsonb_build_object(field_name, p_amount, 'balance', 0, 'bank', 0, 'xp', 0, 'level', 0, 'messages', 0))
    ON CONFLICT (guild_id, user_id) DO UPDATE
    SET data = user_data.data || jsonb_build_object(
        field_name, COALESCE((user_data.data->>field_name)::BIGINT, 0) + p_amount
    )
    RETURNING data INTO result;
    
    RETURN result;
END;
$$ LANGUAGE plpgsql;
