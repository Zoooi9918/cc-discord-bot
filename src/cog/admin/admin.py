"""
Admin commands - Setup, Configuration, XP/Level Management
Uses interactive dropdown and modal UI

Permission Groups (from discord.jsonc):
- admin: CEO - XP/level management, reset
- tech: CTO, CEO - bot configuration
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, Modal, TextInput, UserSelect, ChannelSelect, RoleSelect
from config import config
from permissions import permissions, require_permission, log_action


# ==================== ADMIN UI COMPONENTS ====================

class AdminActionSelect(Select):
    """Dropdown for admin actions"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Set XP", value="setxp", description="Set user's XP", emoji="⭐"),
            discord.SelectOption(label="Set Level", value="setlevel", description="Set user's level", emoji="📈"),
            discord.SelectOption(label="Reset User", value="reset", description="Reset user data", emoji="🗑️"),
            discord.SelectOption(label="List Roles", value="roles", description="List all roles", emoji="🎭"),
            discord.SelectOption(label="List Channels", value="channels", description="List all channels", emoji="📝"),
        ]
        super().__init__(placeholder="👑 Select action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action in ["setxp", "setlevel", "reset"]:
            view = AdminUserSelectView(action, interaction.user.id)
            await interaction.response.edit_message(content=f"🎯 **{action.title()}** - Select user:", view=view)
        elif action == "roles":
            await show_roles(interaction)
        elif action == "channels":
            await show_channels(interaction)


class AdminUserSelectView(View):
    """View with user selector for admin actions"""
    def __init__(self, action: str, user_id: int):
        super().__init__(timeout=60)
        self.action = action
        self.user_id = user_id
        self.add_item(AdminUserSelect(action))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class AdminUserSelect(UserSelect):
    """User dropdown for admin actions"""
    def __init__(self, action: str):
        super().__init__(placeholder="Select user...")
        self.action = action

    async def callback(self, interaction: discord.Interaction):
        member = self.values[0]
        
        if self.action == "setxp":
            modal = SetXPModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "setlevel":
            modal = SetLevelModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "reset":
            await reset_user(interaction, member)


# ==================== CONFIG UI COMPONENTS ====================

class ConfigActionSelect(Select):
    """Dropdown for config actions"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Log Channel", value="log", description="Set log channel", emoji="📋"),
            discord.SelectOption(label="Welcome Channel", value="welcome", description="Set welcome channel", emoji="👋"),
            discord.SelectOption(label="Mute Role", value="mute", description="Set mute role", emoji="🔇"),
            discord.SelectOption(label="Starboard", value="starboard", description="Configure starboard", emoji="⭐"),
            discord.SelectOption(label="Join-to-Create VC", value="joinvc", description="Set join-to-create VC", emoji="🔊"),
            discord.SelectOption(label="View Config", value="view", description="View current config", emoji="👁️"),
            discord.SelectOption(label="Reload Permissions", value="reload", description="Reload discord.jsonc", emoji="🔄"),
        ]
        super().__init__(placeholder="⚙️ Select setting...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "log":
            view = ChannelSelectView("log", interaction.user.id)
            await interaction.response.edit_message(content="📋 **Log Channel** - Select channel:", view=view)
        elif action == "welcome":
            view = ChannelSelectView("welcome", interaction.user.id)
            await interaction.response.edit_message(content="👋 **Welcome Channel** - Select channel:", view=view)
        elif action == "mute":
            view = RoleSelectView("mute", interaction.user.id)
            await interaction.response.edit_message(content="🔇 **Mute Role** - Select role:", view=view)
        elif action == "starboard":
            view = ChannelSelectView("starboard", interaction.user.id)
            await interaction.response.edit_message(content="⭐ **Starboard Channel** - Select channel:", view=view)
        elif action == "joinvc":
            modal = JoinVCModal()
            await interaction.response.send_modal(modal)
        elif action == "view":
            await show_config(interaction)
        elif action == "reload":
            permissions.reload()
            await interaction.response.edit_message(content="✅ Permissions reloaded from discord.jsonc", view=None)


class ChannelSelectView(View):
    """View with channel selector"""
    def __init__(self, config_type: str, user_id: int):
        super().__init__(timeout=60)
        self.config_type = config_type
        self.user_id = user_id
        self.add_item(ConfigChannelSelect(config_type))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class ConfigChannelSelect(ChannelSelect):
    """Channel dropdown for config"""
    def __init__(self, config_type: str):
        super().__init__(placeholder="Select channel...", channel_types=[discord.ChannelType.text])
        self.config_type = config_type

    async def callback(self, interaction: discord.Interaction):
        channel = self.values[0]
        
        if self.config_type == "starboard":
            modal = StarboardThresholdModal(channel)
            await interaction.response.send_modal(modal)
        else:
            config_map = {"log": "logs", "welcome": "welcome"}
            config.set_channel(interaction.guild.id, config_map.get(self.config_type, self.config_type), channel_id=channel.id)
            await interaction.response.edit_message(content=f"✅ {self.config_type.title()} channel set to {channel.mention}", view=None)


class RoleSelectView(View):
    """View with role selector"""
    def __init__(self, config_type: str, user_id: int):
        super().__init__(timeout=60)
        self.config_type = config_type
        self.user_id = user_id
        self.add_item(ConfigRoleSelect(config_type))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class ConfigRoleSelect(RoleSelect):
    """Role dropdown for config"""
    def __init__(self, config_type: str):
        super().__init__(placeholder="Select role...")
        self.config_type = config_type

    async def callback(self, interaction: discord.Interaction):
        role = self.values[0]
        
        config_map = {"mute": "muted"}
        config.set_role(interaction.guild.id, config_map.get(self.config_type, self.config_type), role_id=role.id)
        await interaction.response.edit_message(content=f"✅ {self.config_type.title()} role set to {role.mention}", view=None)


# ==================== MODALS ====================

class SetXPModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Set XP for {member.display_name}")
        self.member = member
        self.xp = TextInput(label="XP Amount", placeholder="1000", required=True, max_length=10)
        self.add_item(self.xp)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            xp = int(self.xp.value)
            xp = max(0, xp)
        except:
            await interaction.response.send_message("❌ Invalid number", ephemeral=True)
            return
        
        guild_id = interaction.guild.id
        user_xp = config.get_user_xp(guild_id, self.member.id)
        config._get_guild_user_data(guild_id)["levels"][str(self.member.id)] = {
            "xp": xp,
            "level": user_xp.get("level", 0),
            "messages": user_xp.get("messages", 0)
        }
        config._save_user_data()
        
        embed = discord.Embed(
            title="⭐ XP Updated",
            description=f"Set {self.member.mention}'s XP to **{xp:,}**",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class SetLevelModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Set Level for {member.display_name}")
        self.member = member
        self.level = TextInput(label="Level", placeholder="10", required=True, max_length=5)
        self.add_item(self.level)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            level = int(self.level.value)
            level = max(0, level)
        except:
            await interaction.response.send_message("❌ Invalid number", ephemeral=True)
            return
        
        guild_id = interaction.guild.id
        user_xp = config.get_user_xp(guild_id, self.member.id)
        config._get_guild_user_data(guild_id)["levels"][str(self.member.id)] = {
            "xp": user_xp.get("xp", 0),
            "level": level,
            "messages": user_xp.get("messages", 0)
        }
        config._save_user_data()
        
        embed = discord.Embed(
            title="📈 Level Updated",
            description=f"Set {self.member.mention}'s level to **{level}**",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class StarboardThresholdModal(Modal):
    def __init__(self, channel: discord.TextChannel):
        super().__init__(title="Starboard Threshold")
        self.channel = channel
        self.threshold = TextInput(label="Star threshold", placeholder="3", required=True, max_length=3, default="3")
        self.add_item(self.threshold)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            threshold = int(self.threshold.value)
            threshold = max(1, threshold)
        except:
            await interaction.response.send_message("❌ Invalid number", ephemeral=True)
            return
        
        config.set_channel(interaction.guild.id, "starboard", channel_id=self.channel.id)
        config.set(interaction.guild.id, "starboard_config", "threshold", value=threshold)
        
        await interaction.response.send_message(f"✅ Starboard: {self.channel.mention} (need {threshold}⭐)", ephemeral=True)


class JoinVCModal(Modal):
    def __init__(self):
        super().__init__(title="Join-to-Create VC")
        self.channel_id = TextInput(label="Voice Channel ID", placeholder="123456789012345678", required=True, max_length=20)
        self.add_item(self.channel_id)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            channel_id = int(self.channel_id.value)
            channel = interaction.guild.get_channel(channel_id)
            if not channel or not isinstance(channel, discord.VoiceChannel):
                raise ValueError
        except:
            await interaction.response.send_message("❌ Invalid voice channel ID", ephemeral=True)
            return
        
        config.set_channel(interaction.guild.id, "join_vc", channel_id=channel_id)
        await interaction.response.send_message(f"✅ Join-to-create VC set to {channel.mention}", ephemeral=True)


# ==================== ACTION FUNCTIONS ====================

async def show_roles(interaction: discord.Interaction):
    roles = [r for r in interaction.guild.roles if r.name != "@everyone"]
    roles.reverse()  # Highest first
    
    embed = discord.Embed(title="🎭 Server Roles", color=discord.Color.blue())
    
    role_text = ""
    for role in roles[:25]:
        role_text += f"{role.mention} ({len(role.members)} members)\n"
    
    embed.description = role_text or "No roles"
    embed.set_footer(text=f"Total: {len(roles)} roles")
    
    await interaction.response.edit_message(content=None, embed=embed, view=None)


async def show_channels(interaction: discord.Interaction):
    channels = [c for c in interaction.guild.channels if isinstance(c, discord.TextChannel)]
    
    embed = discord.Embed(title="📝 Text Channels", color=discord.Color.blue())
    
    channel_text = ""
    for ch in channels[:25]:
        channel_text += f"{ch.mention}\n"
    
    embed.description = channel_text or "No channels"
    embed.set_footer(text=f"Total: {len(channels)} text channels")
    
    await interaction.response.edit_message(content=None, embed=embed, view=None)


async def reset_user(interaction: discord.Interaction, member: discord.Member):
    guild_id = interaction.guild.id
    user_id = member.id
    
    # Reset economy
    config.set_balance(guild_id, user_id, balance=0, bank=0, last_daily=None, last_work=None)
    
    # Reset levels
    user_data = config._get_guild_user_data(guild_id)
    if str(user_id) in user_data.get("levels", {}):
        user_data["levels"][str(user_id)] = {"xp": 0, "level": 0, "messages": 0}
        config._save_user_data()
    
    embed = discord.Embed(
        title="🗑️ User Data Reset",
        description=f"Reset all data for {member.mention}\n• Economy: ✅\n• Levels: ✅",
        color=discord.Color.orange()
    )
    await interaction.response.edit_message(content=None, embed=embed, view=None)
    await log_action(interaction.guild, interaction.channel, interaction.user, "RESET_DATA", member)


async def show_config(interaction: discord.Interaction):
    guild_cfg = config._get_guild_config(interaction.guild.id)
    
    embed = discord.Embed(title="⚙️ Server Configuration", color=discord.Color.blue())
    
    roles = guild_cfg.get("roles", {})
    channels = guild_cfg.get("channels", {})
    features = guild_cfg.get("features", {})
    
    role_info = "\n".join([f"**{k}**: <@&{v['id']}>" if v.get('id') else f"**{k}**: Not set" 
                           for k, v in roles.items()][:5]) or "None"
    channel_info = "\n".join([f"**{k}**: <#{v['id']}>" if v.get('id') else f"**{k}**: Not set" 
                              for k, v in channels.items()][:5]) or "None"
    feature_info = "\n".join([f"**{k}**: {'✅' if v else '❌'}" for k, v in features.items()]) or "None"
    
    embed.add_field(name="Roles", value=role_info, inline=True)
    embed.add_field(name="Channels", value=channel_info, inline=True)
    embed.add_field(name="Features", value=feature_info, inline=False)
    
    await interaction.response.edit_message(content=None, embed=embed, view=None)


# ==================== MAIN VIEWS ====================

class AdminMenuView(View):
    """Main admin menu"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(AdminActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class ConfigMenuView(View):
    """Main config menu"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(ConfigActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== ADMIN COG ====================

class Admin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="admin", description="Admin commands - XP, Level, Reset")
    @require_permission("admin")
    async def admin_cmd(self, interaction: discord.Interaction):
        view = AdminMenuView(interaction.user.id)
        await interaction.response.send_message("👑 **Admin** - Select action:", view=view, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Admin(bot))
