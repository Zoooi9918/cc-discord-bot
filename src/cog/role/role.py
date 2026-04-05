"""
Role management - Dropdown role menus, Reaction roles
Combined /roles and /rr into single /role command
"""
import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Select, Modal, TextInput, RoleSelect
from config import config
from permissions import permissions, require_permission


# ==================== ROLE MENU UI ====================

class RoleActionSelect(Select):
    """Dropdown for role management actions"""
    def __init__(self):
        options = [
            discord.SelectOption(label="Create Role Menu", value="create_menu", description="Create dropdown role selection", emoji="🎭"),
            discord.SelectOption(label="Create Reaction Roles", value="create_rr", description="Create reaction role message", emoji="🔘"),
            discord.SelectOption(label="Add Reaction Role", value="add_rr", description="Add reaction to existing message", emoji="➕"),
        ]
        super().__init__(placeholder="🎭 Select action...", options=options)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]
        
        if action == "create_menu":
            # Get all roles from guild (excluding @everyone)
            roles = [r for r in interaction.guild.roles if r.name != "@everyone"]
            
            if not roles:
                await interaction.response.send_message(
                    "❌ No roles found in this server.",
                    ephemeral=True
                )
                return
            
            # Sort by position (highest first, excluding @everyone)
            roles.sort(key=lambda r: r.position, reverse=True)
            
            embed = discord.Embed(
                title="🎭 Create Role Menu",
                description="**Step 1:** Select roles from the dropdown below\n**Step 2:** Click the 'Create Menu' button\n**Step 3:** Enter title and description",
                color=discord.Color.blurple()
            )
            
            view = RoleMenuCreatorView(interaction.user.id, roles)
            await interaction.response.edit_message(content=None, embed=embed, view=view)
            
        elif action == "create_rr":
            modal = ReactionRoleCreateModal()
            await interaction.response.send_modal(modal)
        elif action == "add_rr":
            modal = ReactionRoleAddModal()
            await interaction.response.send_modal(modal)


