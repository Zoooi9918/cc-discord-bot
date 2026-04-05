"""
Giveaway commands - Create and manage giveaways
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, Modal, TextInput
import random
import asyncio
from datetime import datetime, timedelta
from permissions import require_permission


class GiveawayActionSelect(Select):
    """Dropdown for giveaway actions"""
    def __init__(self, cog):
        self.cog = cog
        options = [
            discord.SelectOption(label="Start Giveaway", value="start", description="Create a new giveaway", emoji="🎉"),
            discord.SelectOption(label="Reroll Winner", value="reroll", description="Pick a new winner", emoji="🔄"),
            discord.SelectOption(label="End Now", value="end", description="End giveaway immediately", emoji="⏹️"),
        ]
        super().__init__(placeholder="🎉 Select action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "start":
            modal = GiveawayStartModal(self.cog)
            await interaction.response.send_modal(modal)
        elif action == "reroll":
            modal = GiveawayRerollModal()
            await interaction.response.send_modal(modal)
        elif action == "end":
            modal = GiveawayEndModal(self.cog)
            await interaction.response.send_modal(modal)


class GiveawayMenuView(View):
    """Main giveaway menu"""
    def __init__(self, user_id: int, cog):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.cog = cog
        self.add_item(GiveawayActionSelect(cog))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class GiveawayStartModal(Modal):
    def __init__(self, cog):
        super().__init__(title="Start Giveaway")
        self.cog = cog
        self.prize = TextInput(label="Prize", placeholder="What are you giving away?", required=True, max_length=100)
        self.duration = TextInput(label="Duration (e.g., 1h, 30m, 1d)", placeholder="1h", required=True, max_length=10)
        self.winners = TextInput(label="Number of Winners", placeholder="1", required=False, default="1", max_length=2)
        self.add_item(self.prize)
        self.add_item(self.duration)
        self.add_item(self.winners)

    async def on_submit(self, interaction: discord.Interaction):
        units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
        try:
            unit = self.duration.value[-1].lower()
            value = int(self.duration.value[:-1])
            seconds = value * units.get(unit, 60)
            num_winners = int(self.winners.value or "1")
        except:
            await interaction.response.send_message("❌ Invalid format", ephemeral=True)
            return
        
        end_time = datetime.utcnow() + timedelta(seconds=seconds)
        
        embed = discord.Embed(
            title="🎉 GIVEAWAY",
            description=f"**Prize:** {self.prize.value}\n**Winners:** {num_winners}\n**Ends:** <t:{int(end_time.timestamp())}:R>\n\nReact with 🎉 to enter!",
            color=discord.Color.gold()
        )
        embed.set_footer(text=f"Hosted by {interaction.user}")
        
        await interaction.response.send_message(embed=embed)
        msg = await interaction.original_response()
        await msg.add_reaction("🎉")
        
        # Store giveaway data
        self.cog.giveaways[msg.id] = {
            "end_time": end_time,
            "prize": self.prize.value,
            "winners": num_winners,
            "host_id": interaction.user.id,
            "channel_id": interaction.channel.id,
            "guild_id": interaction.guild.id
        }
        
        # Schedule end
        await asyncio.sleep(seconds)
        await self.cog._end_giveaway(msg.id)


class GiveawayRerollModal(Modal):
    def __init__(self):
        super().__init__(title="Reroll Giveaway")
        self.message_id = TextInput(label="Giveaway Message ID", placeholder="123456789012345678", required=True, max_length=20)
        self.add_item(self.message_id)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            msg = await interaction.channel.fetch_message(int(self.message_id.value))
        except:
            await interaction.response.send_message("❌ Message not found", ephemeral=True)
            return
        
        participants = []
        for reaction in msg.reactions:
            if str(reaction.emoji) == "🎉":
                async for user in reaction.users():
                    if not user.bot:
                        participants.append(user)
        
        if not participants:
            await interaction.response.send_message("❌ No participants found", ephemeral=True)
            return
        
        winner = random.choice(participants)
        await interaction.response.send_message(f"🎉 New winner: {winner.mention}!")


class GiveawayEndModal(Modal):
    def __init__(self, cog):
        super().__init__(title="End Giveaway")
        self.cog = cog
        self.message_id = TextInput(label="Giveaway Message ID", placeholder="123456789012345678", required=True, max_length=20)
        self.add_item(self.message_id)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            msg_id = int(self.message_id.value)
        except:
            await interaction.response.send_message("❌ Invalid message ID", ephemeral=True)
            return
        
        if msg_id in self.cog.giveaways:
            await self.cog._end_giveaway(msg_id)
            await interaction.response.send_message("✅ Giveaway ended", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Giveaway not found", ephemeral=True)


class Giveaway(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.giveaways = {}

    @app_commands.command(name="giveaway", description="Giveaway system")
    @require_permission("admin", "operations")
    async def giveaway_cmd(self, interaction: discord.Interaction):
        view = GiveawayMenuView(interaction.user.id, self)
        await interaction.response.send_message("🎉 **Giveaway** - Select action:", view=view, ephemeral=True)

    async def _end_giveaway(self, message_id: int):
        if message_id not in self.giveaways:
            return
        
        data = self.giveaways.pop(message_id)
        channel = self.bot.get_channel(data["channel_id"])
        if not channel:
            return
        
        try:
            message = await channel.fetch_message(message_id)
        except:
            return
        
        participants = []
        for reaction in message.reactions:
            if str(reaction.emoji) == "🎉":
                async for user in reaction.users():
                    if not user.bot:
                        participants.append(user)
        
        if not participants:
            await channel.send("🎉 Giveaway ended! No valid participants.")
            return
        
        winners_list = random.sample(participants, min(data["winners"], len(participants)))
        winners_mentions = ", ".join(w.mention for w in winners_list)
        
        embed = discord.Embed(
            title="🎉 GIVEAWAY ENDED",
            description=f"**Prize:** {data['prize']}\n**Winners:** {winners_mentions}",
            color=discord.Color.green()
        )
        await channel.send(f"🎉 Congratulations {winners_mentions}!", embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Giveaway(bot))
