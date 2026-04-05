"""
Level system - XP, Levels, Rewards, Leaderboard
Uses interactive dropdown UI with milestone rewards
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, Modal, TextInput, UserSelect, RoleSelect
import random
import time
from config import config
from permissions import require_permission


# ==================== LEVEL UI COMPONENTS ====================

class LevelActionSelect(Select):
    """Dropdown for level actions"""
    def __init__(self, is_admin: bool = False):
        options = [
            discord.SelectOption(label="My Rank", value="rank", description="View your level", emoji="📊"),
            discord.SelectOption(label="User Rank", value="user_rank", description="View someone's level", emoji="👤"),
            discord.SelectOption(label="Leaderboard", value="leaderboard", description="Top 10 by XP", emoji="🏆"),
            discord.SelectOption(label="Rewards", value="rewards", description="View level rewards", emoji="🎁"),
        ]
        if is_admin:
            options.append(discord.SelectOption(label="Set Reward", value="setreward", description="Configure level reward", emoji="⚙️"))
        
        super().__init__(placeholder="📈 Select action...", options=options)
        self.is_admin = is_admin

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "rank":
            await show_rank(interaction, interaction.user)
        elif action == "user_rank":
            view = LevelUserSelectView(interaction.user.id)
            await interaction.response.edit_message(content="👤 **User Rank** - Select user:", view=view)
        elif action == "leaderboard":
            await show_leaderboard(interaction)
        elif action == "rewards":
            await show_rewards(interaction)
        elif action == "setreward":
            modal = SetRewardModal()
            await interaction.response.send_modal(modal)


class LevelUserSelectView(View):
    """View with user selector"""
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(LevelUserSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class LevelUserSelect(UserSelect):
    """User dropdown"""
    def __init__(self):
        super().__init__(placeholder="Select user...")

    async def callback(self, interaction: discord.Interaction):
        member = self.values[0]
        await show_rank(interaction, member)


class LevelMenuView(View):
    """Main level menu"""
    def __init__(self, user_id: int, is_admin: bool = False):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(LevelActionSelect(is_admin))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== MODALS ====================

class SetRewardModal(Modal):
    def __init__(self):
        super().__init__(title="Set Level Reward")
        self.level_input = TextInput(label="Level", placeholder="10", required=True, max_length=5)
        self.role_id = TextInput(label="Role ID", placeholder="123456789012345678", required=True, max_length=20)
        self.add_item(self.level_input)
        self.add_item(self.role_id)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            level = int(self.level_input.value)
            role_id = int(self.role_id.value)
            role = interaction.guild.get_role(role_id)
            if not role:
                raise ValueError("Role not found")
        except:
            await interaction.response.send_message("❌ Invalid level or role ID", ephemeral=True)
            return
        
        guild_id = interaction.guild.id
        rewards = config.get(guild_id, "leveling_config", "level_roles", default={})
        rewards[str(level)] = role_id
        config.set(guild_id, "leveling_config", "level_roles", value=rewards)
        
        await interaction.response.send_message(f"✅ Level {level} reward: {role.mention}", ephemeral=True)


# ==================== ACTION FUNCTIONS ====================

def calculate_level(xp: int) -> int:
    """Calculate level from XP (100 XP per level, increasing)"""
    level = 1
    xp_needed = 100
    while xp >= xp_needed:
        xp -= xp_needed
        level += 1
        xp_needed = 100 + (level * 10)
    return level


def xp_for_level(level: int) -> int:
    """Calculate total XP needed for a level"""
    total = 0
    for l in range(1, level):
        total += 100 + (l * 10)
    return total


async def show_rank(interaction: discord.Interaction, member):
    """Show user's rank"""
    guild_id = interaction.guild.id
    user_id = member.id
    user_data = config.get_user_xp(guild_id, user_id)
    
    xp = user_data.get("xp", 0)
    level = user_data.get("level", 0)
    messages = user_data.get("messages", 0)
    
    current_level_xp = xp_for_level(level)
    next_level_xp = xp_for_level(level + 1)
    progress = xp - current_level_xp
    needed = next_level_xp - current_level_xp
    
    # Progress bar
    bar_length = 10
    filled = int((progress / needed) * bar_length) if needed > 0 else 0
    bar = "█" * filled + "░" * (bar_length - filled)
    pct = int((progress / needed) * 100) if needed > 0 else 0
    
    embed = discord.Embed(title=f"📊 {member.display_name}'s Level", color=discord.Color.blue())
    if member.avatar:
        embed.set_thumbnail(url=member.avatar.url)
    embed.add_field(name="Level", value=f"⭐ {level}", inline=True)
    embed.add_field(name="XP", value=f"✨ {xp:,}", inline=True)
    embed.add_field(name="Messages", value=f"💬 {messages:,}", inline=True)
    embed.add_field(name="Progress", value=f"`{bar}` {pct}% ({progress:,}/{needed:,})", inline=False)
    embed.set_footer(text=f"Requested by {interaction.user.display_name}")
    
    # Send PUBLIC result
    await interaction.response.edit_message(content="✅", view=None)
    await interaction.channel.send(embed=embed)


