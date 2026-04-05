"""
Fun commands - Games, Social, Random
Uses dropdown for action selection, modals for text input
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, Modal, TextInput, UserSelect
import random


# ==================== FUN UI COMPONENTS ====================

class FunActionSelect(Select):
    """Dropdown to select fun action"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Roll Dice", value="roll", description="Roll dice (e.g., 2d6)", emoji="🎲"),
            discord.SelectOption(label="Flip Coin", value="flip", description="Flip a coin", emoji="🪙"),
            discord.SelectOption(label="8 Ball", value="8ball", description="Ask the magic 8-ball", emoji="🎱"),
            discord.SelectOption(label="Choose", value="choose", description="Pick from options", emoji="🤔"),
            discord.SelectOption(label="Rate", value="rate", description="Rate something 0-10", emoji="⭐"),
            discord.SelectOption(label="Mock Text", value="mock", description="SpOnGeBoB text", emoji="🔀"),
            discord.SelectOption(label="Reverse Text", value="reverse", description="Reverse text", emoji="🔄"),
        ]
        super().__init__(placeholder="🎉 Select an action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        # Actions that need no input
        if action == "flip":
            result = random.choice(["Heads", "Tails"])
            await interaction.response.edit_message(content=f"🪙 **{result}!**", view=None)
            return
        
        # Actions that need text input
        if action == "roll":
            modal = DiceModal()
        elif action == "8ball":
            modal = EightBallModal()
        elif action == "choose":
            modal = ChooseModal()
        elif action == "rate":
            modal = RateModal()
        elif action == "mock":
            modal = TextTransformModal("mock")
        elif action == "reverse":
            modal = TextTransformModal("reverse")
        else:
            return
        
        await interaction.response.send_modal(modal)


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
        # Store action and show user select
        view = UserSelectView(action)
        await interaction.response.edit_message(content=f"Select who to {action}:", view=view)


class UserSelectView(View):
    """View with user dropdown for social actions"""
    def __init__(self, action: str):
        super().__init__(timeout=60)
        self.action = action
        self.add_item(TargetUserSelect(action))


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


# ==================== MODALS ====================

class DiceModal(Modal):
    def __init__(self):
        super().__init__(title="Roll Dice")
        self.dice_input = TextInput(
            label="Dice (e.g., 2d6, 1d20)",
            placeholder="1d6",
            default="1d6",
            required=True,
            max_length=10
        )
        self.add_item(self.dice_input)

    async def on_submit(self, interaction: discord.Interaction):
        dice = self.dice_input.value
        try:
            parts = dice.lower().split("d")
            num = int(parts[0]) if parts[0] else 1
            sides = int(parts[1])
            if num < 1 or num > 100 or sides < 2 or sides > 1000:
                raise ValueError
            rolls = [random.randint(1, sides) for _ in range(num)]
            total = sum(rolls)
            await interaction.response.send_message(f"🎲 {dice}: {rolls} = **{total}**")
        except:
            await interaction.response.send_message("Invalid format. Use NdS (e.g., 2d6)", ephemeral=True)


class EightBallModal(Modal):
    def __init__(self):
        super().__init__(title="Ask the 8-Ball")
        self.question_input = TextInput(
            label="Your question",
            placeholder="Will I win the lottery?",
            required=True,
            max_length=200
        )
        self.add_item(self.question_input)

    async def on_submit(self, interaction: discord.Interaction):
        question = self.question_input.value
        responses = [
            "Yes.", "No.", "Maybe.", "Absolutely!", "Definitely not.",
            "Ask again later.", "It is certain.", "Very doubtful.",
            "Most likely.", "Cannot predict now.", "Without a doubt.",
            "Don't count on it.", "Outlook good.", "Outlook not so good."
        ]
        await interaction.response.send_message(f"🎱 Q: {question}\n**A: {random.choice(responses)}**")


class ChooseModal(Modal):
    def __init__(self):
        super().__init__(title="Choose For Me")
        self.options_input = TextInput(
            label="Options (comma-separated)",
            placeholder="Pizza, Burger, Sushi",
            required=True,
            max_length=200
        )
        self.add_item(self.options_input)

    async def on_submit(self, interaction: discord.Interaction):
        options = self.options_input.value
        choices = [c.strip() for c in options.split(",") if c.strip()]
        if len(choices) < 2:
            await interaction.response.send_message("Provide at least 2 options", ephemeral=True)
            return
        await interaction.response.send_message(f"🤔 I choose: **{random.choice(choices)}**")


class RateModal(Modal):
    def __init__(self):
        super().__init__(title="Rate Something")
        self.thing_input = TextInput(
            label="What to rate?",
            placeholder="Pineapple on pizza",
            required=True,
            max_length=100
        )
        self.add_item(self.thing_input)

    async def on_submit(self, interaction: discord.Interaction):
        thing = self.thing_input.value
        rating = random.randint(0, 10)
        stars = "⭐" * rating + "☆" * (10 - rating)
        await interaction.response.send_message(f"I rate **{thing}**: {rating}/10\n{stars}")


class TextTransformModal(Modal):
    def __init__(self, transform_type: str):
        super().__init__(title="Mock Text" if transform_type == "mock" else "Reverse Text")
        self.transform_type = transform_type
        self.text_input = TextInput(
            label="Enter text",
            placeholder="Type something here",
            required=True,
            max_length=500
        )
        self.add_item(self.text_input)

    async def on_submit(self, interaction: discord.Interaction):
        text = self.text_input.value
        if self.transform_type == "mock":
            result = "".join(c.upper() if i % 2 else c.lower() for i, c in enumerate(text))
        else:
            result = text[::-1]
        await interaction.response.send_message(result)


# ==================== MAIN VIEWS ====================

class FunSelectView(View):
    """Main fun view with action dropdown"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(FunActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class SocialSelectView(View):
    """Social actions view"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(SocialActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== FUN COG ====================

class Fun(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="fun", description="Fun commands (games, random)")
    async def fun_cmd(self, interaction: discord.Interaction):
        view = FunSelectView(interaction.user.id)
        await interaction.response.send_message(
            "🎉 **Fun** - Select an action:",
            view=view,
            ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Fun(bot))
