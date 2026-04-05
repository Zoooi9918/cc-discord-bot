"""
Gamble commands - PvE and PvP gambling games
/gamble mode:pve - Play against the bot
/gamble mode:pvp - Challenge another player
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Button, Select, Modal, TextInput, UserSelect
import random
from config import config


# ==================== PVE GAME COMPONENTS ====================

class PvEGameSelect(Select):
    """Dropdown to select which PvE game to play"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Coinflip", value="coinflip", description="Heads or tails (win x2)", emoji="🪙"),
            discord.SelectOption(label="Dice", value="dice", description="Roll dice vs bot (win x2)", emoji="🎲"),
            discord.SelectOption(label="Slots", value="slots", description="Slot machine (up to x10)", emoji="🎰"),
            discord.SelectOption(label="RPS", value="rps", description="Rock Paper Scissors (win x2)", emoji="✊"),
        ]
        super().__init__(placeholder="🎮 Select a game...", options=options)

    async def callback(self, interaction: discord.Interaction):
        game = self.values[0]
        modal = PvEBetModal(game)
        await interaction.response.send_modal(modal)


class PvEBetModal(Modal):
    """Modal to enter bet amount for PvE"""
    def __init__(self, game: str):
        super().__init__(title="Enter Bet Amount")
        self.game = game
        self.amount_input = TextInput(
            label="Bet Amount (minimum 10)",
            placeholder="100",
            required=True,
            max_length=10
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = int(self.amount_input.value)
        except ValueError:
            await interaction.response.send_message("❌ Invalid amount.", ephemeral=True)
            return
        
        user_data = config.get_balance(interaction.guild.id, interaction.user.id)
        balance = user_data.get("balance", 0)
        
        if amount < 10:
            await interaction.response.send_message("❌ Minimum bet is 🪙 10", ephemeral=True)
            return
        if amount > balance:
            await interaction.response.send_message(f"❌ You only have 🪙 {balance:,}", ephemeral=True)
            return
        
        if self.game == "coinflip":
            view = PvECoinflipView(interaction.user.id, amount, interaction.channel)
            await interaction.response.send_message(
                f"🪙 **Coinflip** - Bet: {amount:,}\nChoose heads or tails:",
                view=view, ephemeral=True
            )
        elif self.game == "dice":
            await play_pve_dice(interaction, amount)
        elif self.game == "slots":
            await play_pve_slots(interaction, amount)
        elif self.game == "rps":
            view = PvERPSView(interaction.user.id, amount, interaction.channel)
            await interaction.response.send_message(
                f"✊ **Rock Paper Scissors** - Bet: {amount:,}\nMake your choice:",
                view=view, ephemeral=True
            )


class PvECoinflipView(View):
    """Buttons for PvE coinflip"""
    def __init__(self, user_id: int, amount: int, channel):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.amount = amount
        self.channel = channel

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id

    @discord.ui.button(label="Heads", style=discord.ButtonStyle.primary, emoji="🪙")
    async def heads(self, interaction: discord.Interaction, button: Button):
        await play_pve_coinflip(interaction, self.amount, "heads", self.channel)
        self.stop()

    @discord.ui.button(label="Tails", style=discord.ButtonStyle.primary, emoji="🪙")
    async def tails(self, interaction: discord.Interaction, button: Button):
        await play_pve_coinflip(interaction, self.amount, "tails", self.channel)
        self.stop()


class PvERPSView(View):
    """Buttons for PvE RPS"""
    def __init__(self, user_id: int, amount: int, channel):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.amount = amount
        self.channel = channel

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id

    @discord.ui.button(label="Rock", style=discord.ButtonStyle.primary, emoji="🪨")
    async def rock(self, interaction: discord.Interaction, button: Button):
        await play_pve_rps(interaction, self.amount, "rock", self.channel)
        self.stop()

    @discord.ui.button(label="Paper", style=discord.ButtonStyle.primary, emoji="📄")
    async def paper(self, interaction: discord.Interaction, button: Button):
        await play_pve_rps(interaction, self.amount, "paper", self.channel)
        self.stop()

    @discord.ui.button(label="Scissors", style=discord.ButtonStyle.primary, emoji="✂️")
    async def scissors(self, interaction: discord.Interaction, button: Button):
        await play_pve_rps(interaction, self.amount, "scissors", self.channel)
        self.stop()


class PlayAgainView(View):
    """Play again button after game ends"""
    def __init__(self, user_id: int):
        super().__init__(timeout=30)
        self.user_id = user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id

    @discord.ui.button(label="Play Again", style=discord.ButtonStyle.success, emoji="🔄")
    async def play_again(self, interaction: discord.Interaction, button: Button):
        view = PvESelectView(self.user_id)
        user_data = config.get_balance(interaction.guild.id, interaction.user.id)
        balance = user_data.get("balance", 0)
        await interaction.response.edit_message(
            content=f"🎮 **PvE Gamble** - Balance: 🪙 {balance:,}\nSelect a game:",
            view=view
        )
        self.stop()


class PvESelectView(View):
    """Main PvE game select view"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(PvEGameSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== PVE GAME LOGIC ====================

async def play_pve_coinflip(interaction: discord.Interaction, amount: int, choice: str, channel):
    guild_id = interaction.guild.id
    user_id = interaction.user.id
    user = interaction.user
    
    result = random.choice(["heads", "tails"])
    
    if choice == result:
        winnings = amount * 2
        config.add_balance(guild_id, user_id, amount)
        embed = discord.Embed(
            title="🪙 Coinflip - WIN!",
            description=f"{user.mention} bet **{amount:,}** on **{choice.upper()}**\n\n"
                       f"Result: **{result.upper()}**\n"
                       f"✅ Won **🪙 {winnings:,}**!",
            color=discord.Color.green()
        )
    else:
        config.add_balance(guild_id, user_id, -amount)
        embed = discord.Embed(
            title="🪙 Coinflip - LOSE",
            description=f"{user.mention} bet **{amount:,}** on **{choice.upper()}**\n\n"
                       f"Result: **{result.upper()}**\n"
                       f"❌ Lost **🪙 {amount:,}**",
            color=discord.Color.red()
        )
    
    # Update ephemeral message
    view = PlayAgainView(user_id)
    await interaction.response.edit_message(content="Game finished!", view=view)
    
    # Send public result
    await channel.send(embed=embed)


async def play_pve_dice(interaction: discord.Interaction, amount: int):
    guild_id = interaction.guild.id
    user_id = interaction.user.id
    user = interaction.user
    channel = interaction.channel
    
    user_roll = random.randint(1, 6) + random.randint(1, 6)
    bot_roll = random.randint(1, 6) + random.randint(1, 6)
    
    if user_roll > bot_roll:
        winnings = amount * 2
        config.add_balance(guild_id, user_id, amount)
        embed = discord.Embed(
            title="🎲 Dice - WIN!",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"You: **{user_roll}** vs Bot: **{bot_roll}**\n"
                       f"✅ Won **🪙 {winnings:,}**!",
            color=discord.Color.green()
        )
    elif user_roll < bot_roll:
        config.add_balance(guild_id, user_id, -amount)
        embed = discord.Embed(
            title="🎲 Dice - LOSE",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"You: **{user_roll}** vs Bot: **{bot_roll}**\n"
                       f"❌ Lost **🪙 {amount:,}**",
            color=discord.Color.red()
        )
    else:
        embed = discord.Embed(
            title="🎲 Dice - TIE",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"You: **{user_roll}** vs Bot: **{bot_roll}**\n"
                       f"🤝 It's a tie! No change.",
            color=discord.Color.gold()
        )
    
    view = PlayAgainView(user_id)
    await interaction.response.send_message("Game finished!", view=view, ephemeral=True)
    await channel.send(embed=embed)


async def play_pve_slots(interaction: discord.Interaction, amount: int):
    guild_id = interaction.guild.id
    user_id = interaction.user.id
    user = interaction.user
    channel = interaction.channel
    
    symbols = ["🍎", "🍊", "🍋", "🍇", "🍒", "💎", "7️⃣"]
    weights = [20, 20, 20, 15, 15, 7, 3]
    
    result = random.choices(symbols, weights, k=3)
    display = " ".join(result)
    
    if result[0] == result[1] == result[2]:
        if result[0] == "7️⃣":
            multiplier = 10
        elif result[0] == "💎":
            multiplier = 5
        else:
            multiplier = 3
        winnings = amount * multiplier
        config.add_balance(guild_id, user_id, winnings - amount)
        embed = discord.Embed(
            title="🎰 Slots - JACKPOT!",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"[ {display} ]\n\n"
                       f"🎉 Won **🪙 {winnings:,}** (x{multiplier})!",
            color=discord.Color.gold()
        )
    elif result[0] == result[1] or result[1] == result[2]:
        winnings = amount * 2
        config.add_balance(guild_id, user_id, amount)
        embed = discord.Embed(
            title="🎰 Slots - WIN!",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"[ {display} ]\n\n"
                       f"✅ Won **🪙 {winnings:,}** (x2)!",
            color=discord.Color.green()
        )
    else:
        config.add_balance(guild_id, user_id, -amount)
        embed = discord.Embed(
            title="🎰 Slots - LOSE",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"[ {display} ]\n\n"
                       f"❌ Lost **🪙 {amount:,}**",
            color=discord.Color.red()
        )
    
    view = PlayAgainView(user_id)
    await interaction.response.send_message("Game finished!", view=view, ephemeral=True)
    await channel.send(embed=embed)


async def play_pve_rps(interaction: discord.Interaction, amount: int, choice: str, channel):
    guild_id = interaction.guild.id
    user_id = interaction.user.id
    user = interaction.user
    
    bot_choice = random.choice(["rock", "paper", "scissors"])
    emojis = {"rock": "🪨", "paper": "📄", "scissors": "✂️"}
    
    if choice == bot_choice:
        embed = discord.Embed(
            title="✊ RPS - TIE",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"You: {emojis[choice]} vs Bot: {emojis[bot_choice]}\n\n"
                       f"🤝 It's a tie! No change.",
            color=discord.Color.gold()
        )
    elif (choice == "rock" and bot_choice == "scissors") or \
         (choice == "paper" and bot_choice == "rock") or \
         (choice == "scissors" and bot_choice == "paper"):
        winnings = amount * 2
        config.add_balance(guild_id, user_id, amount)
        embed = discord.Embed(
            title="✊ RPS - WIN!",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"You: {emojis[choice]} vs Bot: {emojis[bot_choice]}\n\n"
                       f"✅ Won **🪙 {winnings:,}**!",
            color=discord.Color.green()
        )
    else:
        config.add_balance(guild_id, user_id, -amount)
        embed = discord.Embed(
            title="✊ RPS - LOSE",
            description=f"{user.mention} bet **{amount:,}**\n\n"
                       f"You: {emojis[choice]} vs Bot: {emojis[bot_choice]}\n\n"
                       f"❌ Lost **🪙 {amount:,}**",
            color=discord.Color.red()
        )
    
    view = PlayAgainView(user_id)
    await interaction.response.edit_message(content="Game finished!", view=view)
    await channel.send(embed=embed)


# ==================== PVP GAME COMPONENTS ====================

class PvPGameSelect(Select):
    """Dropdown to select which PvP game to play"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Coinflip", value="coinflip", description="Both bet, coin decides winner", emoji="🪙"),
            discord.SelectOption(label="Dice", value="dice", description="Both roll dice, higher wins", emoji="🎲"),
            discord.SelectOption(label="RPS", value="rps", description="Rock Paper Scissors duel", emoji="✊"),
        ]
        super().__init__(placeholder="⚔️ Select a PvP game...", options=options)

    async def callback(self, interaction: discord.Interaction):
        game = self.values[0]
        view = PvPUserSelectView(game, interaction.user.id)
        await interaction.response.edit_message(
            content=f"⚔️ **{game.upper()}** - Select opponent:",
            view=view
        )


