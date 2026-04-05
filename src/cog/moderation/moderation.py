"""
Moderation commands - Mute, Ban, Kick, Warn, Timeout, Automod
Uses interactive dropdown and modal UI

Permission Groups (from discord.jsonc):
- hr_moderation: CHRO, CEO - mute/unmute/kick/warn/timeout
- operations: COO, CEO - channel lock/unlock/purge
- admin: CEO - clearwarnings, ban/unban
"""
import discord
from discord import app_commands
from discord.ext import commands, tasks
from discord.ui import View, Select, Modal, TextInput, UserSelect
from datetime import datetime, timedelta
from config import config
from permissions import permissions, require_permission, log_action


# ==================== MODERATION UI COMPONENTS ====================

class ModActionSelect(Select):
    """Dropdown for moderation actions"""
    def __init__(self, user_perms: dict):
        options = []
        
        # HR Moderation actions
        if user_perms.get("hr"):
            options.extend([
                discord.SelectOption(label="Kick", value="kick", description="Kick a member", emoji="👢"),
                discord.SelectOption(label="Mute", value="mute", description="Mute with role", emoji="🔇"),
                discord.SelectOption(label="Unmute", value="unmute", description="Remove mute", emoji="🔊"),
                discord.SelectOption(label="Timeout", value="timeout", description="Discord timeout", emoji="⏰"),
                discord.SelectOption(label="Remove Timeout", value="untimeout", description="Remove timeout", emoji="✅"),
                discord.SelectOption(label="Warn", value="warn", description="Warn a member", emoji="⚠️"),
                discord.SelectOption(label="View Warnings", value="warnings", description="Check warnings", emoji="📋"),
                discord.SelectOption(label="Change Nickname", value="nick", description="Change nickname", emoji="✏️"),
            ])
        
        # Admin actions
        if user_perms.get("admin"):
            options.extend([
                discord.SelectOption(label="Ban", value="ban", description="Ban a member", emoji="🔨"),
                discord.SelectOption(label="Unban", value="unban", description="Unban by user ID", emoji="🔓"),
                discord.SelectOption(label="Clear Warnings", value="clearwarn", description="Clear all warnings", emoji="🗑️"),
            ])
        
        # Operations actions
        if user_perms.get("ops"):
            options.extend([
                discord.SelectOption(label="Lock Channel", value="lock", description="Lock channel", emoji="🔒"),
                discord.SelectOption(label="Unlock Channel", value="unlock", description="Unlock channel", emoji="🔓"),
                discord.SelectOption(label="Slowmode", value="slowmode", description="Set slowmode", emoji="🐢"),
                discord.SelectOption(label="Purge Messages", value="purge", description="Delete messages", emoji="🗑️"),
            ])
        
        if not options:
            options = [discord.SelectOption(label="No Access", value="none", description="You don't have mod permissions")]
        
        super().__init__(placeholder="🛡️ Select action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "none":
            await interaction.response.send_message("❌ No mod permissions", ephemeral=True)
            return
        
        # Actions needing member selection
        member_actions = ["kick", "mute", "unmute", "timeout", "untimeout", "warn", "warnings", "nick", "ban", "clearwarn"]
        
        if action in member_actions:
            view = MemberSelectView(action, interaction.user.id)
            await interaction.response.edit_message(content=f"🎯 **{action.title()}** - Select member:", view=view)
        elif action == "unban":
            modal = UnbanModal()
            await interaction.response.send_modal(modal)
        elif action == "lock":
            await lock_channel(interaction, interaction.channel)
        elif action == "unlock":
            await unlock_channel(interaction, interaction.channel)
        elif action == "slowmode":
            modal = SlowmodeModal()
            await interaction.response.send_modal(modal)
        elif action == "purge":
            modal = PurgeModal()
            await interaction.response.send_modal(modal)


class MemberSelectView(View):
    """View with member selector"""
    def __init__(self, action: str, user_id: int):
        super().__init__(timeout=60)
        self.action = action
        self.user_id = user_id
        self.add_item(MemberSelect(action))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class MemberSelect(UserSelect):
    """User dropdown for mod actions"""
    def __init__(self, action: str):
        super().__init__(placeholder="Select member...")
        self.action = action

    async def callback(self, interaction: discord.Interaction):
        member = self.values[0]
        
        if self.action == "kick":
            modal = KickModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "ban":
            modal = BanModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "mute":
            modal = MuteModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "unmute":
            await unmute_member(interaction, member)
        elif self.action == "timeout":
            modal = TimeoutModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "untimeout":
            await remove_timeout(interaction, member)
        elif self.action == "warn":
            modal = WarnModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "warnings":
            await show_warnings(interaction, member)
        elif self.action == "nick":
            modal = NickModal(member)
            await interaction.response.send_modal(modal)
        elif self.action == "clearwarn":
            await clear_warnings(interaction, member)


# ==================== MODALS ====================

class KickModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Kick {member.display_name}")
        self.member = member
        self.reason = TextInput(label="Reason", placeholder="No reason", required=False, max_length=200)
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        reason = self.reason.value or "No reason"
        
        if self.member.top_role >= interaction.user.top_role:
            await interaction.response.send_message("❌ Cannot kick this member", ephemeral=True)
            return
        
        await self.member.kick(reason=reason)
        
        embed = discord.Embed(
            title="👢 Member Kicked",
            description=f"{self.member.mention} was kicked by {interaction.user.mention}\n**Reason:** {reason}",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed)
        await log_action(interaction.guild, interaction.channel, interaction.user, "KICK", self.member, reason)


class BanModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Ban {member.display_name}")
        self.member = member
        self.reason = TextInput(label="Reason", placeholder="No reason", required=False, max_length=200)
        self.delete_days = TextInput(label="Delete message days (0-7)", placeholder="0", required=False, max_length=1)
        self.add_item(self.reason)
        self.add_item(self.delete_days)

    async def on_submit(self, interaction: discord.Interaction):
        reason = self.reason.value or "No reason"
        try:
            days = int(self.delete_days.value or "0")
            days = min(7, max(0, days))
        except:
            days = 0
        
        if self.member.top_role >= interaction.user.top_role:
            await interaction.response.send_message("❌ Cannot ban this member", ephemeral=True)
            return
        
        await self.member.ban(reason=reason, delete_message_days=days)
        
        embed = discord.Embed(
            title="🔨 Member Banned",
            description=f"{self.member.mention} was banned by {interaction.user.mention}\n**Reason:** {reason}",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed)
        await log_action(interaction.guild, interaction.channel, interaction.user, "BAN", self.member, reason)


class UnbanModal(Modal):
    def __init__(self):
        super().__init__(title="Unban User")
        self.user_id = TextInput(label="User ID", placeholder="123456789012345678", required=True, max_length=20)
        self.add_item(self.user_id)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            user_id = int(self.user_id.value)
            user = await interaction.client.fetch_user(user_id)
            await interaction.guild.unban(user)
            
            embed = discord.Embed(
                title="🔓 User Unbanned",
                description=f"{user.mention} was unbanned by {interaction.user.mention}",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
            await log_action(interaction.guild, interaction.channel, interaction.user, "UNBAN", user)
        except Exception as e:
            await interaction.response.send_message(f"❌ Error: {e}", ephemeral=True)


class MuteModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Mute {member.display_name}")
        self.member = member
        self.duration = TextInput(label="Duration (minutes, 0 = permanent)", placeholder="30", required=False, max_length=10)
        self.reason = TextInput(label="Reason", placeholder="No reason", required=False, max_length=200)
        self.add_item(self.duration)
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        reason = self.reason.value or "No reason"
        try:
            duration = int(self.duration.value or "0")
        except:
            duration = 0
        
        mute_role_id = permissions.muted_role_id
        if not mute_role_id:
            await interaction.response.send_message("❌ Mute role not configured", ephemeral=True)
            return
        
        mute_role = interaction.guild.get_role(mute_role_id)
        if not mute_role:
            await interaction.response.send_message("❌ Mute role not found", ephemeral=True)
            return
        
        await self.member.add_roles(mute_role, reason=reason)
        
        duration_text = f" for {duration} minutes" if duration > 0 else ""
        embed = discord.Embed(
            title="🔇 Member Muted",
            description=f"{self.member.mention} was muted{duration_text}\n**Reason:** {reason}",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed)
        await log_action(interaction.guild, interaction.channel, interaction.user, "MUTE", self.member, reason)
        
        if duration > 0:
            await discord.utils.sleep_until(datetime.utcnow() + timedelta(minutes=duration))
            if mute_role in self.member.roles:
                await self.member.remove_roles(mute_role, reason="Mute expired")


class TimeoutModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Timeout {member.display_name}")
        self.member = member
        self.duration = TextInput(label="Duration (minutes)", placeholder="60", required=True, max_length=10)
        self.reason = TextInput(label="Reason", placeholder="No reason", required=False, max_length=200)
        self.add_item(self.duration)
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        reason = self.reason.value or "No reason"
        try:
            minutes = int(self.duration.value)
            if minutes < 1 or minutes > 40320:
                raise ValueError
        except:
            await interaction.response.send_message("❌ Duration: 1 - 40320 minutes", ephemeral=True)
            return
        
        await self.member.timeout(timedelta(minutes=minutes), reason=reason)
        
        embed = discord.Embed(
            title="⏰ Member Timed Out",
            description=f"{self.member.mention} timed out for {minutes} minutes\n**Reason:** {reason}",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed)
        await log_action(interaction.guild, interaction.channel, interaction.user, "TIMEOUT", self.member, f"{minutes}min - {reason}")


class WarnModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Warn {member.display_name}")
        self.member = member
        self.reason = TextInput(label="Reason", placeholder="Breaking rules", required=True, max_length=200)
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        reason = self.reason.value
        config.add_warning(interaction.guild.id, self.member.id, reason, interaction.user.id)
        warnings = config.get_warnings(interaction.guild.id, self.member.id)
        
        embed = discord.Embed(
            title="⚠️ Member Warned",
            description=f"{self.member.mention} was warned by {interaction.user.mention}\n**Reason:** {reason}\n**Total warnings:** {len(warnings)}",
            color=discord.Color.yellow()
        )
        await interaction.response.send_message(embed=embed)
        await log_action(interaction.guild, interaction.channel, interaction.user, "WARN", self.member, reason)


class NickModal(Modal):
    def __init__(self, member: discord.Member):
        super().__init__(title=f"Change Nickname: {member.display_name}")
        self.member = member
        self.nick = TextInput(label="New Nickname (empty to reset)", placeholder="New name", required=False, max_length=32)
        self.add_item(self.nick)

    async def on_submit(self, interaction: discord.Interaction):
        nick = self.nick.value or None
        await self.member.edit(nick=nick)
        
        msg = f"reset" if not nick else f"changed to **{nick}**"
        await interaction.response.send_message(f"✅ {self.member.mention}'s nickname {msg}", ephemeral=True)


class SlowmodeModal(Modal):
    def __init__(self):
        super().__init__(title="Set Slowmode")
        self.seconds = TextInput(label="Seconds (0 to disable)", placeholder="5", required=True, max_length=5)
        self.add_item(self.seconds)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            secs = int(self.seconds.value)
            secs = min(21600, max(0, secs))
        except:
            await interaction.response.send_message("❌ Invalid number", ephemeral=True)
            return
        
        await interaction.channel.edit(slowmode_delay=secs)
        await interaction.response.send_message(f"🐢 Slowmode set to {secs}s")


class PurgeModal(Modal):
    def __init__(self):
        super().__init__(title="Purge Messages")
        self.amount = TextInput(label="Number of messages (1-100)", placeholder="10", required=True, max_length=3)
        self.add_item(self.amount)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = int(self.amount.value)
            if amount < 1 or amount > 100:
                raise ValueError
        except:
            await interaction.response.send_message("❌ Amount: 1-100", ephemeral=True)
            return
        
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(f"🗑️ Deleted {len(deleted)} messages", ephemeral=True)
        await log_action(interaction.guild, interaction.channel, interaction.user, "PURGE", f"{len(deleted)} messages")


# ==================== ACTION FUNCTIONS ====================

async def unmute_member(interaction: discord.Interaction, member: discord.Member):
    mute_role_id = permissions.muted_role_id
    if mute_role_id:
        mute_role = interaction.guild.get_role(mute_role_id)
        if mute_role and mute_role in member.roles:
            await member.remove_roles(mute_role, reason="Unmuted")
    
    embed = discord.Embed(
        title="🔊 Member Unmuted",
        description=f"{member.mention} was unmuted by {interaction.user.mention}",
        color=discord.Color.green()
    )
    await interaction.response.edit_message(content=None, embed=embed, view=None)
    await log_action(interaction.guild, interaction.channel, interaction.user, "UNMUTE", member)


async def remove_timeout(interaction: discord.Interaction, member: discord.Member):
    await member.timeout(None, reason="Timeout removed")
    
    embed = discord.Embed(
        title="✅ Timeout Removed",
        description=f"{member.mention}'s timeout was removed by {interaction.user.mention}",
        color=discord.Color.green()
    )
    await interaction.response.edit_message(content=None, embed=embed, view=None)
    await log_action(interaction.guild, interaction.channel, interaction.user, "UNTIMEOUT", member)


async def show_warnings(interaction: discord.Interaction, member: discord.Member):
    warnings = config.get_warnings(interaction.guild.id, member.id)
    
    embed = discord.Embed(title=f"⚠️ Warnings for {member.display_name}", color=discord.Color.orange())
    
    if not warnings:
        embed.description = "No warnings"
    else:
        for i, w in enumerate(warnings[-10:], 1):
            embed.add_field(name=f"#{i}", value=f"{w['reason']} ({w['timestamp'][:10]})", inline=False)
    
    await interaction.response.edit_message(content=None, embed=embed, view=None)


async def clear_warnings(interaction: discord.Interaction, member: discord.Member):
    config.clear_warnings(interaction.guild.id, member.id)
    
    embed = discord.Embed(
        title="🗑️ Warnings Cleared",
        description=f"Cleared all warnings for {member.mention}",
        color=discord.Color.green()
    )
    await interaction.response.edit_message(content=None, embed=embed, view=None)
    await log_action(interaction.guild, interaction.channel, interaction.user, "CLEAR_WARNINGS", member)


async def lock_channel(interaction: discord.Interaction, channel: discord.TextChannel):
    await channel.set_permissions(interaction.guild.default_role, send_messages=False)
    
    embed = discord.Embed(
        title="🔒 Channel Locked",
        description=f"{channel.mention} locked by {interaction.user.mention}",
        color=discord.Color.red()
    )
    await interaction.response.edit_message(content=None, embed=embed, view=None)
    await log_action(interaction.guild, channel, interaction.user, "LOCK", f"#{channel.name}")


async def unlock_channel(interaction: discord.Interaction, channel: discord.TextChannel):
    await channel.set_permissions(interaction.guild.default_role, send_messages=None)
    
    embed = discord.Embed(
        title="🔓 Channel Unlocked",
        description=f"{channel.mention} unlocked by {interaction.user.mention}",
        color=discord.Color.green()
    )
    await interaction.response.edit_message(content=None, embed=embed, view=None)
    await log_action(interaction.guild, channel, interaction.user, "UNLOCK", f"#{channel.name}")


# ==================== MAIN VIEW ====================

class ModMenuView(View):
    """Main moderation menu"""
    def __init__(self, user_id: int, user_perms: dict):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.add_item(ModActionSelect(user_perms))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


# ==================== MODERATION COG ====================

class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.spam_tracker = {}
        self.automod_check.start()

    def cog_unload(self):
        self.automod_check.cancel()

    @tasks.loop(minutes=5)
    async def automod_check(self):
        now = datetime.utcnow()
        for user_id in list(self.spam_tracker.keys()):
            self.spam_tracker[user_id] = [t for t in self.spam_tracker[user_id] if (now - t).seconds < 60]
            if not self.spam_tracker[user_id]:
                del self.spam_tracker[user_id]

    @app_commands.command(name="moderation", description="Moderation commands")
    async def mod_cmd(self, interaction: discord.Interaction):
        # Check user permissions
        user_perms = {
            "hr": permissions.has_permission(interaction.user, "hr_moderation"),
            "admin": permissions.has_permission(interaction.user, "admin"),
            "ops": permissions.has_permission(interaction.user, "operations")
        }
        
        if not any(user_perms.values()):
            await interaction.response.send_message("❌ No moderation permissions", ephemeral=True)
            return
        
        view = ModMenuView(interaction.user.id, user_perms)
        await interaction.response.send_message("🛡️ **Moderation** - Select action:", view=view, ephemeral=True)

    # Automod listener
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        
        guild_config = config._get_guild_config(message.guild.id)
        
        # Anti-spam check
        if guild_config.get("features", {}).get("anti_spam"):
            user_id = message.author.id
            now = datetime.utcnow()
            
            if user_id not in self.spam_tracker:
                self.spam_tracker[user_id] = []
            
            self.spam_tracker[user_id].append(now)
            self.spam_tracker[user_id] = [t for t in self.spam_tracker[user_id] if (now - t).seconds < 5]
            
            if len(self.spam_tracker[user_id]) >= 5:
                try:
                    await message.author.timeout(timedelta(minutes=5), reason="Auto-mod: Spam detected")
                    await message.channel.send(f"⚠️ {message.author.mention} muted for spam.")
                    await log_action(message.guild, message.channel, self.bot.user, "AUTO_TIMEOUT", message.author, "Spam detected")
                except:
                    pass

        # Anti-link check
        if guild_config.get("features", {}).get("anti_link"):
            if "http://" in message.content or "https://" in message.content or "discord.gg" in message.content:
                if not permissions.has_any_permission(message.author, "hr_moderation", "operations", "admin"):
                    try:
                        await message.delete()
                        await message.channel.send(f"⚠️ {message.author.mention} links not allowed.", delete_after=5)
                    except:
                        pass


async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
