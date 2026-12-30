# KiteBot (c) 2026 KiteGaming_Dev. All rights reserved.
__version__ = "1.0"
import asyncio, json, os, re, subprocess, sys, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import discord
from logsetup import log as logger
from version import VERSION
from bot import bot, build, get_token, PRESETS
import extras

loop = asyncio.new_event_loop()
BG, PANEL, FG, ACCENT = "#111214", "#1e1f22", "#f2f3f5", "#5865f2"


def clean(text):  # colour emoji can crash Tk on Linux
    return re.sub("[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", str(text))


root = tk.Tk()
root.title(f"KiteBot Control Panel v{VERSION} - by KiteGaming_Dev")
root.report_callback_exception = lambda *exc: logger.error("Panel error", exc_info=exc)
if "--minimized" in sys.argv:
    root.after(300, root.iconify)
root.geometry("980x640")
root.configure(bg=BG)
st = ttk.Style()
st.theme_use("clam")
st.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, font=("Segoe UI", 10),
             bordercolor=BG, lightcolor=BG, darkcolor=BG, troughcolor=PANEL)
st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=28, borderwidth=0)
st.map("Treeview", background=[("selected", ACCENT)])
st.configure("TButton", background=ACCENT, foreground="white", padding=(12, 7), borderwidth=0)
st.map("TButton", background=[("active", "#4752c4")])
st.configure("TNotebook", borderwidth=0)
st.configure("TNotebook.Tab", background=PANEL, padding=(18, 9), borderwidth=0)
st.map("TNotebook.Tab", background=[("selected", ACCENT)])
st.map("TCombobox", fieldbackground=[("readonly", PANEL)])
st.configure("TEntry", insertcolor=FG, padding=5)
head = tk.Frame(root, bg=ACCENT)
head.pack(fill="x")
tk.Label(head, text="KiteBot", bg=ACCENT, fg="white", font=("Segoe UI", 20, "bold")).pack(side="left", padx=14, pady=10)

status = tk.StringVar(value="Connecting...")
tk.Label(head, textvariable=status, bg=ACCENT, fg="white", font=("Segoe UI", 10)).pack(side="right", padx=14)
logbox = tk.Text(root, height=6, bg=PANEL, fg=FG, borderwidth=0)
logbox.pack(side="bottom", fill="x", padx=8, pady=8)
left = ttk.Frame(root)
left.pack(side="left", fill="y", padx=8)
ttk.Label(left, text="Servers").pack(anchor="w")
servers = ttk.Treeview(left, show="tree", selectmode="browse")
servers.pack(fill="y", expand=True)
tabs = ttk.Notebook(root)
tabs.pack(side="left", fill="both", expand=True, padx=(0, 8))


def log(msg):
    logger.info("%s", msg)
    logbox.insert("end", f"{time.strftime('%H:%M')}  {clean(msg)}\n")
    logbox.see("end")


def run(coro, label):
    future = asyncio.run_coroutine_threadsafe(coro, loop)

    def check():
        if not future.done():
            return root.after(200, check)
        err = future.exception()
        log(f"FAILED {label}: {err}" if err else f"{label}: done")
        show()

    log(f"{label}...")
    check()


def guild():
    sel = servers.selection()
    g = bot.get_guild(int(sel[0])) if sel else None
    if not g:
        log("Pick a server on the left first")
    return g


def tab(name):
    f = ttk.Frame(tabs, padding=8)
    tabs.add(f, text=name)
    bar = ttk.Frame(f)
    bar.pack(side="bottom", fill="x", pady=(8, 0))
    return f, bar


def button(bar, text, command):
    ttk.Button(bar, text=text, command=command).pack(side="left", padx=(0, 6))


def tree(parent):
    t = ttk.Treeview(parent, show="tree")
    t.pack(fill="both", expand=True)
    return t


