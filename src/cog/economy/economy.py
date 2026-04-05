"""
Economy commands - Balance, Daily, Work, Banking
Uses interactive dropdowns and modals for better UX
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Button, Select, Modal, TextInput, UserSelect
import random
from datetime import datetime, timedelta
from config import config
from permissions import permissions, log_action


# ==================== ECONOMY UI COMPONENTS ====================

class EconomyActionSelect(Select):
    """Dropdown for economy actions"""
    def __init__(self, is_staff: bool = False):
        options = [
            discord.SelectOption(label="Balance", value="balance", description="Check your wallet and bank", emoji="💰"),
            discord.SelectOption(label="Daily", value="daily", description="Claim daily reward (24h cooldown)", emoji="📅"),
            discord.SelectOption(label="Work", value="work", description="Work for coins (1h cooldown)", emoji="👷"),
            discord.SelectOption(label="Deposit", value="deposit", description="Move coins to bank", emoji="🏦"),
            discord.SelectOption(label="Withdraw", value="withdraw", description="Move coins from bank", emoji="💵"),
            discord.SelectOption(label="Transfer", value="transfer", description="Send coins to another user", emoji="💸"),
            discord.SelectOption(label="Leaderboard", value="leaderboard", description="View richest members", emoji="🏆"),
            discord.SelectOption(label="View Member", value="view_member", description="View a member's profile", emoji="👁️"),
        ]
        
        if is_staff:
            options.append(discord.SelectOption(label="Give (Staff)", value="give", description="Add coins to a user", emoji="🎁"))
            options.append(discord.SelectOption(label="Take (Staff)", value="take", description="Remove coins from a user", emoji="🚫"))
        
        super().__init__(placeholder="💰 Select an action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        guild_id = interaction.guild.id
        user_id = interaction.user.id
        
        if action == "balance":
            await show_balance(interaction, guild_id, user_id)
        elif action == "daily":
            await claim_daily(interaction, guild_id, user_id)
        elif action == "work":
            await do_work(interaction, guild_id, user_id)
        elif action == "deposit":
            modal = DepositModal()
            await interaction.response.send_modal(modal)
        elif action == "withdraw":
            modal = WithdrawModal()
            await interaction.response.send_modal(modal)
        elif action == "transfer":
            view = TransferUserSelectView(interaction.user.id)
            await interaction.response.edit_message(content="💸 **Transfer** - Select recipient:", view=view)
        elif action == "leaderboard":
            await show_leaderboard(interaction, guild_id)
        elif action == "view_member":
            # Everyone can view members - behavior differs based on permission
            view = ViewMemberSelectView(interaction.user.id)
            await interaction.response.edit_message(content="👁️ **View Member** - Select user:", view=view)
        elif action == "give":
            if not permissions.has_permission(interaction.user, "finance"):
                await interaction.response.send_message("❌ No permission (requires Finance role)", ephemeral=True)
                return
            view = StaffGiveUserSelectView(interaction.user.id)
            await interaction.response.edit_message(content="🎁 **Give Coins** - Select user:", view=view)
        elif action == "take":
            if not permissions.has_permission(interaction.user, "finance"):
                await interaction.response.send_message("❌ No permission (requires Finance role)", ephemeral=True)
                return
            view = StaffTakeUserSelectView(interaction.user.id)
            await interaction.response.edit_message(content="🚫 **Take Coins** - Select user:", view=view)


# ==================== MODALS ====================

class DepositModal(Modal):
    def __init__(self):
        super().__init__(title="Deposit to Bank")
        self.amount_input = TextInput(
            label="Amount (or 'all')",
            placeholder="100",
            required=True,
            max_length=20
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        guild_id = interaction.guild.id
        user_id = interaction.user.id
        amount_str = self.amount_input.value
        
        user_data = config.get_balance(guild_id, user_id)
        balance = user_data.get("balance", 0)
        
        if amount_str.lower() == "all":
            amt = balance
        else:
            try:
                amt = int(amount_str)
            except ValueError:
                await interaction.response.send_message("❌ Invalid amount", ephemeral=True)
                return
        
        if amt < 1 or amt > balance:
            await interaction.response.send_message(f"❌ Invalid. You have 🪙 {balance:,}", ephemeral=True)
            return
        
        config.add_balance(guild_id, user_id, -amt)
        config.add_balance(guild_id, user_id, amt, bank=True)
        
        # Show updated balance
        new_data = config.get_balance(guild_id, user_id)
        embed = discord.Embed(
            title="🏦 Deposit Successful",
            description=f"Deposited **🪙 {amt:,}** to bank",
            color=discord.Color.green()
        )
        embed.add_field(name="Wallet", value=f"🪙 {new_data.get('balance', 0):,}")
        embed.add_field(name="Bank", value=f"🏦 {new_data.get('bank', 0):,}")
        
        view = EconomyMenuView(user_id, permissions.has_permission(interaction.user, "finance"))
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


class WithdrawModal(Modal):
    def __init__(self):
        super().__init__(title="Withdraw from Bank")
        self.amount_input = TextInput(
            label="Amount (or 'all')",
            placeholder="100",
            required=True,
            max_length=20
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        guild_id = interaction.guild.id
        user_id = interaction.user.id
        amount_str = self.amount_input.value
        
        user_data = config.get_balance(guild_id, user_id)
        bank = user_data.get("bank", 0)
        
        if amount_str.lower() == "all":
            amt = bank
        else:
            try:
                amt = int(amount_str)
            except ValueError:
                await interaction.response.send_message("❌ Invalid amount", ephemeral=True)
                return
        
        if amt < 1 or amt > bank:
            await interaction.response.send_message(f"❌ Invalid. Bank has 🏦 {bank:,}", ephemeral=True)
            return
        
        config.add_balance(guild_id, user_id, -amt, bank=True)
        config.add_balance(guild_id, user_id, amt)
        
        new_data = config.get_balance(guild_id, user_id)
        embed = discord.Embed(
            title="💵 Withdraw Successful",
            description=f"Withdrew **🪙 {amt:,}** from bank",
            color=discord.Color.green()
        )
        embed.add_field(name="Wallet", value=f"🪙 {new_data.get('balance', 0):,}")
        embed.add_field(name="Bank", value=f"🏦 {new_data.get('bank', 0):,}")
        
        view = EconomyMenuView(user_id, permissions.has_permission(interaction.user, "finance"))
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


class TransferAmountModal(Modal):
    def __init__(self, recipient: discord.Member):
        super().__init__(title=f"Transfer to {recipient.display_name}")
        self.recipient = recipient
        self.amount_input = TextInput(
            label="Amount to transfer",
            placeholder="100",
            required=True,
            max_length=20
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        guild_id = interaction.guild.id
        user_id = interaction.user.id
        
        try:
            amount = int(self.amount_input.value)
        except ValueError:
            await interaction.response.send_message("❌ Invalid amount", ephemeral=True)
            return
        
        user_data = config.get_balance(guild_id, user_id)
        balance = user_data.get("balance", 0)
        
        if amount < 1 or amount > balance:
            await interaction.response.send_message(f"❌ Invalid. You have 🪙 {balance:,}", ephemeral=True)
            return
        
        config.add_balance(guild_id, user_id, -amount)
        config.add_balance(guild_id, self.recipient.id, amount)
        
        embed = discord.Embed(
            title="💸 Transfer Successful",
            description=f"Sent **🪙 {amount:,}** to {self.recipient.mention}",
            color=discord.Color.green()
        )
        
        view = EconomyMenuView(user_id, permissions.has_permission(interaction.user, "finance"))
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
        
        # Notify recipient publicly
        await interaction.channel.send(
            f"💸 {interaction.user.mention} sent **🪙 {amount:,}** to {self.recipient.mention}!"
        )


class StaffGiveAmountModal(Modal):
    def __init__(self, target: discord.Member):
        super().__init__(title=f"Give coins to {target.display_name}")
        self.target = target
        self.amount_input = TextInput(
            label="Amount to give",
            placeholder="1000",
            required=True,
            max_length=20
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = int(self.amount_input.value)
        except ValueError:
            await interaction.response.send_message("❌ Invalid amount", ephemeral=True)
            return
        
        if amount < 1:
            await interaction.response.send_message("❌ Amount must be positive", ephemeral=True)
            return
        
        config.add_balance(interaction.guild.id, self.target.id, amount)
        
        embed = discord.Embed(
            title="🎁 Coins Given",
            description=f"Added **🪙 {amount:,}** to {self.target.mention}",
            color=discord.Color.green()
        )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await log_action(interaction.guild, interaction.channel, interaction.user, "GIVE_COINS", self.target, f"+{amount} coins")
        
        # Public notification
        await interaction.channel.send(
            f"🎁 {interaction.user.mention} gave **🪙 {amount:,}** to {self.target.mention}!"
        )


class StaffTakeAmountModal(Modal):
    def __init__(self, target: discord.Member):
        super().__init__(title=f"Take coins from {target.display_name}")
        self.target = target
        self.amount_input = TextInput(
            label="Amount to take",
            placeholder="1000",
            required=True,
            max_length=20
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = int(self.amount_input.value)
        except ValueError:
            await interaction.response.send_message("❌ Invalid amount", ephemeral=True)
            return
        
        if amount < 1:
            await interaction.response.send_message("❌ Amount must be positive", ephemeral=True)
            return
        
        config.add_balance(interaction.guild.id, self.target.id, -amount)
        
        embed = discord.Embed(
            title="🚫 Coins Taken",
            description=f"Removed **🪙 {amount:,}** from {self.target.mention}",
            color=discord.Color.red()
        )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await log_action(interaction.guild, interaction.channel, interaction.user, "TAKE_COINS", self.target, f"-{amount} coins")


# ==================== USER SELECT VIEWS ====================

class TransferUserSelectView(View):
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(TransferUserSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class TransferUserSelect(UserSelect):
    def __init__(self):
        super().__init__(placeholder="Select recipient...")

    async def callback(self, interaction: discord.Interaction):
        recipient = self.values[0]
        if recipient.bot or recipient.id == interaction.user.id:
            await interaction.response.send_message("❌ Invalid recipient", ephemeral=True)
            return
        modal = TransferAmountModal(recipient)
        await interaction.response.send_modal(modal)


class StaffGiveUserSelectView(View):
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(StaffGiveUserSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class StaffGiveUserSelect(UserSelect):
    def __init__(self):
        super().__init__(placeholder="Select user to give coins...")

    async def callback(self, interaction: discord.Interaction):
        target = self.values[0]
        if target.bot:
            await interaction.response.send_message("❌ Can't give coins to bots", ephemeral=True)
            return
        modal = StaffGiveAmountModal(target)
        await interaction.response.send_modal(modal)


class StaffTakeUserSelectView(View):
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(StaffTakeUserSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class StaffTakeUserSelect(UserSelect):
    def __init__(self):
        super().__init__(placeholder="Select user to take coins from...")

    async def callback(self, interaction: discord.Interaction):
        target = self.values[0]
        if target.bot:
            await interaction.response.send_message("❌ Can't take coins from bots", ephemeral=True)
            return
        modal = StaffTakeAmountModal(target)
        await interaction.response.send_modal(modal)


class ViewMemberSelectView(View):
    """View to select a member to view their balance"""
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(ViewMemberSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class ViewMemberSelect(UserSelect):
    def __init__(self):
        super().__init__(placeholder="Select member to view...")

    async def callback(self, interaction: discord.Interaction):
        target = self.values[0]
        guild_id = interaction.guild.id
        requester = interaction.user
        
        # Get balance data
        user_data = config.get_balance(guild_id, target.id)
        balance = user_data.get("balance", 0)
        bank = user_data.get("bank", 0)
        total = balance + bank
        
        # Get XP data
        xp_data = config.get_user_xp(guild_id, target.id)
        level = xp_data.get("level", 0)
        xp = xp_data.get("xp", 0)
        messages = xp_data.get("messages", 0)
        
        # Check if viewing self
        if target.id == requester.id:
            # Viewing own balance - show with "Make Public" button
            embed = discord.Embed(
                title=f"👁️ {target.display_name}'s Profile",
                color=discord.Color.blue()
            )
            
            if target.avatar:
                embed.set_thumbnail(url=target.avatar.url)
            
            embed.add_field(name="💰 Economy", value=f"Wallet: 🪙 {balance:,}\nBank: 🏦 {bank:,}\nTotal: 💎 {total:,}", inline=True)
            embed.add_field(name="📈 Level", value=f"Level: {level}\nXP: {xp:,}\nMessages: {messages:,}", inline=True)
            
            view = MemberViewPublicButtonView(requester.id, guild_id, target)
            await interaction.response.edit_message(content=None, embed=embed, view=view)
        
        # Check if requester has permission
        elif permissions.has_permission(requester, "finance"):
            # Has permission - show privately with 2 buttons
            embed = discord.Embed(
                title=f"👁️ {target.display_name}'s Profile (Staff View)",
                color=discord.Color.purple()
            )
            
            if target.avatar:
                embed.set_thumbnail(url=target.avatar.url)
            
            embed.add_field(name="💰 Economy", value=f"Wallet: 🪙 {balance:,}\nBank: 🏦 {bank:,}\nTotal: 💎 {total:,}", inline=True)
            embed.add_field(name="📈 Level", value=f"Level: {level}\nXP: {xp:,}\nMessages: {messages:,}", inline=True)
            embed.set_footer(text=f"Staff viewing {target.display_name}")
            
            view = StaffMemberViewButtonsView(requester.id, guild_id, target, requester)
            await interaction.response.edit_message(content=None, embed=embed, view=view)
        
        else:
            # No permission - show publicly with bank hidden
            embed = discord.Embed(
                title=f"👁️ {target.display_name}'s Profile",
                color=discord.Color.blue()
            )
            
            if target.avatar:
                embed.set_thumbnail(url=target.avatar.url)
            
            embed.add_field(name="💰 Economy", value=f"Wallet: 🪙 {balance:,}\nBank: ???\nTotal: ???", inline=True)
            embed.add_field(name="📈 Level", value=f"Level: {level}\nXP: {xp:,}\nMessages: {messages:,}", inline=True)
            embed.set_footer(text=f"Requested by {requester.display_name}")
            
            # Send as public message
            await interaction.response.send_message(embed=embed)


# ==================== BUTTON VIEWS ====================

class SelfBalanceButtonsView(View):
    """View for own balance with 2 buttons: Show All (private), Show Public (hidden bank)"""
    def __init__(self, user_id: int, guild_id: int, user: discord.Member, is_staff: bool):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.guild_id = guild_id
        self.user = user
    
    @discord.ui.button(label="Show All Details", style=discord.ButtonStyle.green, emoji="🔍")
    async def show_all(self, interaction: discord.Interaction, button: Button):
        user_data = config.get_balance(self.guild_id, self.user_id)
        balance = user_data.get("balance", 0)
        bank = user_data.get("bank", 0)
        
        embed = discord.Embed(
            title=f"💰 {self.user.display_name}'s Full Balance",
            color=discord.Color.gold()
        )
        embed.add_field(name="Wallet", value=f"🪙 {balance:,}")
        embed.add_field(name="Bank", value=f"🏦 {bank:,}")
        embed.add_field(name="Total", value=f"💎 {balance + bank:,}")
        embed.set_footer(text=f"Shared by {self.user.display_name}")
        
        await interaction.response.send_message(embed=embed)
    
    @discord.ui.button(label="Show Public View", style=discord.ButtonStyle.blurple, emoji="📢")
    async def show_public(self, interaction: discord.Interaction, button: Button):
        user_data = config.get_balance(self.guild_id, self.user_id)
        balance = user_data.get("balance", 0)
        
        embed = discord.Embed(
            title=f"💰 {self.user.display_name}'s Balance",
            color=discord.Color.gold()
        )
        embed.add_field(name="Wallet", value=f"🪙 {balance:,}")
        embed.add_field(name="Bank", value="???")
        embed.add_field(name="Total", value="???")
        embed.set_footer(text=f"Shared by {self.user.display_name}")
        
        await interaction.response.send_message(embed=embed)
    
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class MemberViewPublicButtonView(View):
    """View for member viewing their own profile with 2 buttons"""
    def __init__(self, user_id: int, guild_id: int, target: discord.Member):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.guild_id = guild_id
        self.target = target
    
    @discord.ui.button(label="Show All Details", style=discord.ButtonStyle.green, emoji="🔍")
    async def show_all(self, interaction: discord.Interaction, button: Button):
        user_data = config.get_balance(self.guild_id, self.target.id)
        balance = user_data.get("balance", 0)
        bank = user_data.get("bank", 0)
        total = balance + bank
        
        xp_data = config.get_user_xp(self.guild_id, self.target.id)
        level = xp_data.get("level", 0)
        xp = xp_data.get("xp", 0)
        messages = xp_data.get("messages", 0)
        
        embed = discord.Embed(
            title=f"👁️ {self.target.display_name}'s Full Profile",
            color=discord.Color.blue()
        )
        
        if self.target.avatar:
            embed.set_thumbnail(url=self.target.avatar.url)
        
        embed.add_field(name="💰 Economy", value=f"Wallet: 🪙 {balance:,}\nBank: 🏦 {bank:,}\nTotal: 💎 {total:,}", inline=True)
        embed.add_field(name="📈 Level", value=f"Level: {level}\nXP: {xp:,}\nMessages: {messages:,}", inline=True)
        embed.set_footer(text=f"Shared by {self.target.display_name}")
        
        await interaction.response.send_message(embed=embed)
    
    @discord.ui.button(label="Show Public View", style=discord.ButtonStyle.blurple, emoji="📢")
    async def show_public(self, interaction: discord.Interaction, button: Button):
        user_data = config.get_balance(self.guild_id, self.target.id)
        balance = user_data.get("balance", 0)
        
        xp_data = config.get_user_xp(self.guild_id, self.target.id)
        level = xp_data.get("level", 0)
        xp = xp_data.get("xp", 0)
        messages = xp_data.get("messages", 0)
        
        embed = discord.Embed(
            title=f"👁️ {self.target.display_name}'s Profile",
            color=discord.Color.blue()
        )
        
        if self.target.avatar:
            embed.set_thumbnail(url=self.target.avatar.url)
        
        embed.add_field(name="💰 Economy", value=f"Wallet: 🪙 {balance:,}\nBank: ???\nTotal: ???", inline=True)
        embed.add_field(name="📈 Level", value=f"Level: {level}\nXP: {xp:,}\nMessages: {messages:,}", inline=True)
        embed.set_footer(text=f"Shared by {self.target.display_name}")
        
        await interaction.response.send_message(embed=embed)
    
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class StaffMemberViewButtonsView(View):
    """View for staff viewing member with 2 buttons: Show All (private), Show Public View (public with hidden)"""
    def __init__(self, user_id: int, guild_id: int, target: discord.Member, requester: discord.Member):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.guild_id = guild_id
        self.target = target
        self.requester = requester
    
    @discord.ui.button(label="Show All Details", style=discord.ButtonStyle.green, emoji="🔍")
    async def show_all(self, interaction: discord.Interaction, button: Button):
        user_data = config.get_balance(self.guild_id, self.target.id)
        balance = user_data.get("balance", 0)
        bank = user_data.get("bank", 0)
        total = balance + bank
        
        xp_data = config.get_user_xp(self.guild_id, self.target.id)
        level = xp_data.get("level", 0)
        xp = xp_data.get("xp", 0)
        messages = xp_data.get("messages", 0)
        
        embed = discord.Embed(
            title=f"👁️ {self.target.display_name}'s Full Profile",
            color=discord.Color.blue()
        )
        
        if self.target.avatar:
            embed.set_thumbnail(url=self.target.avatar.url)
        
        embed.add_field(name="💰 Economy", value=f"Wallet: 🪙 {balance:,}\nBank: 🏦 {bank:,}\nTotal: 💎 {total:,}", inline=True)
        embed.add_field(name="📈 Level", value=f"Level: {level}\nXP: {xp:,}\nMessages: {messages:,}", inline=True)
        embed.set_footer(text=f"Requested by {self.requester.display_name}")
        
        # Send publicly
        await interaction.response.send_message(embed=embed)
    
    @discord.ui.button(label="Show Public View", style=discord.ButtonStyle.blurple, emoji="📢")
    async def show_public(self, interaction: discord.Interaction, button: Button):
        user_data = config.get_balance(self.guild_id, self.target.id)
        balance = user_data.get("balance", 0)
        
        xp_data = config.get_user_xp(self.guild_id, self.target.id)
        level = xp_data.get("level", 0)
        xp = xp_data.get("xp", 0)
        messages = xp_data.get("messages", 0)
        
        embed = discord.Embed(
            title=f"👁️ {self.target.display_name}'s Profile",
            color=discord.Color.blue()
        )
        
        if self.target.avatar:
            embed.set_thumbnail(url=self.target.avatar.url)
        
        embed.add_field(name="💰 Economy", value=f"Wallet: 🪙 {balance:,}\nBank: ???\nTotal: ???", inline=True)
        embed.add_field(name="📈 Level", value=f"Level: {level}\nXP: {xp:,}\nMessages: {messages:,}", inline=True)
        embed.set_footer(text=f"Requested by {self.requester.display_name}")
        
        # Send publicly (no ephemeral flag)
        await interaction.response.send_message(embed=embed)
    
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== MAIN VIEW ====================

class EconomyMenuView(View):
    """Main economy menu with action dropdown"""
    def __init__(self, user_id: int, is_staff: bool = False):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(EconomyActionSelect(is_staff))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== ECONOMY ACTIONS ====================

async def show_balance(interaction: discord.Interaction, guild_id: int, user_id: int):
    user_data = config.get_balance(guild_id, user_id)
    balance = user_data.get("balance", 0)
    bank = user_data.get("bank", 0)
    
    embed = discord.Embed(
        title=f"💰 {interaction.user.display_name}'s Balance",
        color=discord.Color.gold()
    )
    embed.add_field(name="Wallet", value=f"🪙 {balance:,}")
    embed.add_field(name="Bank", value=f"🏦 {bank:,}")
    embed.add_field(name="Total", value=f"💎 {balance + bank:,}")
    
    # Add 2 buttons: Show All (private), Show Public (with hidden bank/total)
    view = SelfBalanceButtonsView(user_id, guild_id, interaction.user, permissions.has_permission(interaction.user, "finance"))
    await interaction.response.edit_message(content=None, embed=embed, view=view)


async def claim_daily(interaction: discord.Interaction, guild_id: int, user_id: int):
    user_data = config.get_balance(guild_id, user_id)
    
    last_daily = user_data.get("last_daily")
    if last_daily:
        last_time = datetime.fromisoformat(last_daily)
        if datetime.utcnow() - last_time < timedelta(hours=24):
            remaining = timedelta(hours=24) - (datetime.utcnow() - last_time)
            hours = int(remaining.total_seconds() // 3600)
            minutes = int((remaining.total_seconds() % 3600) // 60)
            
            embed = discord.Embed(
                title="⏰ Daily Not Ready",
                description=f"Come back in **{hours}h {minutes}m**",
                color=discord.Color.orange()
            )
            view = EconomyMenuView(user_id, permissions.has_permission(interaction.user, "finance"))
            await interaction.response.edit_message(content=None, embed=embed, view=view)
            return
    
    amount = random.randint(100, 500)
    config.add_balance(guild_id, user_id, amount)
    config.set_balance(guild_id, user_id, last_daily=datetime.utcnow().isoformat())
    
    embed = discord.Embed(
        title="📅 Daily Claimed!",
        description=f"You received **🪙 {amount:,}** coins!",
        color=discord.Color.green()
    )
    
    view = EconomyMenuView(user_id, permissions.has_permission(interaction.user, "finance"))
    await interaction.response.edit_message(content=None, embed=embed, view=view)
    
    # Public notification
    await interaction.channel.send(f"📅 {interaction.user.mention} claimed their daily **🪙 {amount:,}**!")


async def do_work(interaction: discord.Interaction, guild_id: int, user_id: int):
    user_data = config.get_balance(guild_id, user_id)
    
    last_work = user_data.get("last_work")
    if last_work:
        last_time = datetime.fromisoformat(last_work)
        if datetime.utcnow() - last_time < timedelta(hours=1):
            remaining = timedelta(hours=1) - (datetime.utcnow() - last_time)
            minutes = int(remaining.total_seconds() // 60)
            
            embed = discord.Embed(
                title="⏰ Work Not Ready",
                description=f"Come back in **{minutes}m**",
                color=discord.Color.orange()
            )
            view = EconomyMenuView(user_id, permissions.has_permission(interaction.user, "finance"))
            await interaction.response.edit_message(content=None, embed=embed, view=view)
            return
    
    jobs = ["programmer", "artist", "chef", "doctor", "teacher", "engineer", "writer", "musician", "designer"]
    job = random.choice(jobs)
    amount = random.randint(50, 200)
    
    config.add_balance(guild_id, user_id, amount)
    config.set_balance(guild_id, user_id, last_work=datetime.utcnow().isoformat())
    
    embed = discord.Embed(
        title="👷 Work Complete!",
        description=f"You worked as a **{job}**\nand earned **🪙 {amount:,}** coins!",
        color=discord.Color.green()
    )
    
    view = EconomyMenuView(user_id, permissions.has_permission(interaction.user, "finance"))
    await interaction.response.edit_message(content=None, embed=embed, view=view)
    
    # Public notification
    await interaction.channel.send(f"👷 {interaction.user.mention} worked as a **{job}** and earned **🪙 {amount:,}**!")


async def show_leaderboard(interaction: discord.Interaction, guild_id: int):
    leaderboard = config.get_economy_leaderboard(guild_id, limit=10)
    
    embed = discord.Embed(title="🏆 Richest Members", color=discord.Color.gold())
    
    if not leaderboard:
        embed.description = "No economy data yet!"
    else:
        description = ""
        for i, (uid, data) in enumerate(leaderboard, 1):
            total = data.get("balance", 0) + data.get("bank", 0)
            member = interaction.guild.get_member(int(uid))
            name = member.display_name if member else f"User {uid}"
            medal = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"#{i}"
            description += f"{medal} **{name}** - 💎 {total:,}\n"
        embed.description = description
    
    view = EconomyMenuView(interaction.user.id, permissions.has_permission(interaction.user, "finance"))
    await interaction.response.edit_message(content=None, embed=embed, view=view)


# ==================== ECONOMY COG ====================

class Economy(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="economy", description="Economy commands - Balance, Daily, Work, Banking")
    async def economy_cmd(self, interaction: discord.Interaction):
        user_data = config.get_balance(interaction.guild.id, interaction.user.id)
        balance = user_data.get("balance", 0)
        bank = user_data.get("bank", 0)
        
        is_staff = permissions.has_permission(interaction.user, "finance")
        view = EconomyMenuView(interaction.user.id, is_staff)
        
        embed = discord.Embed(
            title="💰 Economy",
            description=f"**Wallet:** 🪙 {balance:,}\n**Bank:** 🏦 {bank:,}\n\nSelect an action below:",
            color=discord.Color.gold()
        )
        
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Economy(bot))
