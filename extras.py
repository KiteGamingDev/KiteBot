# KiteBot (c) 2026 KiteGaming_Dev. All rights reserved.
__version__ = "1.2"
"""Voice following, slash commands and the role picker."""
import datetime, json, random, re, time
import xml.etree.ElementTree as ET
import aiohttp
from discord.ext import tasks
import discord
from discord import app_commands
from bot import bot, HERE
import tts
import credit
from logsetup import log
from version import VERSION, report

CONFIG = HERE / "config.json"
settings = {"follow_id": 0, "follow": False}
if CONFIG.exists():
    settings.update(json.loads(CONFIG.read_text()))


def save():
    CONFIG.write_text(json.dumps(settings))


def conf(gid):
    """Per-server settings, changed with /config."""
    return settings.setdefault("guilds", {}).setdefault(str(gid), {})


def chosen(guild, key, suffix):
    return guild.get_channel(conf(guild.id).get(key, 0)) or find(guild.text_channels, suffix)


def ping_role(guild):
    return guild.get_role(conf(guild.id).get("ping", 0)) or discord.utils.get(guild.roles, name="Video Ping")


# ---------- claims: only one person may move the bot ----------
claims = {}  # server id -> {"user", "until" (timed) or "left" (when they left voice)}
AWAY_LIMIT = 300


def claimer(gid):
    c = claims.get(gid)
    if c:
        now = time.time()
        if (c["until"] and now >= c["until"]) or (not c["until"] and c["left"] and now - c["left"] >= AWAY_LIMIT):
            del claims[gid]
            return None
        return c["user"]


def blocked(guild, user):
    return claimer(guild.id) not in (None, user.id)


# ---------- voice following ----------
async def go(guild, channel):
    vc = guild.voice_client
    if channel is None:
        if vc:
            await vc.disconnect(force=True)
    elif not vc:
        await channel.connect(self_deaf=False)
    elif vc.channel != channel:
        await vc.move_to(channel)


async def sync_follow():
    uid = settings["follow_id"]
    for room in list(settings.get("quiet", [])):
        channel = bot.get_channel(room)
        if channel:
            await clean_quiet(channel)
    for g in bot.guilds:
        target = next((c for c in g.voice_channels if uid in c.voice_states), None)
        if claimer(g.id) not in (None, uid):
            continue
        await go(g, target if settings["follow"] else None)


@bot.event
async def on_voice_state_update(member, before, after):
    owner = claimer(member.guild.id)  # expire old claims before touching the timer
    if owner == member.id and before.channel != after.channel:
        claims[member.guild.id]["left"] = None if after.channel else time.time()
    if (settings["follow"] and member.id == settings["follow_id"] and before.channel != after.channel
            and owner in (None, member.id)):
        await go(member.guild, after.channel)
    if before.channel and before.channel != after.channel:
        await clean_quiet(before.channel)


# ---------- quiet rooms ----------
async def clean_quiet(channel):
    rooms = settings.get("quiet", [])
    if channel.id not in rooms or any(u != bot.user.id for u in channel.voice_states):
        return
    rooms.remove(channel.id)
    save()
    try:
        if channel.guild.voice_client and channel.guild.voice_client.channel == channel:
            await go(channel.guild, None)
        await channel.delete()
    except discord.NotFound:
        pass


# ---------- role picker ----------
GROUPS = {
    "Color": ["Red", "Orange", "Yellow", "Green", "Blue", "Purple", "Pink", "Brown", "Black", "White"],
    "Pronouns": ["He/Him", "She/Her", "They/Them", "It/Its", "Any Pronouns", "Ask Pronouns"],
    "Pings": ["Video Ping", "Stream Ping", "Server Ping", "Event Ping"],
    "Interests": ["Minecraft", "CS2", "ESP32", "Python", "Game Dev"],
}


