"""
Info commands - Server, User, Bot, Role information
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select
from permissions import permissions, require_permission


class InfoActionSelect(Select):
    """Dropdown for info actions"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Server Info", value="server", description="View server information", emoji="🏠"),
            discord.SelectOption(label="User Info", value="user", description="View user information", emoji="👤"),
            discord.SelectOption(label="Bot Info", value="bot", description="View bot information", emoji="🤖"),
            discord.SelectOption(label="Role Info", value="role", description="View role details", emoji="🎭"),
        ]
        super().__init__(placeholder="ℹ️ Select info type...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "server":
            await show_server_info(interaction)
        elif action == "user":
            # Show user selection dropdown
            view = UserInfoSelectView(interaction.user.id)
            await interaction.response.edit_message(content="👤 **User Info** - Select a user:", view=view)
        elif action == "bot":
            # Bot info requires permission
            if not permissions.has_any_permission(interaction.user, "admin", "tech"):
                await interaction.response.send_message("❌ You need permission to view bot info", ephemeral=True)
                return
            await show_bot_info(interaction)
        elif action == "role":
            # Role info requires permission
            if not permissions.has_any_permission(interaction.user, "admin", "operations"):
                await interaction.response.send_message("❌ You need permission to view role info", ephemeral=True)
                return
            view = RoleInfoSelectView(interaction.user.id)
            await interaction.response.edit_message(content="🎭 **Role Info** - Select a role:", view=view)


class InfoMenuView(View):
    """Main info menu"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(InfoActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class RoleInfoSelectView(View):
    """View with role selector"""
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(RoleInfoSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class UserInfoSelectView(View):
    """View with user selector"""
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(UserInfoSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class RoleInfoSelect(discord.ui.RoleSelect):
    """Role dropdown for info"""
    def __init__(self):
        super().__init__(placeholder="Select role...")

    async def callback(self, interaction: discord.Interaction):
        role = self.values[0]
        await show_role_info(interaction, role)


class UserInfoSelect(discord.ui.UserSelect):
    """User dropdown for info"""
    def __init__(self):
        super().__init__(placeholder="Select user...")

    async def callback(self, interaction: discord.Interaction):
        user = self.values[0]
        await show_user_info(interaction, user)


# ==================== INFO FUNCTIONS ====================

async def show_server_info(interaction: discord.Interaction):
    guild = interaction.guild
    
    embed = discord.Embed(
        title=f"🏠 {guild.name}",
        color=discord.Color.blue()
    )
    
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    
    embed.add_field(name="Owner", value=f"{guild.owner.mention}" if guild.owner else "Unknown", inline=True)
    embed.add_field(name="Created", value=f"<t:{int(guild.created_at.timestamp())}:R>", inline=True)
    embed.add_field(name="ID", value=guild.id, inline=True)
    
    embed.add_field(name="Members", value=f"{guild.member_count:,}", inline=True)
    embed.add_field(name="Roles", value=len(guild.roles), inline=True)
    embed.add_field(name="Channels", value=len(guild.channels), inline=True)
    
    embed.add_field(name="Boosts", value=f"{guild.premium_subscription_count} (Level {guild.premium_tier})", inline=True)
    
    # Send publicly
    await interaction.response.send_message(embed=embed)


async def show_user_info(interaction: discord.Interaction, user: discord.Member):
    embed = discord.Embed(
        title=f"👤 {user.display_name}",
        color=user.color if user.color.value else discord.Color.blue()
    )
    
    if user.avatar:
        embed.set_thumbnail(url=user.avatar.url)
    
    embed.add_field(name="Username", value=user.name, inline=True)
    embed.add_field(name="ID", value=user.id, inline=True)
    embed.add_field(name="Bot", value="Yes" if user.bot else "No", inline=True)
    
    embed.add_field(name="Joined Server", value=f"<t:{int(user.joined_at.timestamp())}:R>" if user.joined_at else "Unknown", inline=True)
    embed.add_field(name="Account Created", value=f"<t:{int(user.created_at.timestamp())}:R>", inline=True)
    
    roles = [r.mention for r in user.roles if r.name != "@everyone"][:10]
    embed.add_field(name=f"Roles [{len(user.roles) - 1}]", value=" ".join(roles) if roles else "None", inline=False)
    
    # Send publicly
    await interaction.response.send_message(embed=embed)


async def show_bot_info(interaction: discord.Interaction):
    bot = interaction.client
    
    embed = discord.Embed(
        title=f"🤖 {bot.user.name}",
        color=discord.Color.blurple()
    )
    
    if bot.user.avatar:
        embed.set_thumbnail(url=bot.user.avatar.url)
    
    embed.add_field(name="Guilds", value=len(bot.guilds), inline=True)
    embed.add_field(name="Users", value=sum(g.member_count for g in bot.guilds), inline=True)
    embed.add_field(name="Latency", value=f"{round(bot.latency * 1000)}ms", inline=True)
    
    embed.add_field(name="Python", value="3.12", inline=True)
    embed.add_field(name="discord.py", value=discord.__version__, inline=True)
    
    embed.set_footer(text="CC Discord Bot v1.0.0")
    
    # Send privately (permission required)
    await interaction.response.edit_message(content=None, embed=embed, view=None)


async def show_role_info(interaction: discord.Interaction, role: discord.Role):
    embed = discord.Embed(
        title=f"🎭 {role.name}",
        color=role.color if role.color.value else discord.Color.grey()
    )
    
    embed.add_field(name="ID", value=role.id, inline=True)
    embed.add_field(name="Color", value=str(role.color), inline=True)
    embed.add_field(name="Position", value=role.position, inline=True)
    
    embed.add_field(name="Members", value=len(role.members), inline=True)
    embed.add_field(name="Mentionable", value="Yes" if role.mentionable else "No", inline=True)
    embed.add_field(name="Hoisted", value="Yes" if role.hoist else "No", inline=True)
    
    embed.add_field(name="Created", value=f"<t:{int(role.created_at.timestamp())}:R>", inline=True)
    
    # Send privately (permission required)
    await interaction.response.edit_message(content=None, embed=embed, view=None)


class Info(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="info", description="View server, user, bot, or role information")
    async def info_cmd(self, interaction: discord.Interaction):
        view = InfoMenuView(interaction.user.id)
        await interaction.response.send_message("ℹ️ **Info** - Select what to view:", view=view, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Info(bot))
