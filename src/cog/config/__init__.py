from .config import ConfigCog

async def setup(bot):
    await bot.add_cog(ConfigCog(bot))
