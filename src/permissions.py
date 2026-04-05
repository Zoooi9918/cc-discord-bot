"""
Permission system based on corporate role structure.
Reads from src/data/guild_config.jsonc - no code changes needed when adding new roles.

Permission Groups:
- hr_moderation: mute, unmute, kick, warn, timeout (CHRO, HR roles)
- finance: give/take coins, economy admin (CFO, Finance roles)
- tech: bot management, deploy, restart (CTO, Tech roles)
- operations: channel management, announcements (COO, Community roles)
- admin: full permissions (CEO only)
"""
import json
import re
from pathlib import Path
from typing import Optional
import discord
from functools import wraps


# Load JSONC config (JSON with comments)
def load_discord_config() -> dict:
    # Config location: src/data/guild_config.jsonc
    config_path = Path(__file__).parent / "data" / "guild_config.jsonc"
    
    if not config_path.exists():
        print(f"⚠️ Config not found: {config_path}")
        return {}
    
    with open(config_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Remove single-line comments (// ...)
    content = re.sub(r'//.*$', '', content, flags=re.MULTILINE)
    # Remove trailing commas before } or ]
    content = re.sub(r',\s*([}\]])', r'\1', content)
    
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        print(f"⚠️ Failed to parse config: {e}")
        return {}


class PermissionManager:
    """Manages role-based permissions loaded from discord.jsonc."""
    
    _instance = None
    _config: dict = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._reload_config()
        return cls._instance
    
    def _reload_config(self):
        """Reload config from discord.jsonc."""
        self._config = load_discord_config()
    
    def reload(self):
        """Public method to reload config."""
        self._reload_config()
    
    @property
    def guild_id(self) -> Optional[int]:
        """Get configured guild ID."""
        guild_data = self._config.get("guild", {})
        gid = guild_data.get("id")
        return int(gid) if gid else None
    
    @property
    def log_channel_id(self) -> Optional[int]:
        """Get logging channel ID."""
        logging = self._config.get("logging", {})
        cid = logging.get("channel_id")
        return int(cid) if cid else None
    
    @property
    def logging_enabled(self) -> bool:
        """Check if logging is enabled."""
        return self._config.get("logging", {}).get("enabled", True)
    
    @property
    def muted_role_id(self) -> Optional[int]:
        """Get muted role ID."""
        roles = self._config.get("roles", {})
        rid = roles.get("MUTED")
        return int(rid) if rid else None
    
    @property
    def self_assignable_roles(self) -> list[int]:
        """Get list of self-assignable role IDs."""
        roles = self._config.get("self_assignable_roles", [])
        return [int(r) for r in roles]
    
    def get_role_id(self, role_key: str) -> Optional[int]:
        """Get role ID by key name."""
        roles = self._config.get("roles", {})
        rid = roles.get(role_key)
        return int(rid) if rid else None
    
    def get_channel_id(self, channel_name: str) -> Optional[int]:
        """Get channel ID by name."""
        for channel in self._config.get("text_channels", []):
            if channel.get("name") == channel_name:
                return int(channel.get("id"))
        return None
    
    def get_permission_roles(self, permission_group: str) -> list[int]:
        """Get list of role IDs that have a specific permission."""
        perms = self._config.get("permissions", {})
        role_ids = perms.get(permission_group, [])
        return [int(r) for r in role_ids]
    
    def has_permission(self, member: discord.Member, permission_group: str) -> bool:
        """Check if member has any role in the permission group."""
        allowed_roles = self.get_permission_roles(permission_group)
        member_role_ids = [r.id for r in member.roles]
        return any(role_id in member_role_ids for role_id in allowed_roles)
    
    def has_any_permission(self, member: discord.Member, *permission_groups: str) -> bool:
        """Check if member has any of the specified permissions."""
        return any(self.has_permission(member, pg) for pg in permission_groups)
    
    def get_role_info(self) -> dict:
        """Get all roles as {key: id} dict."""
        return self._config.get("roles", {})
    
    def get_all_permissions(self) -> dict:
        """Get all permission groups."""
        return self._config.get("permissions", {})


# Singleton instance
permissions = PermissionManager()


def require_permission(*permission_groups: str):
    """
    Decorator to check role-based permissions on app commands.
    
    Usage:
        @require_permission("hr_moderation")
        async def mute_command(interaction, member): ...
        
        @require_permission("hr_moderation", "admin")
        async def kick_command(interaction, member): ...
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(self, interaction: discord.Interaction, *args, **kwargs):
            if not permissions.has_any_permission(interaction.user, *permission_groups):
                await interaction.response.send_message(
                    "❌ You don't have permission to use this command.",
                    ephemeral=True
                )
                return
            return await func(self, interaction, *args, **kwargs)
        return wrapper
    return decorator


async def log_action(
    guild: discord.Guild,
    channel: discord.TextChannel,
    moderator: discord.Member,
    action: str,
    target: discord.Member | discord.User | str,
    reason: str = None
):
    """
    Log moderation action to the configured log channel.
    
    Format: [ACTION] #channel | @moderator performed ACTION on @target | reason
    """
    if not permissions.logging_enabled:
        return
    
    log_channel_id = permissions.log_channel_id
    if not log_channel_id:
        return
    
    log_channel = guild.get_channel(log_channel_id)
    if not log_channel:
        return
    
    # Build target mention
    if isinstance(target, (discord.Member, discord.User)):
        target_str = f"<@{target.id}>"
    else:
        target_str = str(target)
    
    # Build log message
    channel_mention = f"<#{channel.id}>" if channel else "N/A"
    moderator_mention = f"<@{moderator.id}>"
    
    log_msg = f"**[{action.upper()}]** {channel_mention} | {moderator_mention} → {target_str}"
    if reason:
        log_msg += f" | Reason: {reason}"
    
    embed = discord.Embed(
        description=log_msg,
        color=_get_action_color(action),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=f"Moderator ID: {moderator.id}")
    
    try:
        await log_channel.send(embed=embed)
    except discord.Forbidden:
        pass


def _get_action_color(action: str) -> discord.Color:
    """Get embed color based on action type."""
    action_colors = {
        "kick": discord.Color.orange(),
        "ban": discord.Color.red(),
        "unban": discord.Color.green(),
        "mute": discord.Color.dark_grey(),
        "unmute": discord.Color.green(),
        "timeout": discord.Color.orange(),
        "untimeout": discord.Color.green(),
        "warn": discord.Color.yellow(),
        "purge": discord.Color.blue(),
        "lock": discord.Color.dark_red(),
        "unlock": discord.Color.green(),
        "give_coins": discord.Color.gold(),
        "take_coins": discord.Color.dark_gold(),
    }
    return action_colors.get(action.lower(), discord.Color.blurple())