class PvPUserSelectView(View):
    """View with user selector for PvP"""
    def __init__(self, game: str, challenger_id: int):
        super().__init__(timeout=60)
        self.game = game
        self.challenger_id = challenger_id
        self.add_item(PvPUserSelect(game))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.challenger_id


class PvPUserSelect(UserSelect):
    """User dropdown for PvP opponent selection"""
    def __init__(self, game: str):
        super().__init__(placeholder="Select an opponent...")
        self.game = game

    async def callback(self, interaction: discord.Interaction):
        opponent = self.values[0]
        
        if opponent.bot:
            await interaction.response.edit_message(content="❌ Can't challenge a bot!", view=None)
            return
        if opponent.id == interaction.user.id:
            await interaction.response.edit_message(content="❌ Can't challenge yourself!", view=None)
            return
        
        modal = PvPBetModal(self.game, opponent)
        await interaction.response.send_modal(modal)


class PvPBetModal(Modal):
    """Modal to enter bet amount for PvP"""
    def __init__(self, game: str, opponent: discord.Member):
        super().__init__(title="Enter Bet Amount")
        self.game = game
        self.opponent = opponent
        self.amount_input = TextInput(
            label="Bet Amount (both players must have this)",
            placeholder="100",
            required=True,
            max_length=10
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = int(self.amount_input.value)
        except ValueError:
            await interaction.response.send_message("❌ Invalid amount.", ephemeral=True)
            return
        
        if amount < 10:
            await interaction.response.send_message("❌ Minimum bet is 🪙 10", ephemeral=True)
            return
        
        # Check challenger balance
        challenger_data = config.get_balance(interaction.guild.id, interaction.user.id)
        if challenger_data.get("balance", 0) < amount:
            await interaction.response.send_message(f"❌ You only have 🪙 {challenger_data.get('balance', 0):,}", ephemeral=True)
            return
        
        # Check opponent balance
        opponent_data = config.get_balance(interaction.guild.id, self.opponent.id)
        if opponent_data.get("balance", 0) < amount:
            await interaction.response.send_message(f"❌ {self.opponent.display_name} only has 🪙 {opponent_data.get('balance', 0):,}", ephemeral=True)
            return
        
        # Send challenge
        view = PvPChallengeView(self.game, interaction.user, self.opponent, amount)
        embed = discord.Embed(
            title=f"⚔️ PvP Challenge - {self.game.upper()}",
            description=f"{interaction.user.mention} challenges {self.opponent.mention}!\n\n"
                       f"💰 Bet: **🪙 {amount:,}** each\n"
                       f"🏆 Winner takes all!\n\n"
                       f"{self.opponent.mention}, do you accept?",
            color=discord.Color.blue()
        )
        
        # Send ephemeral confirmation to challenger
        await interaction.response.send_message(f"✅ Challenge sent to {self.opponent.mention}!", ephemeral=True)
        
        # Send public challenge
        await interaction.channel.send(embed=embed, view=view)


class PvPChallengeView(View):
    """Accept/Reject buttons for PvP challenge"""
    def __init__(self, game: str, challenger: discord.Member, opponent: discord.Member, amount: int):
        super().__init__(timeout=60)
        self.game = game
        self.challenger = challenger
        self.opponent = opponent
        self.amount = amount

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.opponent.id:
            return True
        await interaction.response.send_message("❌ Only the challenged player can respond!", ephemeral=True)
        return False

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.success, emoji="✅")
    async def accept(self, interaction: discord.Interaction, button: Button):
        # Re-verify balances
        challenger_data = config.get_balance(interaction.guild.id, self.challenger.id)
        opponent_data = config.get_balance(interaction.guild.id, self.opponent.id)
        
        if challenger_data.get("balance", 0) < self.amount:
            await interaction.response.edit_message(
                content=f"❌ {self.challenger.mention} no longer has enough coins!",
                embed=None, view=None
            )
            self.stop()
            return
        
        if opponent_data.get("balance", 0) < self.amount:
            await interaction.response.edit_message(
                content=f"❌ {self.opponent.mention} no longer has enough coins!",
                embed=None, view=None
            )
            self.stop()
            return
        
        # Start the game
        if self.game == "coinflip":
            await start_pvp_coinflip(interaction, self.challenger, self.opponent, self.amount)
        elif self.game == "dice":
            await start_pvp_dice(interaction, self.challenger, self.opponent, self.amount)
        elif self.game == "rps":
            await start_pvp_rps(interaction, self.challenger, self.opponent, self.amount)
        
        self.stop()

    @discord.ui.button(label="Reject", style=discord.ButtonStyle.danger, emoji="❌")
    async def reject(self, interaction: discord.Interaction, button: Button):
        embed = discord.Embed(
            title="⚔️ Challenge Declined",
            description=f"{self.opponent.mention} rejected {self.challenger.mention}'s challenge.",
            color=discord.Color.red()
        )
        await interaction.response.edit_message(embed=embed, view=None)
        self.stop()

    async def on_timeout(self):
        pass  # Message will remain but buttons disabled


