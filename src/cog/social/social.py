"""
Social commands - Hug, Slap, Pat, Poke, High Five
Public results for transparency
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, UserSelect


class SocialActionSelect(Select):
    """Dropdown for social actions"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Hug", value="hug", description="Give someone a hug", emoji="🤗"),
            discord.SelectOption(label="Slap", value="slap", description="Slap someone", emoji="👋"),
            discord.SelectOption(label="Pat", value="pat", description="Pat someone", emoji="🫳"),
            discord.SelectOption(label="Poke", value="poke", description="Poke someone", emoji="👆"),
            discord.SelectOption(label="High Five", value="highfive", description="High five someone", emoji="🙏"),
        ]
        super().__init__(placeholder="💕 Select social action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        view = UserSelectView(action, interaction.user.id)
        await interaction.response.edit_message(content=f"Select who to {action}:", view=view)


class UserSelectView(View):
    """View with user dropdown for social actions"""
    def __init__(self, action: str, user_id: int):
        super().__init__(timeout=60)
        self.action = action
        self.user_id = user_id
        self.add_item(TargetUserSelect(action))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class TargetUserSelect(UserSelect):
    """User select for social actions"""
    def __init__(self, action: str):
        super().__init__(placeholder="Select a member...")
        self.action = action

    async def callback(self, interaction: discord.Interaction):
        member = self.values[0]
        emojis = {
            "hug": "🤗", "slap": "👋", "pat": "🫳", 
            "poke": "👆", "highfive": "🙏"
        }
        verbs = {
            "hug": "hugs", "slap": "slaps", "pat": "pats",
            "poke": "pokes", "highfive": "high-fives"
        }
        emoji = emojis.get(self.action, "💕")
        verb = verbs.get(self.action, self.action)
        
        # Dismiss ephemeral and send PUBLIC result
        await interaction.response.edit_message(content="✅", view=None)
        await interaction.channel.send(f"{emoji} {interaction.user.mention} {verb} {member.mention}!")


class SocialSelectView(View):
    """Social actions view"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(SocialActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class Social(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="social", description="Social actions (hug, slap, pat)")
    async def social_cmd(self, interaction: discord.Interaction):
        view = SocialSelectView(interaction.user.id)
        await interaction.response.send_message(
            "💕 **Social** - Select an action:",
            view=view,
            ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Social(bot))
