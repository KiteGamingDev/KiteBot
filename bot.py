# KiteBot (c) 2026 KiteGaming_Dev. All rights reserved.
__version__ = "1.0"
import asyncio, json, os
import logsetup  # noqa: F401  (starts the log file)
from pathlib import Path
import discord
from discord import app_commands

HERE = Path(__file__).parent
PRESETS = HERE / "presets"


class Bot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True  # needed for welcome messages
        intents.message_content = True  # needed for text-to-speech
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.lock = asyncio.Lock()

    async def add_commands(self, guild):
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)

    async def on_ready(self):
        for guild in self.guilds:
            await self.add_commands(guild)
        print(f"Online as {self.user}")

    async def on_guild_join(self, guild):
        await self.add_commands(guild)


bot = Bot()


async def build(guild, preset):
    """Creates whatever is missing. Existing items are left alone."""
    made = 0
    roles = {}
    # New roles land at the bottom, so creating highest first keeps the order.
    for r in preset["roles"]:
        role = discord.utils.get(guild.roles, name=r["name"])
        if not role:
            role = await guild.create_role(
                name=r["name"],
                colour=discord.Colour.from_str(r.get("color", "#000000")),
                hoist=r.get("hoist", False),
                permissions=discord.Permissions(**{p: True for p in r.get("perms", [])}),
            )
            made += 1
        roles[r["name"]] = role
    staff = [roles[r["name"]] for r in preset["roles"] if r.get("staff")]

    for cat in preset["categories"]:
        category = discord.utils.get(guild.categories, name=cat["name"])
        if not category:
            overwrites = {}
            if cat.get("private"):
                overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=False)
                for target in [*staff, guild.me]:
                    overwrites[target] = discord.PermissionOverwrite(view_channel=True)
            category = await guild.create_category(cat["name"], overwrites=overwrites)
            made += 1

        for c in cat["channels"]:
            name = preset["style"].format(emoji=c["emoji"], name=c["name"])
            if discord.utils.get(category.channels, name=name):
                continue
            extra = {}
            if c.get("readonly"):
                overwrites = dict(category.overwrites)
                overwrites[guild.default_role] = discord.PermissionOverwrite(
                    send_messages=False, create_public_threads=False, create_private_threads=False)
                for target in [*staff, guild.me]:
                    overwrites[target] = discord.PermissionOverwrite(send_messages=True)
                extra["overwrites"] = overwrites
            if c.get("type") == "voice":
                channel = await category.create_voice_channel(name, **extra)
                if c.get("afk"):
                    await guild.edit(afk_channel=channel, afk_timeout=900)
            else:
                if c.get("type") == "news" and "COMMUNITY" in guild.features:
                    extra["news"] = True
                channel = await category.create_text_channel(name, **extra)
                if "message" in c:
                    await channel.send(c["message"])
            made += 1
    return made


@bot.tree.command(description="Build this server from a preset")
@app_commands.default_permissions(administrator=True)
@app_commands.checks.has_permissions(administrator=True)
async def setup(interaction: discord.Interaction, preset: str = "creator"):
    files = {p.stem: p for p in PRESETS.glob("*.json")}
    if preset not in files:
        await interaction.response.send_message(
            f"No preset called {preset}. Available: {', '.join(files)}", ephemeral=True)
        return
    if bot.lock.locked():
        await interaction.response.send_message("A build is already running.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    async with bot.lock:
        try:
            data = json.loads(files[preset].read_text(encoding="utf-8"))
            made = await build(interaction.guild, data)
            result = f"Done. Created {made} items."
        except discord.Forbidden:
            result = "Discord blocked that. Give the bot Administrator and drag its role to the top, then run /setup again."
        except Exception as e:
            result = f"Stopped: {e}"
    await interaction.followup.send(result, ephemeral=True)


def get_token():
    f = HERE / "token.txt"
    return os.getenv("DISCORD_TOKEN") or (f.read_text().strip() if f.exists() else "")


if __name__ == "__main__":
    if not get_token():
        raise SystemExit("Put your bot token in token.txt next to bot.py")
    bot.run(get_token())