# ==================== PVP GAME LOGIC ====================

async def start_pvp_coinflip(interaction: discord.Interaction, p1: discord.Member, p2: discord.Member, amount: int):
    """PvP Coinflip - p1 picks, coin flip decides"""
    guild_id = interaction.guild.id
    
    # p1 chooses heads, p2 gets tails
    result = random.choice(["heads", "tails"])
    
    if result == "heads":
        winner, loser = p1, p2
    else:
        winner, loser = p2, p1
    
    # Transfer coins
    config.add_balance(guild_id, loser.id, -amount)
    config.add_balance(guild_id, winner.id, amount)
    
    embed = discord.Embed(
        title="🪙 PvP Coinflip - Result!",
        description=f"{p1.mention} (Heads) vs {p2.mention} (Tails)\n\n"
                   f"**Result: {result.upper()}**\n\n"
                   f"🏆 {winner.mention} wins **🪙 {amount:,}** from {loser.mention}!",
        color=discord.Color.gold()
    )
    
    await interaction.response.edit_message(embed=embed, view=None)


async def start_pvp_dice(interaction: discord.Interaction, p1: discord.Member, p2: discord.Member, amount: int):
    """PvP Dice - both roll, higher wins"""
    guild_id = interaction.guild.id
    
    p1_roll = random.randint(1, 6) + random.randint(1, 6)
    p2_roll = random.randint(1, 6) + random.randint(1, 6)
    
    if p1_roll > p2_roll:
        winner, loser = p1, p2
        config.add_balance(guild_id, p2.id, -amount)
        config.add_balance(guild_id, p1.id, amount)
        result_text = f"🏆 {winner.mention} wins **🪙 {amount:,}** from {loser.mention}!"
        color = discord.Color.gold()
    elif p2_roll > p1_roll:
        winner, loser = p2, p1
        config.add_balance(guild_id, p1.id, -amount)
        config.add_balance(guild_id, p2.id, amount)
        result_text = f"🏆 {winner.mention} wins **🪙 {amount:,}** from {loser.mention}!"
        color = discord.Color.gold()
    else:
        result_text = "🤝 It's a tie! No coins exchanged."
        color = discord.Color.blue()
    
    embed = discord.Embed(
        title="🎲 PvP Dice - Result!",
        description=f"{p1.mention}: **{p1_roll}** vs {p2.mention}: **{p2_roll}**\n\n"
                   f"{result_text}",
        color=color
    )
    
    await interaction.response.edit_message(embed=embed, view=None)


