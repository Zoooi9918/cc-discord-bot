"""
Config Manager - PostgreSQL Database Backend with JSONC Static Config
Uses JSONB columns for flexible schema - easy to add fields without migrations
Static config (roles, channels, permissions) loaded from guild_config.jsonc
"""
import os
import re
import json
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
import psycopg2.extras
from pathlib import Path
from typing import Any, Optional
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Register JSON adapter for automatic JSONB handling
psycopg2.extras.register_default_jsonb(loads=json.loads)

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL")

# Static config file path - src/data/guild_config.jsonc
DATA_DIR = Path(__file__).parent / "data"
GUILD_CONFIG_FILE = DATA_DIR / "guild_config.jsonc"


def strip_jsonc_comments(text: str) -> str:
    """Remove // comments from JSONC text."""
    lines = text.split('\n')
    result = []
    for line in lines:
        # Remove // comments (but not inside strings)
        in_string = False
        new_line = []
        i = 0
        while i < len(line):
            if line[i] == '"' and (i == 0 or line[i-1] != '\\'):
                in_string = not in_string
                new_line.append(line[i])
            elif not in_string and i < len(line) - 1 and line[i:i+2] == '//':
                break
            else:
                new_line.append(line[i])
            i += 1
        result.append(''.join(new_line))
    return '\n'.join(result)


