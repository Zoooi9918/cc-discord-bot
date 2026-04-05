"""
Remind command - Set reminders for yourself or others
"""
import discord
from discord import app_commands
from discord.ext import commands, tasks
from discord.ui import Modal, TextInput, Select, View, UserSelect
from datetime import datetime, timedelta
from permissions import permissions
import re


class ReminderManager:
    """Manages user reminders"""
    
    def __init__(self, bot):
        self.bot = bot
        self.reminders = []  # [{user_id, channel_id, message, remind_at, created_by}]
    
    def add_reminder(self, user_id: int, channel_id: int, message: str, remind_at: datetime, created_by: int = None):
        self.reminders.append({
            "user_id": user_id,
            "channel_id": channel_id,
            "message": message,
            "remind_at": remind_at,
            "created_by": created_by or user_id
        })
    
    async def check_reminders(self):
        """Check and send due reminders"""
        now = datetime.utcnow()
        due_reminders = [r for r in self.reminders if r["remind_at"] <= now]
        
        for reminder in due_reminders:
            self.reminders.remove(reminder)
            
            channel = self.bot.get_channel(reminder["channel_id"])
            if channel:
                try:
                    # If created_by is different from user_id, it's "remind others"
                    if reminder["created_by"] != reminder["user_id"]:
                        await channel.send(
                            f"⏰ <@{reminder['created_by']}> remind <@{reminder['user_id']}>: **{reminder['message']}**"
                        )
                    else:
                        await channel.send(f"⏰ <@{reminder['user_id']}> Reminder: **{reminder['message']}**")
                except:
                    pass