async def start_pvp_rps(interaction: discord.Interaction, p1: discord.Member, p2: discord.Member, amount: int):
    """PvP RPS - both players choose via DM or ephemeral, then reveal"""
    # Edit challenge message to show game started
    embed = discord.Embed(
        title="✊ PvP Rock Paper Scissors",
        description=f"{p1.mention} vs {p2.mention}\n"
                   f"💰 Bet: **🪙 {amount:,}** each\n\n"
                   f"Both players, make your choice!",
        color=discord.Color.blue()
    )
    await interaction.response.edit_message(embed=embed, view=None)
    
    # Create tracking for choices
    choices = {}
    
    # Send ephemeral choice views to both players
    p1_view = PvPRPSChoiceView(p1.id, p2.id, p1, p2, amount, choices, interaction.channel)
    p2_view = PvPRPSChoiceView(p2.id, p1.id, p1, p2, amount, choices, interaction.channel)
    
    await interaction.channel.send(
        f"{p1.mention} - Make your choice:",
        view=p1_view,
        delete_after=60
    )
    await interaction.channel.send(
        f"{p2.mention} - Make your choice:",
        view=p2_view,
        delete_after=60
    )


class PvPRPSChoiceView(View):
    """RPS choice buttons for PvP - each player gets their own"""
    def __init__(self, player_id: int, opponent_id: int, p1: discord.Member, p2: discord.Member, 
                 amount: int, choices: dict, channel):
        super().__init__(timeout=60)
        self.player_id = player_id
        self.opponent_id = opponent_id
        self.p1 = p1
        self.p2 = p2
        self.amount = amount
        self.choices = choices
        self.channel = channel

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.player_id:
            await interaction.response.send_message("❌ This isn't your choice!", ephemeral=True)
            return False
        return True

    async def make_choice(self, interaction: discord.Interaction, choice: str):
        if self.player_id in self.choices:
            await interaction.response.send_message("❌ You already chose!", ephemeral=True)
            return
        
        self.choices[self.player_id] = choice
        await interaction.response.edit_message(content=f"✅ You chose **{choice}**! Waiting for opponent...", view=None)
        
        # Check if both have chosen
        if self.p1.id in self.choices and self.p2.id in self.choices:
            await self.resolve_game()
        
        self.stop()

    async def resolve_game(self):
        guild_id = self.channel.guild.id
        p1_choice = self.choices[self.p1.id]
        p2_choice = self.choices[self.p2.id]
        emojis = {"rock": "🪨", "paper": "📄", "scissors": "✂️"}
        
        if p1_choice == p2_choice:
            result_text = "🤝 It's a tie! No coins exchanged."
            color = discord.Color.blue()
        elif (p1_choice == "rock" and p2_choice == "scissors") or \
             (p1_choice == "paper" and p2_choice == "rock") or \
             (p1_choice == "scissors" and p2_choice == "paper"):
            config.add_balance(guild_id, self.p2.id, -self.amount)
            config.add_balance(guild_id, self.p1.id, self.amount)
            result_text = f"🏆 {self.p1.mention} wins **🪙 {self.amount:,}** from {self.p2.mention}!"
            color = discord.Color.gold()
        else:
            config.add_balance(guild_id, self.p1.id, -self.amount)
            config.add_balance(guild_id, self.p2.id, self.amount)
            result_text = f"🏆 {self.p2.mention} wins **🪙 {self.amount:,}** from {self.p1.mention}!"
            color = discord.Color.gold()
        
        embed = discord.Embed(
            title="✊ PvP RPS - Result!",
            description=f"{self.p1.mention}: {emojis[p1_choice]} vs {self.p2.mention}: {emojis[p2_choice]}\n\n"
                       f"{result_text}",
            color=color
        )
        
        await self.channel.send(embed=embed)

    @discord.ui.button(label="Rock", style=discord.ButtonStyle.primary, emoji="🪨")
    async def rock(self, interaction: discord.Interaction, button: Button):
        await self.make_choice(interaction, "rock")

    @discord.ui.button(label="Paper", style=discord.ButtonStyle.primary, emoji="📄")
    async def paper(self, interaction: discord.Interaction, button: Button):
        await self.make_choice(interaction, "paper")

    @discord.ui.button(label="Scissors", style=discord.ButtonStyle.primary, emoji="✂️")
    async def scissors(self, interaction: discord.Interaction, button: Button):
        await self.make_choice(interaction, "scissors")


