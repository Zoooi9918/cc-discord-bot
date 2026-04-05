import os
import sys

# Add src to path for imports
sys.path.insert(0, os.path.dirname(__file__))

import discord
from discord.ext import commands
from dotenv import load_dotenv
from config import ConfigManager

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

# Load guild ID from guild_config.jsonc
config_manager = ConfigManager()
GUILD_ID = config_manager.get_guild_id()

intents = discord.Intents.default()
intents.members = True  # Required for member events
intents.message_content = True  # Required for custom commands

bot = commands.Bot(command_prefix="!", intents=intents)

# Reorganized cogs with command groups to stay under 100 commands
# Each folder contains one command group
COGS = [
    # Admin (/admin)
    "cog.admin.admin",
    # Config (/config)
    "cog.config.config",
    # Moderation (/moderation)
    "cog.moderation.moderation",
    # Economy (/economy)
    "cog.economy.economy",
    # Gamble (/gamble - PvE and PvP)
    "cog.gamble.gamble",
    # Level (/level)
    "cog.level.level",
    # Fun (/fun)
    "cog.fun.fun",
    # Social (/social)
    "cog.social.social",
    # Help (/help)
    "cog.help.help",
    # Ticket (/ticket)
    "cog.ticket.ticket",
    # Giveaway (/giveaway)
    "cog.giveaway.giveaway",
    # Role (/role)
    "cog.role.role",
    # Info (/info)
    "cog.info.info",
    # Remind (/remind)
    "cog.remind.remind",
    # Utility (Dynamic VC)
    "cog.utility.utility",
]


@bot.event
async def on_ready():
    print(f"{bot.user} has connected to Discord!")
    print(f"Bot is in {len(bot.guilds)} guild(s)")
    # Clear existing commands to avoid redundancy
    bot.tree.clear_commands(guild=guild)
    bot.tree.clear_commands(guild=None)

    if GUILD_ID:
        guild = discord.Object(id=int(GUILD_ID))
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
        print(f"Cleared and synced commands to guild {GUILD_ID}")
    else:
        await bot.tree.sync()
        print("Cleared and synced commands globally")


async def load_cogs():
    for cog in COGS:
        try:
            await bot.load_extension(cog)
            print(f"✅ Loaded: {cog}")
        except Exception as e:
            print(f"❌ Failed to load {cog}: {e}")


async def main():
    async with bot:
        await load_cogs()
        await bot.start(TOKEN)


if __name__ == "__main__":
    import asyncio
    if not TOKEN:
        raise ValueError("DISCORD_TOKEN not found in environment variables")
    asyncio.run(main())
