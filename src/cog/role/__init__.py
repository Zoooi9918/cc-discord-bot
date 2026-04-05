from .role import Role

async def setup(bot):
    await bot.add_cog(Role(bot))