# ==================== MAIN SELECT VIEW ====================

class GambleModeSelect(Select):
    """Initial mode selection: PvE or PvP"""
    def __init__(self):
        options = [
            discord.SelectOption(label="PvE - Play vs Bot", value="pve", description="Gamble against the bot", emoji="🤖"),
            discord.SelectOption(label="PvP - Challenge Player", value="pvp", description="Challenge another player", emoji="⚔️"),
        ]
        super().__init__(placeholder="🎰 Select mode...", options=options)

    async def callback(self, interaction: discord.Interaction):
        mode = self.values[0]
        
        if mode == "pve":
            user_data = config.get_balance(interaction.guild.id, interaction.user.id)
            balance = user_data.get("balance", 0)
            view = PvESelectView(interaction.user.id)
            await interaction.response.edit_message(
                content=f"🎮 **PvE Gamble** - Balance: 🪙 {balance:,}\nSelect a game:",
                view=view
            )
        else:
            view = PvPSelectView(interaction.user.id)
            await interaction.response.edit_message(
                content="⚔️ **PvP Challenge** - Select a game:",
                view=view
            )


class GambleModeView(View):
    """Main gamble mode selection view"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(GambleModeSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class PvPSelectView(View):
    """PvP game selection view"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(PvPGameSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== GAMBLE COG ====================

class Gamble(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="gamble", description="Gambling games - PvE or PvP")
    async def gamble_cmd(self, interaction: discord.Interaction):
        user_data = config.get_balance(interaction.guild.id, interaction.user.id)
        balance = user_data.get("balance", 0)
        
        view = GambleModeView(interaction.user.id)
        await interaction.response.send_message(
            f"🎰 **Gamble** - Balance: 🪙 {balance:,}\nSelect mode:",
            view=view,
            ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Gamble(bot))
