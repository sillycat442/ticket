import discord
from discord.ext import commands

TOKEN = "MTQ2NzQ0MTM5NjMxODIxMjE3MQ.GX6N73.zCkEaCSNE5boa020oCHpOURUuxD1yavbZzf1SE"
TICKET_CATEGORY_ID = 1467463891465408544
STAFF_ROLE_ID = 1467473871295746285  # <-- Replace with your actual staff role ID

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# --- Modal for adding a user ---
class AddUserModal(discord.ui.Modal, title="Add User to Ticket"):
    user_input = discord.ui.TextInput(
        label="User ID or @Mention",
        placeholder="Enter user ID (e.g., 123456789012345678) or @user",
        required=True,
        max_length=40,
    )

    async def on_submit(self, interaction: discord.Interaction):
        value = self.user_input.value.strip()
        user = None

        # Try to extract user ID from mention or direct input
        import re
        match = re.match(r'<@!?(\d+)>', value)
        if match:
            user_id = match.group(1)
        elif value.isdigit():
            user_id = value
        else:
            user_id = None

        if user_id:
            try:
                user = await interaction.guild.fetch_member(int(user_id))
            except Exception:
                user = None

        if not user:
            await interaction.response.send_message("❌ Could not find that user.", ephemeral=True)
            return
        await interaction.channel.set_permissions(user, read_messages=True, send_messages=True)
        await interaction.response.send_message(
            f"✅ Successfully added **{user.name}** to the ticket.", ephemeral=True
        )
        embed = discord.Embed(
            description=f"**{user.name}** has been added to this ticket by {interaction.user.mention}.",
            color=discord.Color.green()
        )
        embed.set_author(name="User Added", icon_url=interaction.user.display_avatar.url)
        await interaction.channel.send(embed=embed)

# --- Modal for reminding a user ---
class RemindUserModal(discord.ui.Modal, title="Remind User in Ticket"):
    user_input = discord.ui.TextInput(
        label="User ID or @Mention",
        placeholder="Enter user ID (e.g., 123456789012345678) or @user",
        required=True,
        max_length=40,
    )

    async def on_submit(self, interaction: discord.Interaction):
        value = self.user_input.value.strip()
        user = None
        user_id = None
        if value.startswith("<@") and value.endswith(">"):
            user_id = value.replace("<@", "").replace("!", "").replace(">", "")
        elif value.isdigit():
            user_id = value

        if user_id:
            try:
                user = await interaction.client.fetch_user(int(user_id))
            except Exception:
                user = None

        if not user:
            await interaction.response.send_message("❌ Could not find that user.", ephemeral=True)
            return

        ticket_channel_link = interaction.channel.mention

        try:
            dm_embed = discord.Embed(
                description=f"⚠️ please check your ticket ➔ {ticket_channel_link}",
                color=discord.Color.orange()
            )
            dm_embed.set_footer(text=f"sent by {interaction.user.name}")
            await user.send(embed=dm_embed)
            ephemeral_msg = f"✅ Reminder sent to **{user.name}** via DM."
        except Exception:
            ephemeral_msg = f"⚠️ Could not send DM to **{user.name}** (DMs may be closed)."

        await interaction.response.send_message(ephemeral_msg, ephemeral=True)

        embed = discord.Embed(
            description=f"{user.mention} has been reminded by {interaction.user.mention}.",
            color=discord.Color.orange()
        )
        embed.set_author(name="User Reminded", icon_url=interaction.user.display_avatar.url)
        await interaction.channel.send(embed=embed)

# --- Ticket actions view (persistent) ---
class TicketActions(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def is_staff(self, user):
        return any(role.id == STAFF_ROLE_ID for role in getattr(user, "roles", []))

    @discord.ui.button(label="Close Ticket", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.channel.delete()

    @discord.ui.button(label="Add User", style=discord.ButtonStyle.secondary, emoji="👤", custom_id="add_user")
    async def add_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.is_staff(interaction.user):
            await interaction.response.send_message("No Staff Role.", ephemeral=True)
            return
        await interaction.response.send_modal(AddUserModal())

    @discord.ui.button(label="Remind User", style=discord.ButtonStyle.secondary, emoji="🔔", custom_id="remind_user")
    async def remind_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.is_staff(interaction.user):
            await interaction.response.send_message("No Staff Role.", ephemeral=True)
            return
        await interaction.response.send_modal(RemindUserModal())

# --- Ticket creation button ---
class TicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Create Ticket", style=discord.ButtonStyle.primary, custom_id="create_ticket")
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        user = interaction.user
        category = guild.get_channel(TICKET_CATEGORY_ID)
        staff_role = guild.get_role(STAFF_ROLE_ID)

        # Use user display name for ticket channel name
        ticket_channel_name = f"ticket-{user.name}"

        # Check for existing ticket channel for this user
        existing_channel = None
        if category:
            for channel in category.text_channels:
                if channel.name == ticket_channel_name:
                    existing_channel = channel
                    break

        if existing_channel:
            await interaction.response.send_message(
                f"❌ You already have an open ticket: {existing_channel.mention}", ephemeral=True
            )
            return

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        }
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
        channel = await guild.create_text_channel(
            name=ticket_channel_name,
            category=category,
            overwrites=overwrites
        )
        embed = discord.Embed(
            title="🎟️ TICKET CREATED",
            description="Please wait patiently for support.\nProvide all relevant information about your issue.",
            color=discord.Color.blue(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="Created By", value=user.mention)
        embed.add_field(name="User ID", value=f"`{user.id}`")
        await channel.send(embed=embed, view=TicketActions())
        await interaction.response.send_message(f"Ticket created: {channel.mention}", ephemeral=True)

@bot.command()
async def ticket(ctx):
    embed = discord.Embed(
        title="**CREATE TICKET**",
        description="Please Click The Button Below To Create A Support Ticket",
        color=discord.Color.blue()
    )
    await ctx.send(embed=embed, view=TicketButton())

@bot.event
async def on_ready():
    bot.add_view(TicketButton())
    bot.add_view(TicketActions())
    print(f"✅ Logged in as {bot.user}")

bot.run(TOKEN)