# Overview
over, obar = tab("Overview")
info = ttk.Label(over, font=("Segoe UI", 16, "bold"))
info.pack(anchor="w", pady=(0, 8))
grid = ttk.Frame(over)
grid.pack(fill="x")
cards = {}
for n, key in enumerate(["Members", "Text channels", "Voice channels", "Roles", "Boosts", "Created"]):
    box = tk.Frame(grid, bg=PANEL, padx=16, pady=14)
    box.grid(row=n // 3, column=n % 3, padx=5, pady=5, sticky="nsew")
    grid.columnconfigure(n % 3, weight=1)
    cards[key] = tk.Label(box, text="-", bg=PANEL, fg=FG, font=("Segoe UI", 18, "bold"))
    cards[key].pack(anchor="w")
    tk.Label(box, text=key, bg=PANEL, fg="#949ba4").pack(anchor="w")

# Channels
chan, cbar = tab("Channels")
ctree = tree(chan)
form = ttk.Frame(chan)
form.pack(fill="x", pady=(8, 0))
cname = ttk.Entry(form)
cname.pack(side="left", fill="x", expand=True)
ctype = ttk.Combobox(form, state="readonly", width=13,
                     values=["text", "voice", "announcement", "forum", "stage", "category"])
ctype.set("text")
ctype.pack(side="left", padx=6)


def selected_channel():
    g, sel = guild(), ctree.selection()
    return g.get_channel(int(sel[0])) if g and sel else None


def add_channel():
    g, name, kind, target = guild(), cname.get().strip(), ctype.get(), selected_channel()
    if not g or not name:
        return
    cat = target if isinstance(target, discord.CategoryChannel) else getattr(target, "category", None)
    if kind == "category":
        coro = g.create_category(name)
    elif kind == "voice":
        coro = g.create_voice_channel(name, category=cat)
    elif kind == "forum":
        coro = g.create_forum(name, category=cat)
    elif kind == "stage":
        coro = g.create_stage_channel(name, category=cat)
    else:
        coro = g.create_text_channel(name, category=cat, news=kind == "announcement")
    run(coro, f"Add {kind} {name}")


def rename_channel():
    c = selected_channel()
    name = c and simpledialog.askstring("Rename", "New name:", parent=root)
    if name:
        run(c.edit(name=name), f"Rename {c.name}")


def delete_channel():
    c = selected_channel()
    if c and messagebox.askyesno("Delete", f"Delete {clean(c.name)}? Its messages are lost for good."):
        run(c.delete(), f"Delete {c.name}")


def send_message():
    c = selected_channel()
    if not isinstance(c, discord.TextChannel):
        return log("Pick a text channel first")
    msg = simpledialog.askstring("Send", f"Message for #{clean(c.name)}:", parent=root)
    if msg:
        run(c.send(msg), f"Message to {c.name}")


button(form, "Add", add_channel)
for text, cmd in [("Rename", rename_channel), ("Delete", delete_channel), ("Send message", send_message)]:
    button(cbar, text, cmd)

# Roles
rolef, rbar = tab("Roles")
rtree = tree(rolef)


def add_role():
    g = guild()
    name = g and simpledialog.askstring("Role", "Role name:", parent=root)
    if name:
        run(g.create_role(name=name), f"Add role {name}")


def delete_role():
    g, sel = guild(), rtree.selection()
    r = g.get_role(int(sel[0])) if g and sel else None
    if r and messagebox.askyesno("Delete", f"Delete role {clean(r.name)}?"):
        run(r.delete(), f"Delete role {r.name}")


button(rbar, "Add role", add_role)
button(rbar, "Delete role", delete_role)

# Presets
pre, pbar = tab("Presets")
choice = ttk.Combobox(pre, state="readonly")
choice.pack(fill="x", pady=(0, 6))
ptree = tree(pre)


def load():
    return json.loads((PRESETS / f"{choice.get()}.json").read_text(encoding="utf-8"))


def check_preset(event=None):
    choice["values"] = sorted(p.stem for p in PRESETS.glob("*.json"))
    ptree.delete(*ptree.get_children())
    g = bot.get_guild(int(servers.selection()[0])) if servers.selection() else None
    if not choice.get():
        return
    data = load()
    for i, cat in enumerate(data["categories"]):
        ptree.insert("", "end", str(i), text=clean(cat["name"]), open=True)
        real = g and discord.utils.get(g.categories, name=cat["name"])
        for j, c in enumerate(cat["channels"]):
            name = data["style"].format(emoji=c["emoji"], name=c["name"])
            have = real and discord.utils.get(real.channels, name=name)
            ptree.insert(str(i), "end", f"{i}:{j}", text=f"{c['name']}   [{'exists' if have else 'MISSING'}]")


def add_selected():
    g, sel = guild(), ptree.selection()
    if not g or not sel:
        return
    data = load()
    cats = []
    for i, cat in enumerate(data["categories"]):
        wanted = [c for j, c in enumerate(cat["channels"]) if str(i) in sel or f"{i}:{j}" in sel]
        if wanted:
            cats.append({**cat, "channels": wanted})
    staff = [r for r in data["roles"] if r.get("staff")]
    run(build(g, {**data, "roles": staff, "categories": cats}), "Add selected channels")


def build_all():
    g = guild()
    if g and choice.get() and messagebox.askyesno("Build", f"Build all of '{choice.get()}' in {clean(g.name)}?"):
        run(build(g, load()), "Build preset")


async def wipe_build(g, data):
    stuck, gone = [], set()
    for c in list(g.channels):
        try:
            await c.delete()
            gone.add(c.id)
        except discord.HTTPException:  # Community rules/updates channels
            stuck.append(c)
    for _ in range(30):  # wait for Discord to confirm the deletions
        if not any(g.get_channel(x) for x in gone):
            break
        await asyncio.sleep(0.5)
    await build(g, {**data, "roles": []})
    if stuck:
        new = [c for c in g.text_channels if c.category and c not in stuck]
        rules = next((c for c in new if c.name.endswith("rules")), None)
        updates = next((c for c in new if c.name.endswith("staff-chat")), None)
        if rules and updates:
            await g.edit(rules_channel=rules, public_updates_channel=updates, system_channel=None)
        for c in stuck:
            try:
                await c.delete()
            except discord.HTTPException as e:
                root.after(0, log, f"Could not delete {c.name}: {e}")


def wipe():
    g = guild()
    if not g or not choice.get():
        return
    typed = simpledialog.askstring(
        "WIPE SERVER", f"This deletes EVERY channel and message in {clean(g.name)}, then builds "
        f"'{choice.get()}' without roles.\nThere is no undo. Type the server name to continue:", parent=root)
    if typed is None:
        return
    if typed.strip() != clean(g.name).strip():
        return log("Name did not match, nothing deleted")
    run(wipe_build(g, load()), "Wipe and build")


button(pbar, "Wipe and build (no roles)", wipe)
choice.bind("<<ComboboxSelected>>", check_preset)
button(pbar, "Add selected", add_selected)
button(pbar, "Build everything", build_all)
button(pbar, "Re-check", check_preset)


# Server tools
def save_preset():
    g = guild()
    name = g and simpledialog.askstring("Save", "Preset name:", parent=root)
    name = re.sub(r"[^\w-]", "", name or "")
    if not name:
        return
    if (PRESETS / f"{name}.json").exists() and not messagebox.askyesno("Replace", f"Replace {name}?"):
        return
    roles = [{"name": r.name, "color": str(r.colour), "hoist": r.hoist}
             for r in reversed(g.roles) if not r.managed and not r.is_default()]
    cats = []
    for cat in g.categories:
        chans = []
        for c in cat.channels:
            item = {"name": c.name, "emoji": ""}
            if isinstance(c, discord.VoiceChannel):
                item["type"] = "voice"
            elif isinstance(c, discord.TextChannel):
                if c.is_news():
                    item["type"] = "news"
                if c.overwrites_for(g.default_role).send_messages is False:
                    item["readonly"] = True
            else:
                continue
            chans.append(item)
        private = cat.overwrites_for(g.default_role).view_channel is False
        cats.append({"name": cat.name, "private": private, "channels": chans})
    data = {"style": "{name}", "roles": roles, "categories": cats}
    (PRESETS / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"Saved preset {name}")
    check_preset()


async def make_invite(g):
    channel = next(c for c in g.text_channels if c.permissions_for(g.me).create_instant_invite)
    url = (await channel.create_invite(max_age=86400)).url
    root.after(0, lambda: (root.clipboard_clear(), root.clipboard_append(url), log(f"Copied {url}")))


def invite():
    g = guild()
    if g:
        run(make_invite(g), "Create 24h invite")


def leave():
    g = guild()
    if g and simpledialog.askstring("Leave", "Type LEAVE to remove the bot:", parent=root) == "LEAVE":
        run(g.leave(), f"Leave {g.name}")


def copy_bot_link():
    if bot.application_id:
        url = discord.utils.oauth_url(bot.application_id, permissions=discord.Permissions(administrator=True),
                                      scopes=("bot", "applications.commands"))
        root.clipboard_clear()
        root.clipboard_append(url)
        log("Bot invite link copied")


button(obar, "Invite to server", invite)
button(obar, "Save as preset", save_preset)
button(obar, "Copy bot link", copy_bot_link)
button(obar, "Leave server", leave)


voice, vbar = tab("Voice")
ttk.Label(voice, text="Your Discord user ID").pack(anchor="w")
uid = ttk.Entry(voice)
uid.insert(0, str(extras.settings["follow_id"] or ""))
uid.pack(fill="x", pady=6)
follow = tk.BooleanVar(value=extras.settings["follow"])
ttk.Checkbutton(voice, text="Follow me into voice channels", variable=follow).pack(anchor="w")
vstate = ttk.Label(voice, font=("Segoe UI", 13))
vstate.pack(anchor="w", pady=14)


def apply_follow():
    text = uid.get().strip()
    if follow.get() and not text.isdigit():
        return log("Enter your user ID (numbers only)")
    extras.settings.update(follow_id=int(text) if text.isdigit() else 0, follow=follow.get())
    extras.save()
    if bot.is_ready():
        run(extras.sync_follow(), "Update voice follow")


def stop_follow():
    follow.set(False)
    apply_follow()


button(vbar, "Save and apply", apply_follow)
button(vbar, "Leave voice", stop_follow)

cmds, _ = tab("Commands")
ctable = tree(cmds)
for c in sorted(bot.tree.get_commands(), key=lambda c: c.name):
    ctable.insert("", "end", text=f"/{c.name}   -   {c.description}")


def export_settings():
    path = filedialog.asksaveasfilename(parent=root, defaultextension=".json",
                                        initialfile="kitebot_settings.json", filetypes=[("Settings", "*.json")])
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(extras.settings, f, indent=1)
        log(f"Exported settings to {path}")


def import_settings():
    path = filedialog.askopenfilename(parent=root, filetypes=[("Settings", "*.json")])
    if not path:
        return
    try:
        with open(path, encoding="utf-8-sig") as f:
            new = json.load(f)
        feeds = {}
        for gid, items in new.get("youtube", {}).items():
            items = [items] if isinstance(items, dict) else items
            feeds[gid] = {i["channel"]: i for i in items}
        guilds = {gid: dict(values) for gid, values in new.get("guilds", {}).items()}
    except Exception as e:
        return log(f"Import failed, nothing changed: {e}")
    for gid, items in feeds.items():  # merge, so channels you already have stay
        merged = {i["channel"]: i for i in extras.feeds(gid)}
        for key, item in items.items():
            old = merged.get(key, {})
            merged[key] = {**item, "posted": list({*old.get("posted", []), *item.get("posted", [])})}
        extras.settings["youtube"][gid] = list(merged.values())
    for gid, values in guilds.items():
        extras.conf(gid).update(values)
    if new.get("follow_id"):
        extras.settings["follow_id"] = new["follow_id"]
        uid.delete(0, "end")
        uid.insert(0, str(new["follow_id"]))
    extras.save()
    log("Imported settings")


for text, cmd in [("Import settings", import_settings), ("Export settings", export_settings)]:
    ttk.Button(head, text=text, command=cmd).pack(side="right", padx=4)


# ---------- restart when code files change ----------
FOLDER = Path(__file__).resolve().parent


def snapshot():
    return {p.name: p.stat().st_mtime for p in FOLDER.glob("*.py")}


started = seen = snapshot()


def restart():
    for p in FOLDER.glob("*.py"):  # don't restart into a broken file
        try:
            compile(p.read_bytes(), p.name, "exec")
        except (SyntaxError, ValueError) as e:
            return messagebox.showerror("Can't restart", f"{p.name} has an error:\n{e}")

    async def shut_down():
        await bot.close()

    try:
        asyncio.run_coroutine_threadsafe(shut_down(), loop).result(timeout=10)
    except Exception:
        pass
    subprocess.Popen([sys.executable, str(FOLDER / "app.py")], cwd=FOLDER,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    root.destroy()


def watch_files():
    global started, seen
    now = snapshot()
    if now != started and now == seen:  # changed, and finished copying
        started = now
        if messagebox.askyesno("Files changed", "Bot files were updated. Restart now?"):
            return restart()
    seen = now
    root.after(2000, watch_files)


ttk.Button(head, text="Restart", command=restart).pack(side="right", padx=4)
root.after(2000, watch_files)


STARTUP = Path(os.getenv("APPDATA", str(FOLDER))) / "Microsoft/Windows/Start Menu/Programs/Startup/KiteBot.bat"
autostart = tk.BooleanVar(value=STARTUP.exists())


def toggle_autostart():
    try:
        if autostart.get():
            python = Path(sys.executable).with_name("pythonw.exe")
            STARTUP.write_text(f'@start "" "{python}" "{FOLDER / "app.py"}" --minimized\n', encoding="mbcs")
        else:
            STARTUP.unlink(missing_ok=True)
        log("Start with Windows " + ("on" if autostart.get() else "off"))
    except (OSError, LookupError) as e:
        log(f"Could not change startup: {e}")


ttk.Checkbutton(over, text="Start with Windows (minimized)", variable=autostart,
                command=toggle_autostart).pack(anchor="w", pady=12)


def show(event=None):
    g = bot.get_guild(int(servers.selection()[0])) if servers.selection() else None
    ctree.delete(*ctree.get_children())
    rtree.delete(*rtree.get_children())
    info["text"] = clean(g.name) if g else "Pick a server on the left"
    for card in cards.values():
        card["text"] = "-"
    if g:
        values = [g.member_count, len(g.text_channels), len(g.voice_channels), len(g.roles) - 1,
                  g.premium_subscription_count, f"{g.created_at:%d %b %Y}"]
        for card, value in zip(cards.values(), values):
            card["text"] = value
        for cat, chans in g.by_category():
            parent = ""
            if cat:
                parent = ctree.insert("", "end", str(cat.id), text=clean(cat.name), open=True)
            for c in chans:
                ctree.insert(parent, "end", str(c.id), text=f"{clean(c.name)}   ({c.type.name})")
        for r in reversed(g.roles[1:]):
            rtree.insert("", "end", str(r.id), text=f"{clean(r.name)}   ({len(r.members)} cached)" if bot.intents.members else clean(r.name))
    check_preset()


def refresh_servers():
    if bot.is_ready():
        status.set(f"Online as {bot.user} in {len(bot.guilds)} server(s)")
        where = [f"{v.channel.name} ({v.guild.name})" for v in bot.voice_clients]
        vstate["text"] = "In: " + clean(", ".join(where)) if where else "Not in a voice channel"
        ids = [str(g.id) for g in bot.guilds]
        if list(servers.get_children()) != ids:
            servers.delete(*servers.get_children())
            for g in bot.guilds:
                servers.insert("", "end", str(g.id), text=clean(g.name))
            show()
    root.after(3000, refresh_servers)


@bot.event
async def on_ready():
    for g in bot.guilds:
        await bot.add_commands(g)
    await extras.sync_follow()


def start_bot():
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(bot.start(get_token()))
    except Exception as e:
        root.after(0, lambda msg=str(e): (status.set("Offline"), log(f"Bot failed: {msg}")))


servers.bind("<<TreeviewSelect>>", show)
choice["values"] = sorted(p.stem for p in PRESETS.glob("*.json"))
choice.set("creator")
button(cbar, "Refresh", show)
threading.Thread(target=start_bot, daemon=True).start()
root.after(1000, refresh_servers)
root.mainloop()
