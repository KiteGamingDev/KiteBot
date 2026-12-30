# Test checklist
Use a test server and a second account.

- [ ] Commands are locked before `/terms`; `/setup` and `/rules` still work
- [ ] Only the server owner can accept `/terms`
- [ ] `/rules` posts, then updates instead of posting twice
- [ ] A new member gets a welcome message
- [ ] A ticket opens, the second account sees only its own, and it closes
- [ ] A deleted message, a leave and a timeout show in `mod-logs`
- [ ] `/rolepanel` gives and removes roles
- [ ] `/say` is heard; muted typing is read out when turned on
- [ ] `/quiet` mutes members and the room deletes when empty
- [ ] `/claim` stops the second account moving the bot
- [ ] The Restart button and Start with Windows work
- [ ] `kitebot.log` exists and does not contain your token
