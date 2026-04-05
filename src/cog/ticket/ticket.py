"""
Ticket system - Create, Close, Add/Remove users
Tickets created under category: 工单 (ID: 1489969399103488100)
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, Modal, TextInput, UserSelect, Button
import asyncio


# Ticket category ID
TICKET_CATEGORY_ID = 1489969399103488100


class TicketActionSelect(Select):
    """Dropdown for ticket actions"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Create Ticket", value="create", description="Open a support ticket", emoji="🎫"),
            discord.SelectOption(label="Close Ticket", value="close", description="Close current ticket", emoji="🔒"),
            discord.SelectOption(label="Add User", value="add", description="Add user to ticket", emoji="➕"),
            discord.SelectOption(label="Remove User", value="remove", description="Remove user from ticket", emoji="➖"),
        ]
        super().__init__(placeholder="🎫 Select action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "create":
            modal = TicketCreateModal()
            await interaction.response.send_modal(modal)
        elif action == "close":
            await close_ticket(interaction)
        elif action == "add":
            view = TicketUserSelectView(interaction.user.id, "add")
            await interaction.response.edit_message(content="➕ **Add User** - Select user:", view=view)
        elif action == "remove":
            view = TicketUserSelectView(interaction.user.id, "remove")
            await interaction.response.edit_message(content="➖ **Remove User** - Select user:", view=view)


class TicketMenuView(View):
    """Main ticket menu"""
    def __init__(self, user_id: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(TicketActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class TicketUserSelectView(View):
    """View with user selector for ticket"""
    def __init__(self, user_id: int, action: str):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(TicketUserSelect(action))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class TicketUserSelect(UserSelect):
    """User dropdown for ticket"""
    def __init__(self, action: str):
        super().__init__(placeholder="Select user...")
        self.action = action

    async def callback(self, interaction: discord.Interaction):
        member = self.values[0]
        
        if not interaction.channel.name.startswith("ticket-"):
            await interaction.response.edit_message(content="❌ Not a ticket channel", view=None)
            return
        
        if self.action == "add":
            await interaction.channel.set_permissions(member, read_messages=True, send_messages=True)
            await interaction.response.edit_message(content=f"✅ {member.mention} added to ticket", view=None)
        elif self.action == "remove":
            await interaction.channel.set_permissions(member, overwrite=None)
            await interaction.response.edit_message(content=f"✅ {member.mention} removed from ticket", view=None)


class TicketCreateModal(Modal):
    def __init__(self):
        super().__init__(title="Create Ticket")
        self.reason = TextInput(
            label="Reason",
            placeholder="Describe your issue...",
            required=False,
            default="Support needed",
            max_length=200,
            style=discord.TextStyle.paragraph
        )
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        reason = self.reason.value or "Support needed"
        
        # Get ticket category
        category = interaction.guild.get_channel(TICKET_CATEGORY_ID)
        
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(read_messages=False),
            interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            interaction.guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        
        channel = await interaction.guild.create_text_channel(
            f"ticket-{interaction.user.name}",
            category=category,
            overwrites=overwrites,
            reason=f"Ticket by {interaction.user}"
        )
        
        embed = discord.Embed(
            title="🎫 Support Ticket",
            description=f"**Reason:** {reason}\n\nSupport will be with you shortly.\nClick the button below to close this ticket.",
            color=discord.Color.green()
        )
        embed.set_footer(text=f"Created by {interaction.user}")
        
        view = TicketCloseButtonView()
        await channel.send(embed=embed, view=view)
        
        await interaction.response.send_message(f"✅ Ticket created: {channel.mention}", ephemeral=True)


class TicketCloseButtonView(View):
    """Persistent close button for tickets"""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close Ticket", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="ticket_close_btn")
    async def close_btn(self, interaction: discord.Interaction, button: Button):
        if not interaction.channel.name.startswith("ticket-"):
            await interaction.response.send_message("❌ Not a ticket channel", ephemeral=True)
            return
        
        await interaction.response.send_message("🔒 Closing ticket in 5 seconds...")
        await asyncio.sleep(5)
        await interaction.channel.delete(reason="Ticket closed")


async def close_ticket(interaction: discord.Interaction):
    if not interaction.channel.name.startswith("ticket-"):
        await interaction.response.edit_message(content="❌ Not a ticket channel", view=None)
        return
    
    await interaction.response.edit_message(content="🔒 Closing ticket in 5 seconds...", view=None)
    await asyncio.sleep(5)
    await interaction.channel.delete(reason="Ticket closed")


class Ticket(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Register persistent view
        self.bot.add_view(TicketCloseButtonView())

    @app_commands.command(name="ticket", description="Ticket system")
    async def ticket_cmd(self, interaction: discord.Interaction):
        view = TicketMenuView(interaction.user.id)
        await interaction.response.send_message("🎫 **Ticket** - Select action:", view=view, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Ticket(bot))
