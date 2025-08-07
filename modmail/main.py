import discord
from discord.ext import commands
import os
import asyncio
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Bot configuration
TOKEN = os.getenv("BOT_TOKEN")
PREFIX = os.getenv("DEFAULT_PREFIX", "!")
GUILD_ID = int(os.getenv("DEFAULT_SERVER", "0"))
OWNER_ID = int(os.getenv("OWNER_USERS", "0"))

# Set bot intents
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

# Create bot instance
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

# Store active modmail sessions
active_sessions = {}

@bot.event
async def on_ready():
    print(f"{bot.user} is online!")
    print(f"Bot ID: {bot.user.id}")
    print(f"Number of servers: {len(bot.guilds)}")

@bot.event
async def on_message(message):
    # Ignore bot's own messages
    if message.author.bot:
        return
    
    # If it's a DM and not a command
    if isinstance(message.channel, discord.DMChannel) and not message.content.startswith(PREFIX):
        await handle_modmail_message(message)
        return
    
    # Process commands
    await bot.process_commands(message)

async def handle_modmail_message(message):
    """Handles modmail messages"""
    user = message.author
    guild = bot.get_guild(GUILD_ID)
    
    if not guild:
        await user.send("❌ Could not find the specified server.")
        return
    
    # Find or create modmail channel
    channel_name = f"modmail-{user.id}"
    modmail_channel = discord.utils.get(guild.text_channels, name=channel_name)
    
    if not modmail_channel:
        # Create a new modmail channel
        category = discord.utils.get(guild.categories, name="ModMail")
        if not category:
            category = await guild.create_category("ModMail")
        
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        
        modmail_channel = await guild.create_text_channel(
            channel_name,
            category=category,
            overwrites=overwrites
        )
        
        # Send welcome message
        embed = discord.Embed(
            title="📬 New ModMail Session",
            description=f"User: {user.mention} ({user.id})\nCreated At: {discord.utils.format_dt(discord.utils.utcnow())}",
            color=0x00ff00
        )
        embed.set_thumbnail(url=user.display_avatar.url)
        await modmail_channel.send(embed=embed)
        
        # Notify user
        await user.send("✅ Your message has been sent to the staff. We will reply to you as soon as possible.")
    
    # Forward message to modmail channel
    embed = discord.Embed(
        description=message.content,
        color=0x3498db,
        timestamp=message.created_at
    )
    embed.set_author(name=f"{user.display_name}", icon_url=user.display_avatar.url)
    
    if message.attachments:
        embed.add_field(name="Attachments", value="\n".join([att.url for att in message.attachments]), inline=False)
    
    await modmail_channel.send(embed=embed)

@bot.event
async def on_message_edit(before, after):
    """Handles message edits"""
    if before.author.bot or before.content == after.content:
        return
    
    if isinstance(before.channel, discord.DMChannel):
        # Handle DM edits
        pass

@bot.command(name="reply", aliases=["r"])
@commands.has_permissions(manage_messages=True)
async def reply_command(ctx, *, message):
    """Replies to a modmail message"""
    if not ctx.channel.name.startswith("modmail-"):
        await ctx.send("❌ This command can only be used in a modmail channel.")
        return
    
    # Extract user ID
    user_id = int(ctx.channel.name.split("-")[1])
    user = bot.get_user(user_id)
    
    if not user:
        await ctx.send("❌ Could not find the user.")
        return
    
    try:
        # Send reply to user
        embed = discord.Embed(
            description=message,
            color=0xe74c3c,
            timestamp=discord.utils.utcnow()
        )
        embed.set_author(name=f"{ctx.author.display_name} (Staff)", icon_url=ctx.author.display_avatar.url)
        
        await user.send(embed=embed)
        
        # Confirm in channel
        await ctx.message.add_reaction("✅")
        
    except discord.Forbidden:
        await ctx.send("❌ Could not send message to user. User may have DMs closed.")

@bot.command(name="close")
@commands.has_permissions(manage_messages=True)
async def close_command(ctx, *, reason="No reason provided"):
    """Closes a modmail session"""
    if not ctx.channel.name.startswith("modmail-"):
        await ctx.send("❌ This command can only be used in a modmail channel.")
        return
    
    # Extract user ID
    user_id = int(ctx.channel.name.split("-")[1])
    user = bot.get_user(user_id)
    
    # Notify user
    if user:
        try:
            embed = discord.Embed(
                title="📪 ModMail Session Closed",
                description=f"Reason: {reason}",
                color=0x95a5a6,
                timestamp=discord.utils.utcnow()
            )
            await user.send(embed=embed)
        except discord.Forbidden:
            pass
    
    # Delete channel
    await ctx.send(f"🗑️ Session closed. Reason: {reason}")
    await asyncio.sleep(3)
    await ctx.channel.delete()

@bot.command(name="help")
async def help_command(ctx):
    """Displays help information"""
    if isinstance(ctx.channel, discord.DMChannel):
        embed = discord.Embed(
            title="📬 ModMail Help",
            description="Direct message me to contact staff!",
            color=0x3498db
        )
        embed.add_field(name="How to Use", value="Simply send your message in this DM channel, and staff will receive and reply to you.", inline=False)
    else:
        embed = discord.Embed(
            title="🛠️ Staff Commands",
            color=0xe74c3c
        )
        embed.add_field(name=f"{PREFIX}reply <message>", value="Reply to a user's message", inline=False)
        embed.add_field(name=f"{PREFIX}close [reason]", value="Close a modmail session", inline=False)
    
    await ctx.send(embed=embed)

@bot.command(name="status")
@commands.is_owner()
async def status_command(ctx):
    """Displays bot status"""
    embed = discord.Embed(
        title="🤖 Bot Status",
        color=0x00ff00
    )
    embed.add_field(name="Latency", value=f"{round(bot.latency * 1000)}ms", inline=True)
    embed.add_field(name="Servers", value=len(bot.guilds), inline=True)
    embed.add_field(name="Users", value=len(bot.users), inline=True)
    
    await ctx.send(embed=embed)

# Error handling
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You do not have permission to use this command.")
    elif isinstance(error, commands.CommandNotFound):
        pass  # Ignore unknown commands
    else:
        print(f"Error: {error}")

if __name__ == "__main__":
    if not TOKEN:
        print("Error: BOT_TOKEN environment variable not found")
        sys.exit(1)
    
    try:
        bot.run(TOKEN)
    except Exception as e:
        print(f"Error starting bot: {e}")
        sys.exit(1)