class RemindActionSelect(Select):
    """Dropdown for remind actions"""
    def __init__(self, has_permission: bool):
        options = [
            discord.SelectOption(label="Remind Me", value="remind_me", description="Set a reminder for yourself", emoji="⏰"),
        ]
        
        if has_permission:
            options.append(
                discord.SelectOption(label="Remind Others", value="remind_others", description="Set a reminder for another user", emoji="👤")
            )
        
        super().__init__(placeholder="⏰ Select reminder type...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "remind_me":
            modal = RemindMeModal()
            await interaction.response.send_modal(modal)
        elif action == "remind_others":
            if not permissions.has_any_permission(interaction.user, "admin", "operations"):
                await interaction.response.send_message("❌ No permission to remind others", ephemeral=True)
                return
            view = RemindOthersUserSelectView(interaction.user.id)
            await interaction.response.edit_message(content="👤 **Remind Others** - Select user:", view=view)


class RemindMenuView(View):
    """Main remind menu"""
    def __init__(self, user_id: int, has_permission: bool):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(RemindActionSelect(has_permission))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class RemindMeModal(Modal):
    """Modal for setting a reminder for yourself"""
    def __init__(self):
        super().__init__(title="Set Reminder")
        self.message = TextInput(
            label="Reminder Message",
            placeholder="Take a break!",
            required=True,
            max_length=200
        )
        self.time = TextInput(
            label="Time (e.g., 10m, 1h, 2h30m)",
            placeholder="30m",
            required=True,
            max_length=20
        )
        self.add_item(self.message)
        self.add_item(self.time)

    async def on_submit(self, interaction: discord.Interaction):
        # Parse time
        time_str = self.time.value.lower().strip()
        total_seconds = parse_time(time_str)
        
        if total_seconds is None:
            await interaction.response.send_message("❌ Invalid time format. Use: 10m, 1h, 2h30m", ephemeral=True)
            return
        
        if total_seconds < 10:
            await interaction.response.send_message("❌ Minimum reminder time is 10 seconds", ephemeral=True)
            return
        
        if total_seconds > 86400 * 7:  # 7 days max
            await interaction.response.send_message("❌ Maximum reminder time is 7 days", ephemeral=True)
            return
        
        remind_at = datetime.utcnow() + timedelta(seconds=total_seconds)
        
        # Get the cog and add reminder
        cog = interaction.client.get_cog("Remind")
        if cog:
            cog.reminder_manager.add_reminder(
                interaction.user.id,
                interaction.channel.id,
                self.message.value,
                remind_at,
                interaction.user.id
            )
        
        # Format time display
        time_display = format_time_display(total_seconds)
        
        embed = discord.Embed(
            title="⏰ Reminder Set",
            description=f"I'll remind you in **{time_display}**\n\n📝 {self.message.value}",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class RemindOthersUserSelectView(View):
    """View to select a user to remind"""
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.add_item(RemindOthersUserSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class RemindOthersUserSelect(UserSelect):
    def __init__(self):
        super().__init__(placeholder="Select user to remind...")

    async def callback(self, interaction: discord.Interaction):
        target = self.values[0]
        modal = RemindOthersModal(target)
        await interaction.response.send_modal(modal)


class RemindOthersModal(Modal):
    """Modal for setting a reminder for another user"""
    def __init__(self, target: discord.Member):
        super().__init__(title=f"Remind {target.display_name}")
        self.target = target
        self.message = TextInput(
            label="Reminder Message",
            placeholder="Meeting at 3pm",
            required=True,
            max_length=200
        )
        self.time = TextInput(
            label="Time (e.g., 10m, 1h, 2h30m)",
            placeholder="30m",
            required=True,
            max_length=20
        )
        self.add_item(self.message)
        self.add_item(self.time)

    async def on_submit(self, interaction: discord.Interaction):
        # Parse time
        time_str = self.time.value.lower().strip()
        total_seconds = parse_time(time_str)
        
        if total_seconds is None:
            await interaction.response.send_message("❌ Invalid time format. Use: 10m, 1h, 2h30m", ephemeral=True)
            return
        
        if total_seconds < 10:
            await interaction.response.send_message("❌ Minimum reminder time is 10 seconds", ephemeral=True)
            return
        
        if total_seconds > 86400 * 7:  # 7 days max
            await interaction.response.send_message("❌ Maximum reminder time is 7 days", ephemeral=True)
            return
        
        remind_at = datetime.utcnow() + timedelta(seconds=total_seconds)
        
        # Get the cog and add reminder
        cog = interaction.client.get_cog("Remind")
        if cog:
            cog.reminder_manager.add_reminder(
                self.target.id,
                interaction.channel.id,
                self.message.value,
                remind_at,
                interaction.user.id
            )
        
        # Format time display
        time_display = format_time_display(total_seconds)
        
        embed = discord.Embed(
            title="⏰ Reminder Set for Others",
            description=f"I'll remind {self.target.mention} in **{time_display}**\n\n📝 {self.message.value}",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


# ==================== HELPER FUNCTIONS ====================

def parse_time(time_str: str) -> int:
    """Parse time string and return total seconds, or None if invalid"""
    total_seconds = 0
    matches = re.findall(r'(\d+)([hms])', time_str)
    
    if not matches:
        # Try parsing as just minutes
        try:
            total_seconds = int(time_str) * 60
        except:
            return None
    else:
        for value, unit in matches:
            if unit == 'h':
                total_seconds += int(value) * 3600
            elif unit == 'm':
                total_seconds += int(value) * 60
            elif unit == 's':
                total_seconds += int(value)
    
    return total_seconds


def format_time_display(total_seconds: int) -> str:
    """Format seconds into human-readable time"""
    if total_seconds >= 3600:
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        return f"{hours}h {minutes}m" if minutes else f"{hours}h"
    elif total_seconds >= 60:
        return f"{total_seconds // 60}m"
    else:
        return f"{total_seconds}s"


class Remind(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.reminder_manager = ReminderManager(bot)
        self.check_reminders.start()

    def cog_unload(self):
        self.check_reminders.cancel()

    @tasks.loop(seconds=10)
    async def check_reminders(self):
        await self.reminder_manager.check_reminders()

    @check_reminders.before_loop
    async def before_check_reminders(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="remind", description="Set a reminder for yourself or others")
    async def remind_cmd(self, interaction: discord.Interaction):
        has_permission = permissions.has_any_permission(interaction.user, "admin", "operations")
        view = RemindMenuView(interaction.user.id, has_permission)
        await interaction.response.send_message("⏰ **Remind** - Select type:", view=view, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Remind(bot))