class RoleMenuView(View):
    """Main role management menu"""
    def __init__(self, user_id: int, bot):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.bot = bot
        self.add_item(RoleActionSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class RoleMenuCreatorView(View):
    """View for creating role menu - select roles then click button"""
    def __init__(self, user_id: int, available_roles: list):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.available_roles = available_roles
        self.selected_role_ids = []
        self.add_item(RoleSelectionDropdown(available_roles, self))
    
    @discord.ui.button(label="Create Menu", style=discord.ButtonStyle.green, emoji="✅", row=1)
    async def create_menu(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.selected_role_ids:
            await interaction.response.send_message("❌ Please select at least one role first!", ephemeral=True)
            return
        
        # Show modal for title and description
        modal = RoleMenuFinalizeModal(self.selected_role_ids, interaction.guild)
        await interaction.response.send_modal(modal)
    
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class RoleSelectionDropdown(Select):
    """Dropdown to select which roles to include in the menu"""
    def __init__(self, available_roles: list, parent_view):
        self.parent_view = parent_view
        options = []
        for role in available_roles[:25]:  # Discord limit
            options.append(discord.SelectOption(
                label=role.name,
                value=str(role.id),
                emoji="🎭"
            ))
        
        super().__init__(
            placeholder="🎭 Select roles to include in menu...",
            min_values=1,
            max_values=len(options),
            options=options
        )
    
    async def callback(self, interaction: discord.Interaction):
        # Update selected roles
        self.parent_view.selected_role_ids = [int(v) for v in self.values]
        
        selected_count = len(self.parent_view.selected_role_ids)
        embed = discord.Embed(
            title="🎭 Create Role Menu",
            description=f"**Step 1:** Select roles from the dropdown below ✅\n**Step 2:** Click the 'Create Menu' button\n**Step 3:** Enter title and description\n\n**Selected: {selected_count} role(s)**",
            color=discord.Color.green()
        )
        
        await interaction.response.edit_message(embed=embed, view=self.parent_view)


class RoleMenuFinalizeModal(Modal):
    """Modal to finalize the role menu with title and description"""
    def __init__(self, selected_role_ids: list, guild: discord.Guild):
        super().__init__(title="Finalize Role Menu")
        self.selected_role_ids = selected_role_ids
        self.guild = guild
        
        self.title_input = TextInput(
            label="Title",
            placeholder="🎮 Game Roles",
            required=True,
            max_length=100
        )
        self.desc = TextInput(
            label="Description",
            placeholder="Select your favorite games",
            required=False,
            default="Select from the options below:",
            max_length=300,
            style=discord.TextStyle.paragraph
        )
        self.add_item(self.title_input)
        self.add_item(self.desc)
    
    async def on_submit(self, interaction: discord.Interaction):
        # Get selected roles
        roles = []
        for role_id in self.selected_role_ids:
            role = self.guild.get_role(role_id)
            if role:
                roles.append(role)
        
        if not roles:
            await interaction.response.send_message("❌ Selected roles not found", ephemeral=True)
            return
        
        # Create embed
        embed = discord.Embed(
            title=self.title_input.value,
            description=self.desc.value,
            color=discord.Color.blurple()
        )
        embed.set_footer(text="Select roles from the dropdown below")
        
        # Create dropdown view with ONLY selected roles
        view = CustomRoleSelectView(interaction.client, [r.id for r in roles], [r.name for r in roles])
        
        # Send public message
        await interaction.response.send_message(embed=embed, view=view)
        
        # Confirm to staff
        await interaction.followup.send(f"✅ Role menu created with {len(roles)} role(s)!", ephemeral=True)


class CustomRoleSelectView(View):
    """Persistent view with custom role dropdown"""
    def __init__(self, bot, allowed_role_ids: list, role_names: list = None):
        super().__init__(timeout=None)
        self.bot = bot
        self.allowed_role_ids = allowed_role_ids
        # Create unique custom_id based on role IDs
        custom_id = f"role_menu_{hash(tuple(sorted(allowed_role_ids))) % 100000}"
        self.add_item(CustomRoleSelect(allowed_role_ids, role_names or [], custom_id))


class CustomRoleSelect(Select):
    """String-based select that only shows allowed roles"""
    def __init__(self, allowed_role_ids: list, role_names: list, custom_id: str):
        options = []
        for i, role_id in enumerate(allowed_role_ids):
            name = role_names[i] if i < len(role_names) else f"Role {role_id}"
            options.append(discord.SelectOption(label=name, value=str(role_id)))
        
        super().__init__(
            placeholder="🎭 Select roles...",
            min_values=0,
            max_values=len(options),
            options=options,
            custom_id=custom_id
        )
        self.allowed_role_ids = allowed_role_ids

    async def callback(self, interaction: discord.Interaction):
        selected_ids = [int(v) for v in self.values]
        member = interaction.user
        guild = interaction.guild
        
        added_roles = []
        removed_roles = []
        
        # Add selected roles, remove unselected
        for role_id in self.allowed_role_ids:
            role = guild.get_role(role_id)
            if not role:
                continue
            
            if role_id in selected_ids:
                if role not in member.roles:
                    try:
                        await member.add_roles(role, reason="Role menu selection")
                        added_roles.append(role)
                    except discord.Forbidden:
                        pass
            else:
                if role in member.roles:
                    try:
                        await member.remove_roles(role, reason="Role menu selection")
                        removed_roles.append(role)
                    except discord.Forbidden:
                        pass
        
        response_parts = []
        if added_roles:
            response_parts.append(f"✅ Added: {', '.join(r.mention for r in added_roles)}")
        if removed_roles:
            response_parts.append(f"➖ Removed: {', '.join(r.mention for r in removed_roles)}")
        
        if not response_parts:
            response_parts.append("No changes made.")
        
        await interaction.response.send_message("\n".join(response_parts), ephemeral=True)


# ==================== REACTION ROLES ====================

class ReactionRoleCreateModal(Modal):
    def __init__(self):
        super().__init__(title="Create Reaction Role Message")
        self.title_input = TextInput(label="Title", placeholder="Reaction Roles", required=True, max_length=100)
        self.desc = TextInput(
            label="Description",
            placeholder="React to get a role",
            required=False,
            default="React to get a role",
            max_length=500,
            style=discord.TextStyle.paragraph
        )
        self.add_item(self.title_input)
        self.add_item(self.desc)

    async def on_submit(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title=self.title_input.value,
            description=self.desc.value,
            color=discord.Color.blue()
        )
        embed.set_footer(text="Use /role → Add Reaction Role to add roles")
        
        await interaction.response.send_message(embed=embed)
        msg = await interaction.original_response()
        config.add_reaction_role(interaction.guild.id, msg.id, "__init__", 0)
        
        await interaction.followup.send(f"✅ Message ID: `{msg.id}`", ephemeral=True)


class ReactionRoleAddModal(Modal):
    def __init__(self):
        super().__init__(title="Add Reaction Role")
        self.message_id = TextInput(label="Message ID", placeholder="123456789012345678", required=True, max_length=20)
        self.emoji = TextInput(label="Emoji", placeholder="🎮", required=True, max_length=10)
        self.role_id = TextInput(label="Role ID", placeholder="123456789012345678", required=True, max_length=20)
        self.add_item(self.message_id)
        self.add_item(self.emoji)
        self.add_item(self.role_id)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            msg = await interaction.channel.fetch_message(int(self.message_id.value))
            role = interaction.guild.get_role(int(self.role_id.value))
            if not role:
                raise ValueError("Role not found")
        except:
            await interaction.response.send_message("❌ Invalid message or role ID", ephemeral=True)
            return
        
        await msg.add_reaction(self.emoji.value)
        config.add_reaction_role(interaction.guild.id, int(self.message_id.value), self.emoji.value, role.id)
        
        await interaction.response.send_message(f"✅ {self.emoji.value} → {role.mention}", ephemeral=True)


# ==================== ROLE COG ====================

class Role(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="role", description="Role management (dropdown menus & reaction roles)")
    @require_permission("admin", "operations")
    async def role_cmd(self, interaction: discord.Interaction):
        view = RoleMenuView(interaction.user.id, self.bot)
        await interaction.response.send_message("🎭 **Role Management** - Select action:", view=view, ephemeral=True)

    # Reaction role listeners
    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.member is None or payload.member.bot:
            return
        
        role_id = config.get_reaction_role(payload.guild_id, payload.message_id, str(payload.emoji))
        if not role_id:
            return
        
        guild = self.bot.get_guild(payload.guild_id)
        role = guild.get_role(role_id)
        
        if role:
            try:
                await payload.member.add_roles(role, reason="Reaction role")
            except:
                pass

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        role_id = config.get_reaction_role(payload.guild_id, payload.message_id, str(payload.emoji))
        if not role_id:
            return
        
        guild = self.bot.get_guild(payload.guild_id)
        member = guild.get_member(payload.user_id)
        role = guild.get_role(role_id)
        
        if role and member:
            try:
                await member.remove_roles(role, reason="Reaction role removed")
            except:
                pass


async def setup(bot: commands.Bot):
    await bot.add_cog(Role(bot))