class RoleSelect(discord.ui.Select):
    def __init__(self, group, names):
        super().__init__(custom_id=f"roles:{group}", placeholder=group, min_values=0,
                         max_values=1 if group == "Color" else len(names),
                         options=[discord.SelectOption(label=n) for n in names])
        self.names = names

    async def callback(self, i):
        await i.response.defer(ephemeral=True)
        found = [r for n in self.names if (r := discord.utils.get(i.guild.roles, name=n))]
        add = [r for r in found if r.name in self.values]
        remove = [r for r in found if r not in add and r in i.user.roles]
        if remove:
            await i.user.remove_roles(*remove)
        if add:
            await i.user.add_roles(*add)
        await i.followup.send("Roles updated.", ephemeral=True)


class RolePanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for group, names in GROUPS.items():
            self.add_item(RoleSelect(group, names))


async def setup_hook():
    bot.add_view(RolePanel())
    bot.add_view(CustomRoles())
    bot.add_view(TicketOpen())
    bot.add_view(TicketClose())
    check_uploads.start()

bot.setup_hook = setup_hook


# ---------- commands ----------
def command(perm=None):
    def wrap(func):
        if perm:
            func = app_commands.default_permissions(**{perm: True})(func)
            func = app_commands.checks.has_permissions(**{perm: True})(func)
        return bot.tree.command(description=func.__doc__)(func)
    return wrap


async def reply(i, text):
    await i.response.send_message(text, ephemeral=True)


@command("administrator")
async def rolepanel(i: discord.Interaction):
    """Post the pick-your-roles menu here"""
    mine = safe_roles(i.guild, conf(i.guild.id).get("menu", []))
    await i.channel.send("**Pick your roles**", view=CustomRoles(mine) if mine else RolePanel())
    await reply(i, "Posted.")


@command("manage_messages")
async def purge(i: discord.Interaction, amount: app_commands.Range[int, 1, 100]):
    """Delete recent messages"""
    await i.response.defer(ephemeral=True)
    gone = await i.channel.purge(limit=amount)
    await i.followup.send(f"Deleted {len(gone)}.", ephemeral=True)


@command("manage_channels")
async def slowmode(i: discord.Interaction, seconds: app_commands.Range[int, 0, 21600]):
    """Set slowmode for this channel"""
    await i.channel.edit(slowmode_delay=seconds)
    await reply(i, f"Slowmode: {seconds}s")


async def set_lock(i, locked):
    o = i.channel.overwrites_for(i.guild.default_role)
    o.send_messages = False if locked else None
    await i.channel.set_permissions(i.guild.default_role, overwrite=o)
    await reply(i, "Locked." if locked else "Unlocked.")


@command("manage_channels")
async def lock(i: discord.Interaction):
    """Stop members typing here"""
    await set_lock(i, True)


@command("manage_channels")
async def unlock(i: discord.Interaction):
    """Undo /lock"""
    await set_lock(i, False)


@command("moderate_members")
async def timeout(i: discord.Interaction, member: discord.Member, minutes: app_commands.Range[int, 1, 40320]):
    """Time a member out"""
    if member.top_role >= i.user.top_role and i.user != i.guild.owner:
        return await reply(i, "Their role is as high as yours.")
    await member.timeout(datetime.timedelta(minutes=minutes))
    await reply(i, f"Timed out {member.display_name} for {minutes} min.")


@command("manage_guild")
async def announce(i: discord.Interaction, title: str, text: str):
    """Post a fancy announcement here"""
    await i.channel.send(embed=discord.Embed(title=title, description=text, colour=0x5865F2))
    await reply(i, "Posted.")


@command("manage_messages")
async def poll(i: discord.Interaction, question: app_commands.Range[str, 1, 300], option1: app_commands.Range[str, 1, 55], option2: app_commands.Range[str, 1, 55]):
    """Start a 24 hour poll"""
    p = discord.Poll(question=question, duration=datetime.timedelta(hours=24))
    p.add_answer(text=option1).add_answer(text=option2)
    await i.response.send_message(poll=p)