async def show_leaderboard(interaction: discord.Interaction):
    """Show XP leaderboard"""
    guild_id = interaction.guild.id
    user_data = config._get_guild_user_data(guild_id)
    levels_data = user_data.get("levels", {})
    
    # Sort by XP
    sorted_users = sorted(
        [(uid, data) for uid, data in levels_data.items()],
        key=lambda x: x[1].get("xp", 0),
        reverse=True
    )[:10]
    
    embed = discord.Embed(title="🏆 XP Leaderboard", color=discord.Color.gold())
    
    desc = ""
    medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
    for i, (uid, data) in enumerate(sorted_users):
        member = interaction.guild.get_member(int(uid))
        name = member.display_name if member else f"User {uid[:8]}"
        xp = data.get("xp", 0)
        level = data.get("level", 0)
        desc += f"{medals[i]} **{name}** - Level {level} ({xp:,} XP)\n"
    
    embed.description = desc or "No data yet"
    embed.set_footer(text=f"Requested by {interaction.user.display_name}")
    
    # Send PUBLIC result
    await interaction.response.edit_message(content="✅", view=None)
    await interaction.channel.send(embed=embed)


async def show_rewards(interaction: discord.Interaction):
    """Show level rewards"""
    guild_id = interaction.guild.id
    rewards = config.get(guild_id, "leveling_config", "level_roles", default={})
    
    embed = discord.Embed(title="🎁 Level Rewards", color=discord.Color.green())
    
    if not rewards:
        embed.description = "No level rewards configured.\nAdmins can use `/level` → Set Reward to add some!"
    else:
        desc = ""
        for level, role_id in sorted(rewards.items(), key=lambda x: int(x[0])):
            role = interaction.guild.get_role(int(role_id))
            role_name = role.mention if role else f"Role {role_id}"
            desc += f"**Level {level}** → {role_name}\n"
        embed.description = desc
    
    # Milestone rewards info
    embed.add_field(
        name="💰 Milestone Coin Rewards",
        value="• Level 10 → 1,000 coins\n"
              "• Level 20 → 2,000 coins\n"
              "• Level 30 → 3,000 coins\n"
              "• Level 40 → 4,000 coins\n"
              "• Level 50+ → level × 100 coins",
        inline=False
    )
    
    await interaction.response.edit_message(content=None, embed=embed, view=None)


# ==================== LEVEL COG ====================

class Level(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.xp_cooldowns = {}  # {guild_id:user_id: timestamp}

    @app_commands.command(name="level", description="Level system - rank, leaderboard, rewards")
    async def level_cmd(self, interaction: discord.Interaction):
        from permissions import permissions
        is_admin = permissions.has_any_permission(interaction.user, "admin")
        view = LevelMenuView(interaction.user.id, is_admin)
        await interaction.response.send_message("📈 **Level** - Select action:", view=view, ephemeral=True)

    # XP on message listener
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        
        guild_id = message.guild.id
        user_id = message.author.id
        
        # Cooldown check (1 message per minute)
        now = time.time()
        key = f"{guild_id}:{user_id}"
        if key in self.xp_cooldowns and now - self.xp_cooldowns[key] < 60:
            return
        self.xp_cooldowns[key] = now
        
        # Add XP (15-25 per message)
        xp_gain = random.randint(15, 25)
        user_data = config.get_user_xp(guild_id, user_id)
        old_level = user_data.get("level", 0)
        
        new_level, leveled_up = config.add_user_xp(guild_id, user_id, xp_gain)
        
        # Level up notification and rewards
        if leveled_up:
            try:
                await message.channel.send(f"🎉 {message.author.mention} reached **Level {new_level}**!", delete_after=10)
            except:
                pass
            
            # Check for role rewards
            rewards = config.get(guild_id, "leveling_config", "level_roles", default={})
            if str(new_level) in rewards:
                role_id = rewards[str(new_level)]
                role = message.guild.get_role(int(role_id))
                if role:
                    try:
                        await message.author.add_roles(role, reason="Level reward")
                    except:
                        pass
            
            # Milestone coin rewards (level 10, 20, 30, 40, 50...)
            if new_level % 10 == 0 and new_level >= 10:
                coin_reward = new_level * 100  # Level 10 = 1000, Level 20 = 2000, etc.
                config.add_balance(guild_id, user_id, coin_reward)
                try:
                    await message.channel.send(
                        f"💰 {message.author.mention} received **{coin_reward:,}** coins for reaching Level {new_level}!",
                        delete_after=15
                    )
                except:
                    pass


async def setup(bot: commands.Bot):
    await bot.add_cog(Level(bot))