class DatabaseManager:
    """Manages PostgreSQL connection pool and queries."""
    
    _instance = None
    _pool = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_pool()
        return cls._instance
    
    def _init_pool(self):
        """Initialize connection pool."""
        if DATABASE_URL:
            try:
                self._pool = psycopg2.pool.ThreadedConnectionPool(
                    minconn=1,
                    maxconn=10,
                    dsn=DATABASE_URL
                )
                self._create_tables()
                print("✅ Database connected")
            except Exception as e:
                print(f"❌ Database connection failed: {e}")
                self._pool = None
        else:
            print("⚠️ DATABASE_URL not set - using fallback mode")
            self._pool = None
    
    def _create_tables(self):
        """Create required tables if they don't exist (JSONB schema)."""
        conn = self.get_conn()
        if not conn:
            return
        
        try:
            cur = conn.cursor()
            
            # User data (combined economy, levels, stats) - JSONB
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_data (
                    guild_id BIGINT NOT NULL,
                    user_id BIGINT NOT NULL,
                    data JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (guild_id, user_id)
                )
            """)
            
            # User warnings - JSONB data column
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_warnings (
                    id SERIAL PRIMARY KEY,
                    guild_id BIGINT NOT NULL,
                    user_id BIGINT NOT NULL,
                    data JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # User notes - JSONB data column
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_notes (
                    id SERIAL PRIMARY KEY,
                    guild_id BIGINT NOT NULL,
                    user_id BIGINT NOT NULL,
                    data JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Guild settings - JSONB settings column
            cur.execute("""
                CREATE TABLE IF NOT EXISTS guild_settings (
                    guild_id BIGINT PRIMARY KEY,
                    settings JSONB NOT NULL DEFAULT '{}'::jsonb,
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Reaction roles - JSONB data column
            cur.execute("""
                CREATE TABLE IF NOT EXISTS reaction_roles (
                    guild_id BIGINT NOT NULL,
                    message_id BIGINT NOT NULL,
                    data JSONB NOT NULL DEFAULT '{}'::jsonb,
                    PRIMARY KEY (guild_id, message_id)
                )
            """)
            
            # Custom commands - JSONB data column
            cur.execute("""
                CREATE TABLE IF NOT EXISTS custom_commands (
                    guild_id BIGINT NOT NULL,
                    name TEXT NOT NULL,
                    data JSONB NOT NULL DEFAULT '{}'::jsonb,
                    PRIMARY KEY (guild_id, name)
                )
            """)
            
            # Level rewards - JSONB data column
            cur.execute("""
                CREATE TABLE IF NOT EXISTS level_rewards (
                    guild_id BIGINT NOT NULL,
                    level INT NOT NULL,
                    data JSONB NOT NULL DEFAULT '{}'::jsonb,
                    PRIMARY KEY (guild_id, level)
                )
            """)
            
            # Create indexes for common queries
            cur.execute("CREATE INDEX IF NOT EXISTS idx_user_data_guild ON user_data(guild_id)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_user_warnings_guild_user ON user_warnings(guild_id, user_id)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_user_notes_guild_user ON user_notes(guild_id, user_id)")
            
            conn.commit()
            cur.close()
            print("✅ Tables verified")
        except Exception as e:
            print(f"❌ Table creation failed: {e}")
            conn.rollback()
        finally:
            self.return_conn(conn)
    
    def get_conn(self):
        """Get a connection from the pool."""
        if self._pool:
            return self._pool.getconn()
        return None
    
    def return_conn(self, conn):
        """Return a connection to the pool."""
        if self._pool and conn:
            self._pool.putconn(conn)
    
    def execute(self, query: str, params: tuple = None, fetch: str = None):
        """Execute a query and optionally fetch results."""
        conn = self.get_conn()
        if not conn:
            return None
        
        try:
            cur = conn.cursor()
            cur.execute(query, params)
            
            result = None
            if fetch == "one":
                result = cur.fetchone()
            elif fetch == "all":
                result = cur.fetchall()
            
            conn.commit()
            cur.close()
            return result
        except Exception as e:
            print(f"❌ Query failed: {e}")
            conn.rollback()
            return None
        finally:
            self.return_conn(conn)


class ConfigManager:
    """Central configuration manager - PostgreSQL for data, JSONC for static config."""

    _instance = None
    _static_config: dict = {}
    _db: DatabaseManager = None
    
    # In-memory cache for temp data (AFK, snipe)
    _temp_cache: dict = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_static_config()
            cls._instance._db = DatabaseManager()
        return cls._instance

    def _load_static_config(self):
        """Load static configuration from JSONC file."""
        if GUILD_CONFIG_FILE.exists():
            try:
                with open(GUILD_CONFIG_FILE, "r", encoding="utf-8") as f:
                    content = f.read()
                clean_json = strip_jsonc_comments(content)
                self._static_config = json.loads(clean_json)
                print(f"✅ Loaded config from {GUILD_CONFIG_FILE}")
            except Exception as e:
                print(f"❌ Failed to load config: {e}")
                self._static_config = {}
        else:
            print(f"⚠️ Config file not found: {GUILD_CONFIG_FILE}")
            self._static_config = {}

    def reload_config(self):
        """Reload static configuration."""
        self._load_static_config()

    # ==================== Static Config Getters ====================

    def get_guild_id(self) -> Optional[str]:
        return self._static_config.get("guild", {}).get("id")

    def get_role_id(self, role_name: str) -> Optional[int]:
        """Get role ID from static config."""
        role_id = self._static_config.get("roles", {}).get(role_name)
        if role_id:
            return int(role_id)
        # Check bot_config system_roles
        system_role = self._static_config.get("bot_config", {}).get("system_roles", {}).get(role_name.lower(), {})
        if system_role and system_role.get("id"):
            return int(system_role["id"])
        return None

    def get_channel_id(self, guild_id: int, channel_key: str) -> Optional[int]:
        """Get channel ID from static config."""
        channel = self._static_config.get("bot_config", {}).get("channels", {}).get(channel_key, {})
        if channel and channel.get("id"):
            return int(channel["id"])
        return None

    def get_category_id(self, name_or_key: str) -> Optional[int]:
        """Get category ID by name or key."""
        # Try bot_config channels first (e.g., ticket_category)
        channel = self._static_config.get("bot_config", {}).get("channels", {}).get(name_or_key, {})
        if channel and channel.get("id"):
            return int(channel["id"])
        # Search categories list
        for cat in self._static_config.get("categories", []):
            if cat.get("name") == name_or_key or cat.get("id") == name_or_key:
                return int(cat["id"])
        return None

    def get_permission_roles(self, permission: str) -> list:
        """Get list of role IDs for a permission group."""
        roles = self._static_config.get("permissions", {}).get(permission, [])
        return [int(r) for r in roles]

    def get_self_assignable_roles(self) -> list:
        """Get list of self-assignable role IDs."""
        roles = self._static_config.get("self_assignable_roles", [])
        return [int(r) for r in roles]

    def get_muted_role_id(self) -> Optional[int]:
        """Get muted role ID."""
        return self.get_role_id("MUTED")

    def get_logging_channel_id(self) -> Optional[int]:
        """Get logging channel ID."""
        logging = self._static_config.get("logging", {})
        if logging.get("channel_id"):
            return int(logging["channel_id"])
        return self.get_channel_id(0, "logs")

    def is_logging_enabled(self) -> bool:
        """Check if logging is enabled."""
        return self._static_config.get("logging", {}).get("enabled", True)

    def get_bot_config(self, *keys: str, default: Any = None) -> Any:
        """Get nested value from bot_config."""
        config = self._static_config.get("bot_config", {})
        for key in keys:
            if isinstance(config, dict) and key in config:
                config = config[key]
            else:
                return default
        return config

    def is_feature_enabled(self, guild_id: int, feature: str) -> bool:
        """Check if a feature is enabled."""
        return self.get_bot_config("features", feature, default=False)

    # ==================== For backwards compatibility ====================
    
    def _get_guild_config(self, guild_id: int) -> dict:
        """Returns bot_config for backwards compatibility."""
        return self._static_config.get("bot_config", {})

    def get(self, guild_id: int, *keys: str, default: Any = None) -> Any:
        """Get config value (backwards compatible)."""
        return self.get_bot_config(*keys, default=default)

    def set(self, guild_id: int, *keys: str, value: Any):
        """Set a dynamic guild setting in database (JSONB)."""
        if not self._db._pool:
            return
        
        setting_key = ".".join(keys)
        self._db.execute(
            """INSERT INTO guild_settings (guild_id, settings)
               VALUES (%s, jsonb_build_object(%s, %s))
               ON CONFLICT (guild_id) DO UPDATE 
               SET settings = guild_settings.settings || jsonb_build_object(%s, %s),
                   updated_at = NOW()""",
            (guild_id, setting_key, json.dumps(value), setting_key, json.dumps(value))
        )

    def set_role(self, guild_id: int, role_key: str, name: str = None, role_id: int = None):
        """Set role in database."""
        if role_id:
            self.set(guild_id, "roles", role_key, "id", value=role_id)

    def set_channel(self, guild_id: int, channel_key: str, name: str = None, channel_id: int = None):
        """Set channel in database."""
        if channel_id:
            self.set(guild_id, "channels", channel_key, "id", value=channel_id)

    # ==================== User Data (JSONB) ====================
    
    def _get_user_data(self, guild_id: int, user_id: int) -> dict:
        """Get user data from JSONB column."""
        if not self._db._pool:
            return {}
        
        row = self._db.execute(
            "SELECT data FROM user_data WHERE guild_id = %s AND user_id = %s",
            (guild_id, user_id),
            fetch="one"
        )
        
        if row and row[0]:
            return row[0] if isinstance(row[0], dict) else {}
        return {}
    
    def _set_user_data(self, guild_id: int, user_id: int, data: dict):
        """Set or merge user data in JSONB column."""
        if not self._db._pool:
            return
        
        self._db.execute(
            """INSERT INTO user_data (guild_id, user_id, data)
               VALUES (%s, %s, %s::jsonb)
               ON CONFLICT (guild_id, user_id) DO UPDATE 
               SET data = user_data.data || %s::jsonb,
                   updated_at = NOW()""",
            (guild_id, user_id, json.dumps(data), json.dumps(data))
        )
    
    def _update_user_field(self, guild_id: int, user_id: int, field: str, value: Any):
        """Update a single field in user data."""
        if not self._db._pool:
            return
        
        self._db.execute(
            """INSERT INTO user_data (guild_id, user_id, data)
               VALUES (%s, %s, jsonb_build_object(%s, %s::jsonb))
               ON CONFLICT (guild_id, user_id) DO UPDATE 
               SET data = user_data.data || jsonb_build_object(%s, %s::jsonb),
                   updated_at = NOW()""",
            (guild_id, user_id, field, json.dumps(value), field, json.dumps(value))
        )

    # ==================== Economy (JSONB) ====================

    def get_balance(self, guild_id: int, user_id: int) -> dict:
        """Get user's economy data from JSONB."""
        data = self._get_user_data(guild_id, user_id)
        return {
            "balance": data.get("balance", 0),
            "bank": data.get("bank", 0),
            "last_daily": data.get("last_daily"),
            "last_work": data.get("last_work")
        }

    def set_balance(self, guild_id: int, user_id: int, **kwargs):
        """Set user's economy data in JSONB."""
        if not self._db._pool:
            return
        
        update_data = {}
        if "balance" in kwargs:
            update_data["balance"] = kwargs["balance"]
        if "bank" in kwargs:
            update_data["bank"] = kwargs["bank"]
        if "last_daily" in kwargs:
            update_data["last_daily"] = kwargs["last_daily"]
        if "last_work" in kwargs:
            update_data["last_work"] = kwargs["last_work"]
        
        if update_data:
            self._set_user_data(guild_id, user_id, update_data)

    def add_balance(self, guild_id: int, user_id: int, amount: int, bank: bool = False):
        """Add to user's balance or bank (atomic JSONB operation)."""
        if not self._db._pool:
            return
        
        field = "bank" if bank else "balance"
        
        # Get current value, add amount, then update
        current_data = self._get_user_data(guild_id, user_id)
        current_value = current_data.get(field, 0) or 0
        new_value = current_value + amount
        
        # Ensure non-negative
        if new_value < 0:
            new_value = 0
        
        self._set_user_data(guild_id, user_id, {field: new_value})

    def get_economy_leaderboard(self, guild_id: int, limit: int = 10) -> list:
        """Get economy leaderboard from JSONB."""
        if not self._db._pool:
            return []
        
        rows = self._db.execute(
            """SELECT user_id, 
                      COALESCE((data->>'balance')::bigint, 0) as balance,
                      COALESCE((data->>'bank')::bigint, 0) as bank
               FROM user_data 
               WHERE guild_id = %s 
               ORDER BY (COALESCE((data->>'balance')::bigint, 0) + COALESCE((data->>'bank')::bigint, 0)) DESC 
               LIMIT %s""",
            (guild_id, limit),
            fetch="all"
        )
        
        return [(str(r[0]), {"balance": r[1], "bank": r[2]}) for r in (rows or [])]

    # ==================== Leveling (JSONB) ====================

    def get_user_xp(self, guild_id: int, user_id: int) -> dict:
        """Get user's XP data from JSONB."""
        data = self._get_user_data(guild_id, user_id)
        return {
            "xp": data.get("xp", 0),
            "level": data.get("level", 0),
            "messages": data.get("messages", 0),
            "last_xp_time": data.get("last_xp_time")
        }

    def add_user_xp(self, guild_id: int, user_id: int, xp: int) -> tuple:
        """Add XP to user and return (new_level, leveled_up)."""
        if not self._db._pool:
            return (0, False)
        
        # Get current data
        current = self.get_user_xp(guild_id, user_id)
        new_xp = current["xp"] + xp
        old_level = current["level"]
        new_messages = current["messages"] + 1
        
        # Calculate new level: 100 + (level * 10) XP per level
        new_level = 0
        xp_needed = 100
        remaining_xp = new_xp
        while remaining_xp >= xp_needed:
            remaining_xp -= xp_needed
            new_level += 1
            xp_needed = 100 + (new_level * 10)
        
        # Update database with JSONB
        self._set_user_data(guild_id, user_id, {
            "xp": new_xp,
            "level": new_level,
            "messages": new_messages,
            "last_xp_time": datetime.utcnow().isoformat()
        })
        
        return (new_level, new_level > old_level)

    def set_user_xp(self, guild_id: int, user_id: int, xp: int):
        """Set user's XP directly."""
        if not self._db._pool:
            return
        
        # Calculate level from XP
        level = 0
        xp_needed = 100
        remaining = xp
        while remaining >= xp_needed:
            remaining -= xp_needed
            level += 1
            xp_needed = 100 + (level * 10)
        
        self._set_user_data(guild_id, user_id, {"xp": xp, "level": level})

    def set_user_level(self, guild_id: int, user_id: int, level: int):
        """Set user's level directly."""
        if not self._db._pool:
            return
        
        # Calculate XP for this level
        xp = 0
        for i in range(level):
            xp += 100 + (i * 10)
        
        self._set_user_data(guild_id, user_id, {"xp": xp, "level": level})

    def get_leaderboard(self, guild_id: int, limit: int = 10) -> list:
        """Get XP leaderboard from JSONB."""
        if not self._db._pool:
            return []
        
        rows = self._db.execute(
            """SELECT user_id, 
                      COALESCE((data->>'xp')::bigint, 0) as xp,
                      COALESCE((data->>'level')::int, 0) as level,
                      COALESCE((data->>'messages')::bigint, 0) as messages
               FROM user_data 
               WHERE guild_id = %s 
               ORDER BY COALESCE((data->>'xp')::bigint, 0) DESC 
               LIMIT %s""",
            (guild_id, limit),
            fetch="all"
        )
        
        return [(str(r[0]), {"xp": r[1], "level": r[2], "messages": r[3]}) for r in (rows or [])]

    def can_gain_xp(self, guild_id: int, user_id: int, cooldown_seconds: int = 60) -> bool:
        """Check if user can gain XP (cooldown check)."""
        if not self._db._pool:
            return True
        
        data = self.get_user_xp(guild_id, user_id)
        last_time_str = data.get("last_xp_time")
        
        if not last_time_str:
            return True
        
        try:
            last_time = datetime.fromisoformat(last_time_str)
            elapsed = (datetime.utcnow() - last_time).total_seconds()
            return elapsed >= cooldown_seconds
        except:
            return True

    # ==================== Level Rewards (JSONB) ====================

    def get_level_reward(self, guild_id: int, level: int) -> Optional[dict]:
        """Get reward for a specific level from JSONB."""
        if not self._db._pool:
            return None
        
        row = self._db.execute(
            "SELECT data FROM level_rewards WHERE guild_id = %s AND level = %s",
            (guild_id, level),
            fetch="one"
        )
        
        if row:
            return row[0]  # Returns the JSONB data directly
        return None

    def set_level_reward(self, guild_id: int, level: int, role_id: int = None, coins: int = 0):
        """Set reward for a level in JSONB."""
        if not self._db._pool:
            return
        
        data = {"role_id": role_id, "coins": coins}
        self._db.execute(
            """INSERT INTO level_rewards (guild_id, level, data)
               VALUES (%s, %s, %s::jsonb)
               ON CONFLICT (guild_id, level) DO UPDATE SET data = %s::jsonb""",
            (guild_id, level, json.dumps(data), json.dumps(data))
        )

    def get_all_level_rewards(self, guild_id: int) -> list:
        """Get all level rewards from JSONB."""
        if not self._db._pool:
            return []
        
        rows = self._db.execute(
            "SELECT level, data FROM level_rewards WHERE guild_id = %s ORDER BY level",
            (guild_id,),
            fetch="all"
        )
        
        result = []
        for r in (rows or []):
            reward = r[1] if r[1] else {}
            reward["level"] = r[0]
            result.append(reward)
        return result

    # ==================== Warnings (JSONB) ====================

    def add_warning(self, guild_id: int, user_id: int, reason: str, moderator_id: int):
        """Add a warning to user with JSONB data."""
        if not self._db._pool:
            return
        
        data = {"reason": reason, "moderator_id": moderator_id}
        self._db.execute(
            "INSERT INTO user_warnings (guild_id, user_id, data) VALUES (%s, %s, %s::jsonb)",
            (guild_id, user_id, json.dumps(data))
        )

    def get_warnings(self, guild_id: int, user_id: int) -> list:
        """Get user's warnings from JSONB."""
        if not self._db._pool:
            return []
        
        rows = self._db.execute(
            "SELECT data, created_at FROM user_warnings WHERE guild_id = %s AND user_id = %s ORDER BY created_at DESC",
            (guild_id, user_id),
            fetch="all"
        )
        
        result = []
        for r in (rows or []):
            warning = r[0] if r[0] else {}
            warning["timestamp"] = r[1].isoformat() if r[1] else None
            result.append(warning)
        return result

    def clear_warnings(self, guild_id: int, user_id: int):
        """Clear all warnings for user."""
        if not self._db._pool:
            return
        
        self._db.execute(
            "DELETE FROM user_warnings WHERE guild_id = %s AND user_id = %s",
            (guild_id, user_id)
        )

    # ==================== Notes (JSONB) ====================

    def add_note(self, guild_id: int, user_id: int, note: str, moderator_id: int):
        """Add a note about user with JSONB data."""
        if not self._db._pool:
            return
        
        data = {"note": note, "moderator_id": moderator_id}
        self._db.execute(
            "INSERT INTO user_notes (guild_id, user_id, data) VALUES (%s, %s, %s::jsonb)",
            (guild_id, user_id, json.dumps(data))
        )

    def get_notes(self, guild_id: int, user_id: int) -> list:
        """Get notes about user from JSONB."""
        if not self._db._pool:
            return []
        
        rows = self._db.execute(
            "SELECT data, created_at FROM user_notes WHERE guild_id = %s AND user_id = %s ORDER BY created_at DESC",
            (guild_id, user_id),
            fetch="all"
        )
        
        result = []
        for r in (rows or []):
            note_data = r[0] if r[0] else {}
            note_data["timestamp"] = r[1].isoformat() if r[1] else None
            result.append(note_data)
        return result

    def clear_notes(self, guild_id: int, user_id: int):
        """Clear all notes for user."""
        if not self._db._pool:
            return
        
        self._db.execute(
            "DELETE FROM user_notes WHERE guild_id = %s AND user_id = %s",
            (guild_id, user_id)
        )

    # ==================== Reaction Roles (JSONB) ====================

    def add_reaction_role(self, guild_id: int, message_id: int, emoji: str, role_id: int):
        """Add a reaction role mapping using JSONB."""
        if not self._db._pool:
            return
        
        # Get existing data for this message
        row = self._db.execute(
            "SELECT data FROM reaction_roles WHERE guild_id = %s AND message_id = %s",
            (guild_id, message_id),
            fetch="one"
        )
        
        emoji_map = row[0] if row else {}
        emoji_map[emoji] = role_id
        
        self._db.execute(
            """INSERT INTO reaction_roles (guild_id, message_id, data)
               VALUES (%s, %s, %s::jsonb)
               ON CONFLICT (guild_id, message_id) DO UPDATE SET data = %s::jsonb""",
            (guild_id, message_id, json.dumps(emoji_map), json.dumps(emoji_map))
        )

    def get_reaction_role(self, guild_id: int, message_id: int, emoji: str) -> Optional[int]:
        """Get role ID for a reaction from JSONB."""
        if not self._db._pool:
            return None
        
        row = self._db.execute(
            "SELECT data FROM reaction_roles WHERE guild_id = %s AND message_id = %s",
            (guild_id, message_id),
            fetch="one"
        )
        
        if row and row[0]:
            return row[0].get(emoji)
        return None

    def remove_reaction_role(self, guild_id: int, message_id: int, emoji: str = None):
        """Remove reaction role(s) from JSONB."""
        if not self._db._pool:
            return
        
        if emoji:
            # Remove specific emoji from JSONB
            row = self._db.execute(
                "SELECT data FROM reaction_roles WHERE guild_id = %s AND message_id = %s",
                (guild_id, message_id),
                fetch="one"
            )
            if row and row[0]:
                emoji_map = row[0]
                emoji_map.pop(emoji, None)
                if emoji_map:
                    self._db.execute(
                        "UPDATE reaction_roles SET data = %s::jsonb WHERE guild_id = %s AND message_id = %s",
                        (json.dumps(emoji_map), guild_id, message_id)
                    )
                else:
                    self._db.execute(
                        "DELETE FROM reaction_roles WHERE guild_id = %s AND message_id = %s",
                        (guild_id, message_id)
                    )
        else:
            # Remove entire message
            self._db.execute(
                "DELETE FROM reaction_roles WHERE guild_id = %s AND message_id = %s",
                (guild_id, message_id)
            )

    # ==================== Custom Commands (JSONB) ====================

    def add_custom_command(self, guild_id: int, name: str, response: str):
        """Add a custom command with JSONB data."""
        if not self._db._pool:
            return
        
        data = {"response": response, "enabled": True}
        self._db.execute(
            """INSERT INTO custom_commands (guild_id, name, data)
               VALUES (%s, %s, %s::jsonb)
               ON CONFLICT (guild_id, name) DO UPDATE SET data = %s::jsonb""",
            (guild_id, name.lower(), json.dumps(data), json.dumps(data))
        )

    def get_custom_command(self, guild_id: int, name: str) -> Optional[str]:
        """Get a custom command response from JSONB."""
        if not self._db._pool:
            return None
        
        row = self._db.execute(
            "SELECT data FROM custom_commands WHERE guild_id = %s AND name = %s",
            (guild_id, name.lower()),
            fetch="one"
        )
        
        if row and row[0]:
            return row[0].get("response")
        return None

    def remove_custom_command(self, guild_id: int, name: str):
        """Remove a custom command."""
        if not self._db._pool:
            return
        
        self._db.execute(
            "DELETE FROM custom_commands WHERE guild_id = %s AND name = %s",
            (guild_id, name.lower())
        )

    def list_custom_commands(self, guild_id: int) -> list:
        """List all custom commands."""
        if not self._db._pool:
            return []
        
        rows = self._db.execute(
            "SELECT name FROM custom_commands WHERE guild_id = %s",
            (guild_id,),
            fetch="all"
        )
        
        return [r[0] for r in (rows or [])]

    # ==================== Auto Responses (stored in guild_settings JSONB) ====================

    def add_auto_response(self, guild_id: int, trigger: str, response: str):
        """Add an auto response to guild settings."""
        if not self._db._pool:
            return
        
        # Get current auto_responses from guild_settings
        row = self._db.execute(
            "SELECT settings->'auto_responses' FROM guild_settings WHERE guild_id = %s",
            (guild_id,),
            fetch="one"
        )
        
        responses = row[0] if row and row[0] else {}
        responses[trigger.lower()] = response
        
        self._db.execute(
            """INSERT INTO guild_settings (guild_id, settings)
               VALUES (%s, jsonb_build_object('auto_responses', %s::jsonb))
               ON CONFLICT (guild_id) DO UPDATE 
               SET settings = guild_settings.settings || jsonb_build_object('auto_responses', %s::jsonb),
                   updated_at = NOW()""",
            (guild_id, json.dumps(responses), json.dumps(responses))
        )

    def get_auto_responses(self, guild_id: int) -> dict:
        """Get all auto responses from guild settings."""
        if not self._db._pool:
            return {}
        
        row = self._db.execute(
            "SELECT settings->'auto_responses' FROM guild_settings WHERE guild_id = %s",
            (guild_id,),
            fetch="one"
        )
        
        return row[0] if row and row[0] else {}

    def remove_auto_response(self, guild_id: int, trigger: str):
        """Remove an auto response from guild settings."""
        if not self._db._pool:
            return
        
        responses = self.get_auto_responses(guild_id)
        responses.pop(trigger.lower(), None)
        
        self._db.execute(
            """UPDATE guild_settings 
               SET settings = settings || jsonb_build_object('auto_responses', %s::jsonb),
                   updated_at = NOW()
               WHERE guild_id = %s""",
            (json.dumps(responses), guild_id)
        )

    # ==================== User Stats (stored in user_data JSONB) ====================

    def increment_stat(self, guild_id: int, user_id: int, stat: str, amount: int = 1):
        """Increment a user stat in JSONB."""
        if not self._db._pool:
            return
        
        # Get current stat value and increment
        data = self._get_user_data(guild_id, user_id)
        current = data.get(stat, 0)
        self._update_user_field(guild_id, user_id, stat, current + amount)

    def get_user_stats(self, guild_id: int, user_id: int) -> dict:
        """Get all stats for a user from JSONB."""
        data = self._get_user_data(guild_id, user_id)
        # Return only stat-related fields
        stat_fields = ["gamble_wins", "gamble_losses", "total_earned", "total_spent", "pvp_wins", "pvp_losses"]
        return {k: v for k, v in data.items() if k in stat_fields}

    # ==================== Temp Data (In-Memory Cache) ====================

    def _get_temp_cache(self, guild_id: int) -> dict:
        """Get temp cache for guild."""
        key = str(guild_id)
        if key not in self._temp_cache:
            self._temp_cache[key] = {"afk": {}, "snipe": {}}
        return self._temp_cache[key]

    def set_afk(self, guild_id: int, user_id: int, reason: str):
        """Set user as AFK."""
        cache = self._get_temp_cache(guild_id)
        cache["afk"][str(user_id)] = {
            "reason": reason,
            "timestamp": datetime.utcnow().isoformat()
        }

    def get_afk(self, guild_id: int, user_id: int) -> Optional[dict]:
        """Get user's AFK status."""
        cache = self._get_temp_cache(guild_id)
        return cache["afk"].get(str(user_id))

    def remove_afk(self, guild_id: int, user_id: int):
        """Remove user's AFK status."""
        cache = self._get_temp_cache(guild_id)
        cache["afk"].pop(str(user_id), None)

    def set_snipe(self, guild_id: int, channel_id: int, author_id: int, content: str, author_name: str):
        """Store deleted message for sniping."""
        cache = self._get_temp_cache(guild_id)
        cache["snipe"][str(channel_id)] = {
            "author_id": author_id,
            "author_name": author_name,
            "content": content,
            "timestamp": datetime.utcnow().isoformat()
        }

    def get_snipe(self, guild_id: int, channel_id: int) -> Optional[dict]:
        """Get sniped message for channel."""
        cache = self._get_temp_cache(guild_id)
        return cache.get("snipe", {}).get(str(channel_id))

    # ==================== Reset User (JSONB) ====================

    def reset_user(self, guild_id: int, user_id: int):
        """Reset all data for a user."""
        if not self._db._pool:
            return
        
        self._db.execute("DELETE FROM user_data WHERE guild_id = %s AND user_id = %s", (guild_id, user_id))
        self._db.execute("DELETE FROM user_warnings WHERE guild_id = %s AND user_id = %s", (guild_id, user_id))
        self._db.execute("DELETE FROM user_notes WHERE guild_id = %s AND user_id = %s", (guild_id, user_id))


# Singleton instance
config = ConfigManager()
