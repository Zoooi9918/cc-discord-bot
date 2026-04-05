from .level import Level

async def setup(bot):
    await bot.add_cog(Level(bot))