@command()
async def serverinfo(i: discord.Interaction):
    """Show server stats"""
    g = i.guild
    await reply(i, f"{g.name}: {g.member_count} members, {len(g.channels)} channels, {len(g.roles) - 1} roles")


@command()
async def avatar(i: discord.Interaction, member: discord.Member):
    """Show someone's avatar"""
    await reply(i, member.display_avatar.url)


@command()
async def roll(i: discord.Interaction, sides: app_commands.Range[int, 2, 1000] = 6):
    """Roll a die"""
    await i.response.send_message(f"Rolled {random.randint(1, sides)} (d{sides})")


@command()
async def coinflip(i: discord.Interaction):
    """Flip a coin"""
    await i.response.send_message(random.choice(["Heads", "Tails"]))


@command()
async def ping(i: discord.Interaction):
    """Check the bot is alive"""
    await reply(i, f"Pong, {bot.latency * 1000:.0f} ms")


@bot.tree.error
async def on_error(i, error):
    log.error("Command failed", exc_info=error)
    send = i.followup.send if i.response.is_done() else i.response.send_message
    await send(f"Couldn't do that: {error}", ephemeral=True)


# ---------- community helpers ----------
def find(channels, name):
    return next((c for c in channels if c.name.endswith(name)), None)


@command("administrator")
async def community(i: discord.Interaction):
    """Finish Community setup: announcements, AutoMod, forum, welcome screen"""
    await i.response.defer(ephemeral=True)
    g, report = i.guild, []
    if "COMMUNITY" not in g.features:
        return await i.followup.send("Enable Community first.", ephemeral=True)

    async def step(label, coro):
        try:
            await coro
            report.append(f"OK: {label}")
        except Exception as e:
            report.append(f"Skipped {label}: {e}")

    for c in g.text_channels:
        if c.name.endswith("-announcements") and not c.is_news():
            await step(c.name, c.edit(type=discord.ChannelType.news))

    if not find(g.forums, "project-showcase") and discord.utils.get(g.categories, name="The Workshop"):
        cat = discord.utils.get(g.categories, name="The Workshop")
        await step("project forum", g.create_forum("⭐｜project-showcase", category=cat))

    Kind = discord.AutoModRuleTriggerType
    rules = {
        "Block spam": discord.AutoModTrigger(type=Kind.spam),
        "Block mention spam": discord.AutoModTrigger(type=Kind.mention_spam, mention_limit=5),
        "Block slurs and sexual content": discord.AutoModTrigger(
            type=Kind.keyword_preset, presets=discord.AutoModPresets(slurs=True, sexual_content=True)),
    }
    existing = {r.name for r in await g.fetch_automod_rules()}
    for name, trigger in rules.items():
        if name not in existing:
            await step(name, g.create_automod_rule(
                name=name, event_type=discord.AutoModRuleEventType.message_send, trigger=trigger,
                actions=[discord.AutoModRuleAction(type=discord.AutoModRuleActionType.block_message)],
                enabled=True))

    picks = [("rules", "Read the rules", "📚"), ("general", "Say hi", "💬"),
             ("video-announcements", "New uploads", "🎬"), ("esp32-projects", "Builds and projects", "🔌")]
    screen = [discord.WelcomeChannel(channel=c, description=d, emoji=e)
              for name, d, e in picks if (c := find(g.text_channels, name))]
    await step("welcome screen", g.edit_welcome_screen(
        enabled=True, description="Welcome! Start with these channels.", welcome_channels=screen))
    await i.followup.send("\n".join(report)[:2000] or "Nothing to do.", ephemeral=True)


@bot.event
async def on_message(m):
    if m.author.bot or not m.guild or m.type not in (discord.MessageType.default, discord.MessageType.reply):
        return
    if not terms.accepted(m.guild):
        return
    await maybe_speak(m)
    name = getattr(m.channel, "name", "")
    if name.endswith("video-ideas"):
        await m.add_reaction("👍")
        await m.add_reaction("👎")
    elif name.endswith(("fan-art", "show-your-builds")) and m.attachments:
        await m.add_reaction("⭐")
        await m.create_thread(name=f"{m.author.display_name}'s post"[:100])


