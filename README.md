# KiteBot

A Discord bot that builds a whole server from a preset, talks in voice calls, and comes with a desktop control panel. Made by **KiteGaming_Dev**. Built for Windows.

- YouTube: https://www.youtube.com/@KiteGamingDev
- Discord: https://discord.gg/RqveH7qJ3M

## What it does

- Builds categories, channels, roles and permissions from a preset
- Control panel to manage servers, channels, roles and presets
- Free text-to-speech (Windows voices or Piper), no subscription
- Follows you into voice, quiet rooms, and claiming the bot
- Tickets, role menus, welcome messages, mod log and YouTube upload alerts

## Important

KiteBot asks for **Administrator**, so only run code you trust and keep your token private. The server owner must run `/terms` and accept the [privacy policy](PRIVACY.md) to unlock the bot.

## Setup

Everyone runs their **own** bot with their own token.

1. Install Python 3 from https://www.python.org/downloads/ and tick **Add python.exe to PATH**.
2. Download this project (**Code > Download ZIP**) and use **Extract All**.
3. At https://discord.com/developers/applications create a **New Application**.
4. On the **Bot** page, turn on **Server Members Intent** and **Message Content Intent**, then save. Copy the token (use **Reset Token** if you can't see it).
5. On **OAuth2 > URL Generator**, tick `bot` and `applications.commands`, then **Administrator**. Open the link at the bottom and add the bot to your server.
6. Double-click `setup.bat` and paste your token when asked.
7. Optional, for natural voices: double-click `voices.bat`, then restart the bot.

After the first time, run `py app.py`. The bot is only online while it is running.

**Never share or upload `token.txt`.** Anyone who has it controls your bot.

## First steps in Discord

1. **Server Settings > Enable Community** (needed for announcement, forum and stage channels).
2. On an empty server, run `/setup`, then give yourself the Owner role.
3. Run `/rules` in your rules channel and pick a level.
4. **The server owner runs `/terms`** in the rules channel and accepts the privacy policy. Until then only `/setup`, `/rules`, `/terms` and `/setuphelp` work.
5. `/config` to pick your roles, channels and voice.
6. `/community`, `/ticketpanel`, `/rolepanel` and `/youtube` as needed.

## Rules

`/rules` posts **basic**, **detailed** or **strict** rules, and updates the ones it posted before.

Server owners use `/terms`; administrators use `/rules`.

## Commands

| Who | Commands |
|---|---|
| Everyone | `/say` `/join` `/ping` `/serverinfo` `/avatar` `/roll` `/coinflip` `/version` `/unclaim` (your own claim) |
| Staff | `/quiet` `/claim` |
| Manage Messages | `/purge` `/poll` |
| Moderate Members | `/timeout` |
| Manage Channels | `/slowmode` `/lock` `/unlock` |
| Move Members | `/leave` |
| Manage Server | `/announce` `/volume` |
| Administrator | `/setup` `/config` `/community` `/rolepanel` `/ticketpanel` `/youtube` `/youtube_remove` `/botavatar` `/setuphelp` |

## Presets

Presets are JSON files in the `presets` folder. `creator.json` is the default and is written for KiteGaming_Dev, so edit the names and welcome message. `friend.json` is a plain version with no roles. You can also use **Save as preset** in the control panel.

**Wipe and build** deletes every channel and message in the server. There is no undo.

## Your settings

Settings are saved in `config.json`. Use **Export settings** and **Import settings** in the control panel to move them. To update the bot, replace the code files and keep `token.txt`, `config.json` and `voices`. Back up presets you have edited.

## Troubleshooting

**The window closes or says Python is not found.** Install Python with **Add python.exe to PATH** ticked, then run `setup.bat` again.

**It says the token is missing or login failed.** Check the file is not secretly named `token.txt.txt` (File Explorer > View > File name extensions). If the token is wrong, reset it in the developer portal and paste the new one into `token.txt`.

**It says privileged intents are required.** Turn on both intents from step 4.

**Slash commands do not show up.** Keep the bot running and press **Ctrl+R** in Discord. Check it was invited with `applications.commands`.

**Missing permissions, or roles cannot be given.** Drag the bot's role above the roles it manages in **Server Settings > Roles**. Role menus never give out roles with staff powers.

**Announcement or forum channels fail.** Turn on Community.

**The bot is silent.** It must be in your call (`/join`). Right-click it and check **User Volume**, then check `/volume`. Try the `windows` voice in `/config`.

**Muted people are not read out.** Turn on **Speak for muted typers** in `/config`. They must type in that voice channel's own chat.

**voices.bat fails.** Check your internet connection and that Python installed correctly, then run it again.

**The bot will not move.** Someone may have claimed it. The claimer or an admin can use `/unclaim`.

**Voice follow does nothing.** In Discord turn on **Settings > Advanced > Developer Mode**, right-click yourself, **Copy User ID**, paste it in the **Voice** tab and save.

**No upload alerts.** Use the channel ID that starts with `UC`, not the @handle. Only videos posted after you add the channel are announced, the bot checks every 5 minutes, and it needs a channel ending in `video-announcements` or one chosen in `/config`.

**Everything happens twice.** Two copies of the bot are running. Close one (check Task Manager for `pythonw.exe` if you use Start with Windows).

**Deleted messages are missing from the mod log.** It only sees messages sent since the bot started.

Still stuck? Check `kitebot.log` in the bot folder for the error, then use the [feedback form](https://docs.google.com/forms/d/e/1FAIpQLSd--Er5KSrRf58ukyvGAEk3ssf1GVZZSw39lHwfLqCpnXnSPw/viewform) or ask in the Discord.

## Report a problem or suggest something

Use the [KiteBot feedback form](https://docs.google.com/forms/d/e/1FAIpQLSd--Er5KSrRf58ukyvGAEk3ssf1GVZZSw39lHwfLqCpnXnSPw/viewform). You can also type `/form` in Discord. Include your version from `/version`. **Never paste your bot token.**

## License

Free to use and change. Share it only with credit and an unedited `credit.py`. No selling or paid setups. See [LICENSE](LICENSE).
