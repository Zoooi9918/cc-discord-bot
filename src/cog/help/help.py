"""
Help command - Shows bot commands and info
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select


class HelpCategorySelect(Select):
    """Dropdown for help categories"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Economy", value="economy", description="Balance, daily, work, banking", emoji="💰"),
            discord.SelectOption(label="Level", value="level", description="XP, ranks, leaderboard", emoji="📊"),
            discord.SelectOption(label="Gamble", value="gamble", description="PvE and PvP gambling games", emoji="🎰"),
            discord.SelectOption(label="Fun", value="fun", description="Fun commands", emoji="🎉"),
            discord.SelectOption(label="Social", value="social", description="Social interactions", emoji="🤗"),
            discord.SelectOption(label="Utility", value="utility", description="Info, remind, dynamic VC", emoji="🔧"),
            discord.SelectOption(label="Moderation", value="moderation", description="Mod commands (staff only)", emoji="🔨"),
            discord.SelectOption(label="Ticket", value="ticket", description="Support tickets", emoji="🎫"),
            discord.SelectOption(label="Role", value="role", description="Role menus & reaction roles", emoji="🎭"),
            discord.SelectOption(label="Giveaway", value="giveaway", description="Giveaways (staff only)", emoji="🎁"),
            discord.SelectOption(label="Admin", value="admin", description="Admin commands", emoji="⚙️"),
            discord.SelectOption(label="Config", value="config", description="Bot configuration", emoji="🛠️"),
        ]
        super().__init__(placeholder="📚 Select a category...", options=options)

    async def callback(self, interaction: discord.Interaction):
        category = self.values[0]
        
        embeds = {
            "economy": discord.Embed(
                title="💰 Economy Commands",
                description="Manage your virtual currency",
                color=discord.Color.gold()
            ).add_field(
                name="/economy",
                value="• **balance** - Check wallet/bank\n"
                      "• **daily** - Claim daily reward (24h)\n"
                      "• **work** - Work for coins (1h)\n"
                      "• **deposit** - Move to bank\n"
                      "• **withdraw** - Move from bank\n"
                      "• **transfer** - Send to user\n"
                      "• **leaderboard** - Top 10 richest\n"
                      "• **view member** - Staff: View user balance\n"
                      "• **give** - Staff: Add coins\n"
                      "• **take** - Staff: Remove coins",
                inline=False
            ),
            
            "level": discord.Embed(
                title="📊 Level Commands",
                description="XP and ranking system",
                color=discord.Color.blue()
            ).add_field(
                name="/level",
                value="• **rank** - View your level & XP\n"
                      "• **leaderboard** - Top users by XP\n"
                      "• **rewards** - View level rewards\n"
                      "• **setreward** - Staff: Set level rewards",
                inline=False
            ).add_field(
                name="How XP Works",
                value="• Gain 15-25 XP per message\n"
                      "• 60 second cooldown between gains\n"
                      "• Milestone rewards at level 10, 20, 30, 40, 50+",
                inline=False
            ),
            
            "gamble": discord.Embed(
                title="🎰 Gamble Commands",
                description="Win or lose coins!",
                color=discord.Color.purple()
            ).add_field(
                name="/gamble",
                value="**PvE Mode (vs Bot):**\n"
                      "• 🪙 Coinflip - Heads/Tails (x2)\n"
                      "• 🎲 Dice - Roll vs Bot (x2)\n"
                      "• 🎰 Slots - Match symbols (up to x10)\n"
                      "• ✊ RPS - Rock Paper Scissors (x2)\n\n"
                      "**PvP Mode (vs Player):**\n"
                      "• Challenge another player\n"
                      "• Winner takes the bet!",
                inline=False
            ),
            
            "fun": discord.Embed(
                title="🎉 Fun Commands",
                description="Entertainment commands",
                color=discord.Color.blue()
            ).add_field(
                name="/fun",
                value="• 🎲 Roll - Roll dice (NdS format)\n"
                      "• 🪙 Flip - Flip a coin\n"
                      "• 🎱 8ball - Ask a question\n"
                      "• 🤔 Choose - Pick from options\n"
                      "• ⭐ Rate - Rate something 0-10\n"
                      "• 🔀 Mock - SpOnGeBoB text\n"
                      "• 🔄 Reverse - Reverse text",
                inline=False
            ),
            
            "social": discord.Embed(
                title="🤗 Social Commands",
                description="Interact with other members (results shown publicly)",
                color=discord.Color.pink()
            ).add_field(
                name="/social",
                value="• 🤗 Hug - Hug someone\n"
                      "• 👋 Slap - Slap someone\n"
                      "• 🫳 Pat - Pat someone\n"
                      "• 👆 Poke - Poke someone\n"
                      "• 🙏 High Five - High five someone",
                inline=False
            ),
            
            "utility": discord.Embed(
                title="🔧 Utility Commands",
                description="Useful tools and information",
                color=discord.Color.teal()
            ).add_field(
                name="/info",
                value="• **Server Info** - View server details (public)\n"
                      "• **User Info** - View your profile (public)\n"
                      "• **Bot Info** - View bot info (requires permission)\n"
                      "• **Role Info** - View role details (requires permission)",
                inline=False
            ).add_field(
                name="/remind",
                value="• **Remind Me** - Set a reminder for yourself\n"
                      "• **Remind Others** - Set a reminder for another user (requires permission)\n"
                      "Time format: 10m, 1h, 2h30m, etc.",
                inline=False
            ).add_field(
                name="Dynamic Voice Channels",
                value="Join the designated VC to create your own temporary channel!",
                inline=False
            ),
            
            "moderation": discord.Embed(
                title="🔨 Moderation Commands",
                description="Staff commands (role-restricted)",
                color=discord.Color.red()
            ).add_field(
                name="/moderation",
                value="• **kick** - Kick member\n"
                      "• **ban** - Ban member\n"
                      "• **unban** - Unban member\n"
                      "• **mute** - Mute member\n"
                      "• **unmute** - Remove mute\n"
                      "• **timeout** - Timeout member\n"
                      "• **warn** - Warn member\n"
                      "• **purge** - Delete messages\n"
                      "• **slowmode** - Set channel slowmode\n"
                      "• **lock/unlock** - Lock/unlock channel",
                inline=False
            ),
            
            "ticket": discord.Embed(
                title="🎫 Ticket Commands",
                description="Support ticket system",
                color=discord.Color.orange()
            ).add_field(
                name="/ticket",
                value="• **create** - Open a support ticket\n"
                      "• **close** - Close current ticket\n"
                      "• **add** - Add user to ticket\n"
                      "• **remove** - Remove user from ticket",
                inline=False
            ),
            
            "role": discord.Embed(
                title="🎭 Role Commands",
                description="Role menus and reaction roles (staff only)",
                color=discord.Color.orange()
            ).add_field(
                name="/role",
                value="• **Create Role Menu** - Create dropdown role selection\n"
                      "• **Create Reaction Roles** - Create reaction role message\n"
                      "• **Add Reaction Role** - Add reaction to existing message",
                inline=False
            ),
            
            "giveaway": discord.Embed(
                title="🎁 Giveaway Commands",
                description="Giveaway system (staff only)",
                color=discord.Color.gold()
            ).add_field(
                name="/giveaway",
                value="• **start** - Create a new giveaway\n"
                      "• **reroll** - Pick a new winner\n"
                      "• **end** - End giveaway immediately",
                inline=False
            ),
            
            "admin": discord.Embed(
                title="⚙️ Admin Commands",
                description="Administrative commands (admin only)",
                color=discord.Color.dark_red()
            ).add_field(
                name="/admin",
                value="• **Set XP** - Set user's XP\n"
                      "• **Set Level** - Set user's level\n"
                      "• **Reset User** - Reset user's data\n"
                      "• **List Roles** - List all server roles\n"
                      "• **List Channels** - List all channels",
                inline=False
            ),
            
            "config": discord.Embed(
                title="🔧 Config Commands",
                description="Bot configuration (admin/tech only)",
                color=discord.Color.greyple()
            ).add_field(
                name="/config",
                value="• **Log Channel** - Set logging channel\n"
                      "• **Welcome Channel** - Set welcome messages\n"
                      "• **Mute Role** - Set mute role\n"
                      "• **Starboard** - Configure starboard\n"
                      "• **Join-to-Create VC** - Set dynamic VC\n"
                      "• **View Config** - View current settings\n"
                      "• **Reload Permissions** - Reload discord.jsonc",
                inline=False
            ),
        }
        
        embed = embeds.get(category, discord.Embed(title="Unknown Category"))
        await interaction.response.edit_message(embed=embed)


class HelpView(View):
    """Help category selection view"""
    def __init__(self, user_id: int):
        super().__init__(timeout=180)
        self.user_id = user_id
        self.add_item(HelpCategorySelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class Help(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="help", description="View bot commands")
    async def help_cmd(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="📚 Bot Help",
            description="Select a category to view commands.\n\n"
                       "**Main Commands:**\n"
                       "• `/economy` - Coins & banking\n"
                       "• `/level` - XP & ranks\n"
                       "• `/gamble` - Gambling games\n"
                       "• `/fun` - Fun commands\n"
                       "• `/social` - Social interactions\n"
                       "• `/info` - Server/user/bot info\n"
                       "• `/remind` - Set reminders\n"
                       "• `/ticket` - Support tickets\n"
                       "• `/moderation` - Staff moderation\n"
                       "• `/role` - Role management\n"
                       "• `/giveaway` - Giveaways\n"
                       "• `/admin` - Admin tools\n"
                       "• `/config` - Bot settings",
            color=discord.Color.blurple()
        )
        embed.set_footer(text="Use the dropdown to see detailed help")
        
        view = HelpView(interaction.user.id)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))
