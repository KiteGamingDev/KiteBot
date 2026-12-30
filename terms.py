# KiteBot (c) 2026 KiteGaming_Dev. See LICENSE.
__version__ = "1.2"
"""Owner acceptance of the privacy policy, and server rules."""
import discord
from discord import app_commands
from bot import bot
from extras import conf, save, reply

VERSION = 1
OPEN = ("terms", "setup", "rules", "setuphelp", "version", "form")  # needed before accepting
POLICY = "https://github.com/KiteGamingDev/KiteBot/blob/main/PRIVACY.md"
NOTICE = ("**KiteBot privacy notice**\n"
          "This bot reads messages to run its features (text-to-speech, reactions). "
          "**Deleted messages may be copied to a staff log**, along with joins, leaves and timeouts. "
          f"Full policy: {POLICY}")


def accepted(guild):
    return conf(guild.id).get("accepted", {}).get("version") == VERSION


async def gate(i):
    if not i.guild or accepted(i.guild) or (i.command and i.command.name in OPEN):
        return True
    await reply(i, "The server owner has to run /terms and accept the privacy policy first.")
    return False

bot.tree.interaction_check = gate


class Accept(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=600)

    @discord.ui.button(label="I accept", style=discord.ButtonStyle.success)
    async def accept(self, i, button):
        if i.user.id != i.guild.owner_id:
            return await reply(i, "Only the server owner can accept.")
        try:  # members have to be able to see the notice
            await i.channel.send(NOTICE)
        except discord.HTTPException:
            return await reply(i, "I can't post here. Run /terms in a channel I can write in.")
        conf(i.guild.id)["accepted"] = {"version": VERSION, "by": i.user.id,
                                        "at": discord.utils.utcnow().isoformat()}
        save()
        await i.response.edit_message(content="Accepted. KiteBot is ready.", view=None)


@bot.tree.command(description="Server owner: read and accept the privacy policy")
@app_commands.guild_only()
async def terms(i: discord.Interaction):
    if i.user.id != i.guild.owner_id:
        return await reply(i, f"Only the server owner can accept. Policy: {POLICY}")
    text = (f"Read the privacy policy first: {POLICY}\n\nBy accepting you agree that:\n"
            "1. You tell your members about it. A notice is posted in this channel, so use your rules channel.\n"
            "2. You follow Discord's Terms of Service and are responsible for how KiteBot is used here.\n"
            "3. You understand that with Administrator the bot can change or delete almost anything.")
    await i.response.send_message(text, view=Accept(), ephemeral=True)


@bot.event
async def on_guild_join(guild):
    await bot.add_commands(guild)
    channels = [guild.system_channel, *guild.text_channels]
    target = next((c for c in channels if c and c.permissions_for(guild.me).send_messages), None)
    if target:
        await target.send(f"Thanks for adding KiteBot. To start: `/setup` builds the channels (skip if you have them), then the **server owner** runs `/terms` in the rules channel. Other commands stay locked until then.\n{POLICY}")


# ---------- rules ----------
BASIC = ["Be respectful.", "No spam or self-promo without permission.", "Keep it safe for work.",
         "Don't share personal info.", "Listen to staff."]
DETAILED = [
    "Follow Discord's Terms of Service and Community Guidelines. You must be at least 13.",
    "Respect everyone. No harassment, bullying, hate speech or slurs.",
    "No NSFW, sexual or suggestive content, including jokes, images, names and profile pictures.",
    "No gore or disturbing media.",
    "No threats, and nothing that encourages or celebrates harm.",
    "No spam, flooding or pointless pings.",
    "No advertising, invite links or unsolicited DMs without staff permission.",
    "Don't share anyone's personal information, including your own.",
    "No scams, malware, IP loggers or suspicious links.",
    "No piracy or cheats that break a game's rules.",
    "Use each channel for its topic.",
    "Add a warning to flashing or loud media, and spoiler-tag spoilers.",
    "No impersonating staff, creators or other members.",
    "Don't get around mutes or bans with other accounts.",
    "Report problems to staff or open a ticket. Don't argue it out in chat.",
    "Use common sense. Staff have the final say, and rules may change."]
STRICT = DETAILED + [
    "No swearing.",
    "No politics or other heated topics.",
    "English only, unless someone needs a translation.",
    "Keep venting and serious personal issues out of public chat. Members aren't professionals.",
    "Don't put anyone on a pedestal. Staff and members are treated as equals."]
LEVELS = {"basic": BASIC, "detailed": DETAILED, "strict": STRICT}


@bot.tree.command(description="Post or update the server rules")
@app_commands.default_permissions(administrator=True)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.choices(level=[app_commands.Choice(name=n, value=n) for n in LEVELS])
async def rules(i: discord.Interaction, level: str, channel: discord.TextChannel = None):
    channel = channel or i.channel
    await i.response.defer(ephemeral=True)
    text = "**Server rules**\n" + "\n".join(f"**{n}.** {r}" for n, r in enumerate(LEVELS[level], 1))
    old = None
    async for m in channel.history(limit=50):  # replace my earlier rules instead of adding more
        if m.author == bot.user and m.content.startswith(("**Server rules**", "1. Be respectful")):
            old = m
            break
    if old:
        await old.edit(content=text)
    else:
        await channel.send(text)
    await i.followup.send(f"Posted the {level} rules in {channel.mention}.", ephemeral=True)