# ---------- welcome ----------
@bot.event
async def on_member_join(member):
    await modlog(member.guild, f"Joined: {member.mention} ({member.name})")
    channel = chosen(member.guild, "welcome", "welcome")
    if channel and terms.accepted(member.guild) and not member.bot and conf(member.guild.id).get("welcome_on", True):
        await channel.send(f"Welcome {member.mention}! Read the rules and say hi.")


# ---------- tickets ----------
def is_staff(member):
    mine = conf(member.guild.id).get("staff", [])
    return member.guild_permissions.administrator or any(r.name == "Staff" or r.id in mine for r in member.roles)


class TicketOpen(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Open a ticket", emoji="🎫", custom_id="ticket:open")
    async def open_ticket(self, i, button):
        await i.response.defer(ephemeral=True)
        g, mark = i.guild, f"ticket:{i.user.id}"
        old = discord.utils.get(g.text_channels, topic=mark)
        if old:
            return await i.followup.send(f"You already have one: {old.mention}", ephemeral=True)
        see = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        over = {g.default_role: discord.PermissionOverwrite(view_channel=False), i.user: see, g.me: see}
        for r in g.roles:
            if r.name in ("Owner", "Admin", "Staff") or r.id in conf(g.id).get("staff", []):
                over[r] = see
        cat = discord.utils.get(g.categories, name="Tickets") or await g.create_category("Tickets")
        channel = await g.create_text_channel(f"ticket-{i.user.name}"[:90], category=cat, topic=mark, overwrites=over)
        await channel.send(f"{i.user.mention} what do you need help with?", view=TicketClose())
        await i.followup.send(f"Made {channel.mention}", ephemeral=True)


class TicketClose(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close ticket", style=discord.ButtonStyle.danger, custom_id="ticket:close")
    async def close_ticket(self, i, button):
        owner = i.channel.topic == f"ticket:{i.user.id}"
        if not (owner or is_staff(i.user)):
            return await reply(i, "Only staff or the ticket owner can close this.")
        await i.response.send_message("Closing...")
        await i.channel.delete()


@command("administrator")
async def ticketpanel(i: discord.Interaction):
    """Post the Open a ticket button here"""
    await i.channel.send("**Need help?** Press the button to talk to staff privately.", view=TicketOpen())
    await reply(i, "Posted.")


# ---------- YouTube upload alerts ----------
FEED = "https://www.youtube.com/feeds/videos.xml?channel_id="
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


async def fetch_videos(channel_id):
    async with aiohttp.ClientSession() as web:
        async with web.get(FEED + channel_id, timeout=aiohttp.ClientTimeout(total=20)) as r:
            r.raise_for_status()
            root = ET.fromstring(await r.text())
    return [(e.findtext("yt:videoId", namespaces=NS),
             datetime.datetime.fromisoformat(e.findtext("a:published", namespaces=NS)))
            for e in root.findall("a:entry", NS)]


def feeds(gid):
    """This server's list of followed channels (converts the old one-channel format)."""
    all_feeds = settings.setdefault("youtube", {})
    if isinstance(all_feeds.get(gid), dict):
        all_feeds[gid] = [all_feeds[gid]]
    return all_feeds.setdefault(gid, [])


@command("administrator")
async def youtube(i: discord.Interaction, channel_id: str, name: str):
    """Add a YouTube channel to announce (ID starts with UC)"""
    if not re.fullmatch(r"UC[\w-]{22}", channel_id):
        return await reply(i, "That isn't a channel ID. It starts with UC and is 24 characters.")
    mine = feeds(str(i.guild.id))
    old = next((f for f in mine if f["channel"] == channel_id), None)
    if old:
        old["name"] = name
    else:
        mine.append({"channel": channel_id, "name": name, "posted": [],
                     "since": discord.utils.utcnow().isoformat()})
    save()
    await reply(i, "Following: " + ", ".join(f.get("name", f["channel"]) for f in mine))


@command("administrator")
async def youtube_remove(i: discord.Interaction, channel_id: str):
    """Stop announcing a YouTube channel"""
    mine = feeds(str(i.guild.id))
    keep = [f for f in mine if f["channel"] != channel_id]
    settings["youtube"][str(i.guild.id)] = keep
    save()
    await reply(i, "Removed." if len(keep) < len(mine) else "I wasn't following that one.")


@tasks.loop(minutes=5)
async def check_uploads():
    await bot.wait_until_ready()
    for gid in list(settings.get("youtube", {})):
        g = bot.get_guild(int(gid))
        channel = g and chosen(g, "uploads", "video-announcements")
        if not channel:
            continue
        for info in list(feeds(gid)):
            try:  # one broken feed must not stop the other
                since = datetime.datetime.fromisoformat(info["since"])
                for vid, when in reversed(await fetch_videos(info["channel"])):
                    if when > since and vid not in info["posted"]:
                        ping = ping_role(g)
                        who = info.get("name", "us")
                        await channel.send(f"{ping.mention if ping else ''} New video from {who}! https://youtu.be/{vid}")
                        info["posted"].append(vid)
                        save()
            except Exception as err:
                log.warning("Upload check failed: %s", err)


@command("administrator")
async def botavatar(i: discord.Interaction, image: discord.Attachment = None):
    """Change my picture in this server only (no image resets it)"""
    await i.response.defer(ephemeral=True)
    if image and not (image.content_type or "").startswith("image/"):
        return await i.followup.send("That file isn't an image.", ephemeral=True)
    await i.guild.me.edit(avatar=await image.read() if image else None)
    await i.followup.send("Picture updated for this server." if image else "Picture reset.", ephemeral=True)


# ---------- quiet room command ----------
@bot.tree.command(description="Make a quiet voice room and move into it")
@app_commands.guild_only()
async def quiet(i: discord.Interaction):
    g, user = i.guild, i.user
    if blocked(g, user):
        return await reply(i, "Someone has claimed me right now.")
    if not (user.id == settings["follow_id"] or user.guild_permissions.mute_members or is_staff(user)):
        return await reply(i, "Only staff can make a quiet room.")
    if not user.voice:
        return await reply(i, "Join a voice channel first.")
    if any(g.get_channel(r) for r in settings.get("quiet", [])):
        return await reply(i, "There's already a quiet room.")
    await i.response.defer(ephemeral=True)
    over = {g.default_role: discord.PermissionOverwrite(speak=False),
            g.me: discord.PermissionOverwrite(view_channel=True, connect=True, speak=True)}
    for r in g.roles:
        if r.permissions.mute_members or r.name in ("Owner", "Admin", "Staff") or r.id in conf(g.id).get("staff", []):
            over[r] = discord.PermissionOverwrite(speak=True)
    room = await g.create_voice_channel("quiet time", category=user.voice.channel.category, overwrites=over)
    settings.setdefault("quiet", []).append(room.id)
    save()
    try:
        await user.move_to(room)
    except discord.HTTPException:
        await clean_quiet(room)
        raise
    if not (settings["follow"] and user.id == settings["follow_id"]):
        await go(g, room)
    await i.followup.send(f"Moved you to {room.mention}", ephemeral=True)


# ---------- text to speech ----------
def voice_for(guild):
    """The /config choice, else the first installed Piper voice, else Windows."""
    installed = tts.voices()
    return conf(guild.id).get("voice") or (installed[0] if installed else "windows")


def is_quiet(channel):
    return channel.id in settings.get("quiet", [])


async def maybe_speak(m):
    """Speak for someone muted who types in the call's own chat."""
    c, voice, vc = conf(m.guild.id), getattr(m.author, "voice", None), m.guild.voice_client
    if not (c.get("auto") and voice and vc and voice.channel == m.channel == vc.channel):
        return
    if not (voice.self_mute or voice.mute or voice.self_deaf or voice.suppress):
        return
    if is_quiet(m.channel) and not (c.get("quiet_tts") or is_staff(m.author)):
        return
    text = tts.tidy(m.clean_content)
    if text:
        who = f"{m.author.display_name} says " if c.get("names", True) else ""
        await tts.speak(m.guild, who + text, voice_for(m.guild), conf(m.guild.id).get("volume", 50))


@bot.tree.command(description="Speak a message in your voice call")
@app_commands.guild_only()
@app_commands.checks.cooldown(1, 3)
async def say(i: discord.Interaction, text: app_commands.Range[str, 1, 200]):
    if not i.user.voice:
        return await reply(i, "Join a voice channel first.")
    room = i.user.voice.channel
    if is_quiet(room) and not (conf(i.guild.id).get("quiet_tts") or is_staff(i.user)):
        return await reply(i, "It's quiet time in here.")
    if i.guild.voice_client and i.guild.voice_client.channel != room:
        return await reply(i, "I'm busy in another call.")
    if not i.guild.voice_client and blocked(i.guild, i.user):
        return await reply(i, "Someone has claimed me right now.")
    await i.response.defer(ephemeral=True)
    await go(i.guild, room)
    who = f"{i.user.display_name} says " if conf(i.guild.id).get("names", True) else ""
    ok = await tts.speak(i.guild, who + text, voice_for(i.guild), conf(i.guild.id).get("volume", 50))
    await i.followup.send(f"Sent {ok} s of audio." if ok else "Couldn't say that right now.", ephemeral=True)


@command()
async def join(i: discord.Interaction):
    """Join your voice channel"""
    if blocked(i.guild, i.user):
        return await reply(i, "Someone has claimed me right now.")
    if not i.user.voice:
        return await reply(i, "Join a voice channel first.")
    if i.guild.voice_client and not is_staff(i.user):
        return await reply(i, "I'm already in a call.")
    await i.response.defer(ephemeral=True)
    await go(i.guild, i.user.voice.channel)
    await i.followup.send("Joined.", ephemeral=True)


@command("move_members")
async def leave(i: discord.Interaction):
    """Leave the voice channel"""
    if blocked(i.guild, i.user):
        return await reply(i, "Someone has claimed me right now.")
    await i.response.defer(ephemeral=True)
    await go(i.guild, None)
    await i.followup.send("Left.", ephemeral=True)


# ---------- role menu with a server's own roles ----------
RISKY = discord.Permissions(administrator=True, manage_guild=True, manage_roles=True, manage_channels=True,
                            manage_messages=True, manage_webhooks=True, kick_members=True, ban_members=True,
                            moderate_members=True, mention_everyone=True, move_members=True, mute_members=True)


def safe_roles(guild, ids):
    """Never let the menu hand out roles that carry staff powers."""
    return [r for x in ids if (r := guild.get_role(x)) and r.is_assignable() and not r.permissions.value & RISKY.value]


class CustomRoles(discord.ui.View):
    def __init__(self, roles=()):
        super().__init__(timeout=None)
        options = [discord.SelectOption(label=r.name[:100], value=str(r.id)) for r in roles]
        self.pick = discord.ui.Select(custom_id="roles:custom", placeholder="Choose your roles", min_values=0,
                                      max_values=len(options) or 1,
                                      options=options or [discord.SelectOption(label="-")])
        self.pick.callback = self.choose
        self.add_item(self.pick)

    async def choose(self, i):
        await i.response.defer(ephemeral=True)
        picked = i.data.get("values", [])
        menu = safe_roles(i.guild, conf(i.guild.id).get("menu", []))
        add = [r for r in menu if str(r.id) in picked]
        remove = [r for r in menu if r not in add and r in i.user.roles]
        if remove:
            await i.user.remove_roles(*remove)
        if add:
            await i.user.add_roles(*add)
        await i.followup.send("Roles updated.", ephemeral=True)


# ---------- /config ----------
ROLE_KEYS = {"staff": ("Staff roles", 10), "ping": ("Video ping role", 1), "menu": ("Role menu roles", 25)}
CHANNEL_KEYS = {"welcome": "Welcome channel", "uploads": "Upload alert channel", "modlog": "Mod log channel"}
TOGGLES = {"auto": ("Speak for muted typers", False), "names": ("Say who is talking", True),
           "quiet_tts": ("Let everyone use TTS in quiet rooms", False), "welcome_on": ("Welcome messages", True),
           "owner_lock": ("Nobody can override the bot owner's claim", False)}


def summary(g):
    c, lines = conf(g.id), ["**Settings**"]
    for key, (label, default) in TOGGLES.items():
        lines.append(f"{label}: {'on' if c.get(key, default) else 'off'}")
    for key, (label, _) in ROLE_KEYS.items():
        ids = c.get(key) or []
        ids = ids if isinstance(ids, list) else [ids]
        lines.append(f"{label}: {' '.join(f'<@&{x}>' for x in ids) or 'default'}")
    for key, label in CHANNEL_KEYS.items():
        lines.append(f"{label}: {f'<#{c[key]}>' if c.get(key) else 'default'}")
    lines.append(f"Voice: {voice_for(g)}")
    return "\n".join(lines)


class ConfigView(discord.ui.View):
    def __init__(self, key=None):
        super().__init__(timeout=600)
        labels = {**{k: v[0] for k, v in TOGGLES.items()}, **{k: v[0] for k, v in ROLE_KEYS.items()}, **CHANNEL_KEYS, "voice": "TTS voice"}
        menu = discord.ui.Select(placeholder="What do you want to change?",
                                 options=[discord.SelectOption(label=v, value=k) for k, v in labels.items()])

        async def picked(i):
            k = menu.values[0]
            if k == "owner_lock" and i.user.id != settings["follow_id"]:
                return await reply(i, "Only the bot owner can change that.")
            if k in TOGGLES:
                conf(i.guild.id)[k] = not conf(i.guild.id).get(k, TOGGLES[k][1])
                save()
                k = None
            await i.response.edit_message(content=summary(i.guild), view=ConfigView(k))

        menu.callback = picked
        self.add_item(menu)
        if key in ROLE_KEYS:
            picker = discord.ui.RoleSelect(placeholder=ROLE_KEYS[key][0], min_values=0, max_values=ROLE_KEYS[key][1])
        elif key in CHANNEL_KEYS:
            picker = discord.ui.ChannelSelect(placeholder=CHANNEL_KEYS[key], min_values=0,
                                              channel_types=[discord.ChannelType.text, discord.ChannelType.news])
        elif key == "voice":
            voice_menu = discord.ui.Select(placeholder="Pick a voice", options=[
                discord.SelectOption(label=v) for v in (tts.voices()[:24] + ["windows"])])

            async def set_voice(i):
                conf(i.guild.id)["voice"] = voice_menu.values[0]
                save()
                await i.response.edit_message(content=summary(i.guild), view=ConfigView())

            voice_menu.callback = set_voice
            self.add_item(voice_menu)
            return
        else:
            return

        async def chose(i):
            ids = [x.id for x in picker.values]
            if key == "ping" or key in CHANNEL_KEYS:
                ids = ids[0] if ids else 0
            conf(i.guild.id)[key] = ids
            save()
            await i.response.edit_message(content=summary(i.guild), view=ConfigView())

        picker.callback = chose
        self.add_item(picker)


@command("administrator")
async def config(i: discord.Interaction):
    """Change how the bot works in this server"""
    await i.response.send_message(summary(i.guild), view=ConfigView(), ephemeral=True)


@command("manage_guild")
async def volume(i: discord.Interaction, percent: app_commands.Range[int, 5, 100]):
    """Set how loud text-to-speech is"""
    conf(i.guild.id)["volume"] = percent
    save()
    await reply(i, f"TTS volume set to {percent}%.")


@bot.tree.command(description="Only you can move me (minutes optional)")
@app_commands.guild_only()
async def claim(i: discord.Interaction, minutes: app_commands.Range[int, 1, 1440] = None):
    if not (i.user.id == settings["follow_id"] or is_staff(i.user)):
        return await reply(i, "Only staff can claim me.")
    if blocked(i.guild, i.user):
        return await reply(i, "Someone else has claimed me.")
    if not i.user.voice:
        return await reply(i, "Join a voice channel first.")
    await i.response.defer(ephemeral=True)
    claims[i.guild.id] = {"user": i.user.id, "left": None,
                          "until": time.time() + minutes * 60 if minutes else None}
    await go(i.guild, i.user.voice.channel)
    how = f"for {minutes} minutes" if minutes else "until you've been out of voice for 5 minutes"
    await i.followup.send(f"I'm yours {how}.", ephemeral=True)


@bot.tree.command(description="Release the claim so others can move me")
@app_commands.guild_only()
async def unclaim(i: discord.Interaction):
    owner = claimer(i.guild.id)
    if owner and owner != i.user.id and owner == settings["follow_id"] and conf(i.guild.id).get("owner_lock"):
        return await reply(i, "The bot owner's claim can't be overridden here.")
    if owner and owner != i.user.id and not i.user.guild_permissions.administrator:
        return await reply(i, "Only the claimer or an admin can do that.")
    claims.pop(i.guild.id, None)
    await reply(i, "Released." if owner else "Nobody had claimed me.")


# ---------- mod log ----------
async def modlog(guild, text):
    if not terms.accepted(guild):
        return
    channel = chosen(guild, "modlog", "mod-logs")
    if channel:
        await channel.send(text[:2000], allowed_mentions=discord.AllowedMentions.none())


@bot.event
async def on_message_delete(m):
    if m.guild and not m.author.bot:
        await modlog(m.guild, f"Deleted in {m.channel.mention}, by {m.author.mention}: {m.content or '(no text)'}")


@bot.event
async def on_member_remove(member):
    await modlog(member.guild, f"Left: {member.mention} ({member.name})")


@bot.event
async def on_member_update(before, after):
    if before.timed_out_until != after.timed_out_until and after.is_timed_out():
        when = discord.utils.format_dt(after.timed_out_until)
        await modlog(after.guild, f"Timed out: {after.mention} until {when}")


# ---------- help and credit ----------
@command("administrator")
async def setuphelp(i: discord.Interaction):
    """How to set this bot up"""
    steps = ["Put the bot's role above any role it should give out.",
             "Turn on Community in Server Settings.",
             "`/setup` builds channels on an empty server.",
             "`/rules` posts the rules (basic, detailed or strict).",
             "The **server owner** runs `/terms` in the rules channel. Everything else stays locked until then.",
             "`/config` picks your roles, channels and voice.",
             "`/community` adds AutoMod and the welcome screen.",
             "`/ticketpanel` and `/rolepanel` post the buttons and menus.",
             "`/youtube` turns on upload alerts."]
    text = "\n".join(f"{n}. {s}" for n, s in enumerate(steps, 1))
    await i.response.send_message(embed=discord.Embed(title="Setup guide", description=text), ephemeral=True)


@command()
async def kite(i: discord.Interaction):
    """A little something"""
    await reply(i, f"{credit.line()}\nVersion {VERSION}")

@command()
async def version(i: discord.Interaction):
    """Which version of KiteBot is running"""
    await reply(i, report())


@command()
async def form(i: discord.Interaction):
    """Report a problem or suggest an idea"""
    await reply(i, "Found a problem or have an idea? Never paste your bot token.\nhttps://docs.google.com/forms/d/e/1FAIpQLSd--Er5KSrRf58ukyvGAEk3ssf1GVZZSw39lHwfLqCpnXnSPw/viewform")


import terms  # noqa: E402  (needs everything above)
