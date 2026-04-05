from .gamble import Gamble

async def setup(bot):
    await bot.add_cog(Gamble(bot))
