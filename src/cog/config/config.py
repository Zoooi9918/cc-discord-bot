"""
Config commands - Bot configuration
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, Modal, TextInput, ChannelSelect, RoleSelect
from config import config as bot_config
from permissions import permissions, require_permission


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
            view = ConfigRoleSelectView("mute", interaction.user.id)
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
            bot_config.set_channel(interaction.guild.id, config_map.get(self.config_type, self.config_type), channel_id=channel.id)
            await interaction.response.edit_message(content=f"✅ {self.config_type.title()} channel set to {channel.mention}", view=None)


class ConfigRoleSelectView(View):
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
        bot_config.set_role(interaction.guild.id, config_map.get(self.config_type, self.config_type), role_id=role.id)
        await interaction.response.edit_message(content=f"✅ {self.config_type.title()} role set to {role.mention}", view=None)


class StarboardThresholdModal(Modal):
    def __init__(self, channel):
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
        
        bot_config.set_channel(interaction.guild.id, "starboard", channel_id=self.channel.id)
        bot_config.set(interaction.guild.id, "starboard_config", "threshold", value=threshold)
        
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
        
        bot_config.set_channel(interaction.guild.id, "join_vc", channel_id=channel_id)
        await interaction.response.send_message(f"✅ Join-to-create VC set to {channel.mention}", ephemeral=True)


async def show_config(interaction: discord.Interaction):
    guild_cfg = bot_config._get_guild_config(interaction.guild.id)
    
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


class ConfigMenuView(View):
    """Main config menu"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(ConfigActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class ConfigCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="config", description="Bot configuration")
    @require_permission("admin", "tech")
    async def config_cmd(self, interaction: discord.Interaction):
        view = ConfigMenuView(interaction.user.id)
        await interaction.response.send_message("⚙️ **Config** - Select setting:", view=view, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(ConfigCog(bot))
