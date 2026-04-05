"""
Utility - Dynamic Voice Channels
"""
import discord
from discord.ext import commands
from config import config


class DynamicVC:
    """Manages dynamic voice channels (join-to-create)"""
    
    def __init__(self, bot):
        self.bot = bot
        self.temp_channels = {}  # {channel_id: owner_id}
    
    async def handle_voice_state(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        guild_id = member.guild.id
        
        # Get join-to-create channel ID from config
        join_vc_id = config.get_channel_id(guild_id, "join_vc")
        if not join_vc_id:
            return
        
        # User joined the join-to-create channel
        if after.channel and after.channel.id == join_vc_id:
            await self.create_temp_channel(member, after.channel)
        
        # User left a channel - check if it's a temp channel
        if before.channel and before.channel.id in self.temp_channels:
            if len(before.channel.members) == 0:
                await self.delete_temp_channel(before.channel)
    
    async def create_temp_channel(self, member: discord.Member, join_channel: discord.VoiceChannel):
        """Create a temporary voice channel for the user"""
        category = join_channel.category
        vc_config = config.get_bot_config("dynamic_voice", default={})
        
        prefix = vc_config.get("prefix", "vc")
        user_limit = vc_config.get("user_limit", 0)
        bitrate = vc_config.get("bitrate", 64000)
        
        channel_name = f"{prefix}-{member.display_name}"
        
        try:
            new_channel = await member.guild.create_voice_channel(
                name=channel_name,
                category=category,
                user_limit=user_limit,
                bitrate=bitrate,
                reason=f"Dynamic VC for {member}"
            )
            
            # Move user to new channel
            await member.move_to(new_channel)
            
            # Track temp channel
            self.temp_channels[new_channel.id] = member.id
            
        except discord.Forbidden:
            pass
    
    async def delete_temp_channel(self, channel: discord.VoiceChannel):
        """Delete an empty temporary channel"""
        if channel.id in self.temp_channels:
            del self.temp_channels[channel.id]
            try:
                await channel.delete(reason="Dynamic VC - empty")
            except:
                pass


class Utility(commands.Cog):
    """Dynamic Voice Channel management"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.dynamic_vc = DynamicVC(bot)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        await self.dynamic_vc.handle_voice_state(member, before, after)


async def setup(bot: commands.Bot):
    await bot.add_cog(Utility(bot))
