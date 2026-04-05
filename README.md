# CC Discord Bot

A feature-rich Discord bot with corporate role-based permissions, economy, gambling, leveling, moderation, and interactive UI. Built with discord.py and PostgreSQL (Supabase).

## Features

| Category | Features |
|----------|----------|
| 🛡️ **Moderation** | Kick, ban, mute, timeout, warn, purge, lock channels, activity logging |
| 💰 **Economy** | Balance, daily, work, deposit, withdraw, transfer, leaderboard, view members |
| 🎰 **Gambling** | Coinflip, dice, slots, RPS - PvE and PvP modes with interactive buttons |
| ⭐ **Leveling** | XP system, ranks, milestone rewards (auto coins at levels 10/20/30/40/50+) |
| 🎫 **Tickets** | Support ticket system with automatic channel creation |
| 🎁 **Giveaways** | Timed giveaways with reaction entry |
| 🎭 **Role Menus** | Interactive dropdown role selection + reaction roles |
| 🎤 **Dynamic Voice** | Join-to-create temporary voice channels |
| 🤗 **Social** | Hug, slap, pat, poke, high-five (public results) |
| 🎮 **Fun** | 8ball, dice, coin flip, mock text, reverse, rate |
| ℹ️ **Info** | Server, user, bot, role information |
| ⏰ **Reminders** | Set reminders for yourself or others (staff) |

---

## Quick Start

### Prerequisites

- Python 3.11+ 
- Discord Bot Token with **Server Members Intent** and **Message Content Intent** enabled
- PostgreSQL database (Supabase recommended)

### Installation

```bash
# Clone repository
git clone <repo>
cd cc-discord-bot

# Create virtual environment
python -m venv .venv

# Activate (Windows PowerShell)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
.venv\Scripts\Activate

# Install dependencies
pip install uv
uv pip install -e .

# Configure environment
cp .env.example .env
# Edit .env with your tokens

# Run
python src/bot.py
```

### Docker Setup

```bash
# Configure
cp .env.example .env
# Edit .env with your DISCORD_TOKEN and DATABASE_URL

# Build and run
docker compose up -d

# View logs
docker compose logs -f

# Stop
docker compose down
```

---

## Configuration

### Environment Variables (.env)

```env
DISCORD_TOKEN=your_bot_token_here
DATABASE_URL=postgresql://user:password@host:port/database
```

**Note:** Guild ID is now read from `src/data/guild_config.jsonc` instead of `.env`

**Supabase Connection:**
- Use the **Connection Pooler URL** (port 6543) instead of Direct Connection
- Direct connection (`db.xxx.supabase.co`) may be IPv6-only in some regions
- Pooler URL: `postgresql://postgres.xxx:password@aws-region.pooler.supabase.com:6543/postgres`

**Important:** If your password contains special characters (@, #, etc.), URL-encode them:
- `@` → `%40`
- `#` → `%23`
- `%` → `%25`

### Database Setup

Run `src/data/schema.sql` in your Supabase SQL Editor to create tables:

```sql
-- JSONB-based schema for flexibility
CREATE TABLE user_data (
    guild_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    data JSONB DEFAULT '{}'::jsonb,
    PRIMARY KEY (guild_id, user_id)
);
-- ... more tables in schema.sql
```

### Guild Configuration

Edit `src/data/guild_config.jsonc` to configure:
- Role IDs (CEO, CFO, CHRO, etc.)
- Channel IDs (logs, tickets, join VC, etc.)
- Permission groups (admin, finance, operations, etc.)
- Self-assignable roles for role menus

### Discord Developer Portal

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create Application → Bot → Add Bot
3. Enable **Privileged Gateway Intents**:
   - ✅ Server Members Intent
   - ✅ Message Content Intent
4. Copy Bot Token → paste in `.env`
5. Invite bot with Administrator permission (or specific permissions)

**Discord Command Limits:**
- 100 slash commands per guild (server-specific)
- 100 slash commands globally (across all servers)
- Commands are cleared and re-registered on bot restart to avoid redundancy

---

## Permission System

Commands use **role-based permissions** configured in `guild_config.jsonc`. The bot checks your Discord roles, not Discord permissions.

### Permission Groups

| Group | Roles | Commands |
|-------|-------|----------|
| **admin** | CEO | Full access, ban, unban, reset, config |
| **hr_moderation** | CEO, CHRO | Mute, kick, warn, timeout |
| **finance** | CEO, CFO | Give/take coins, view full member balance |
| **operations** | CEO, COO | Lock, purge, giveaways, remind others |
| **tech** | CEO, CTO | Config, reload, bot info |

To add roles to a permission group, edit `guild_config.jsonc` → `permissions` section.

---

## Commands

### 💰 `/economy`

Interactive dropdown menu with the following actions:

| Action | Description | Public Notification |
|--------|-------------|---------------------|
| **balance** | Check your wallet/bank with 2 buttons: Show All (public) / Show Public (bank hidden) | - |
| **daily** | Claim daily reward (24h cooldown) | ✅ "X claimed their daily 🪙 Y" |
| **work** | Work as random job for coins (1h cooldown) | ✅ "X worked as Y and earned 🪙 Z" |
| **deposit** | Move coins from wallet to bank | - |
| **withdraw** | Move coins from bank to wallet | - |
| **transfer** | Send coins to another user | ✅ Public transfer message |
| **leaderboard** | View top 10 richest members | Public |
| **view member** | View any member's profile (bank hidden for normal users) | - |
| **give** (staff) | Add coins to a user | Finance permission |
| **take** (staff) | Remove coins from a user | Finance permission |

**Balance Viewing:**
- **Own balance:** Private with 2 buttons (Show All publicly / Show Public with bank hidden)
- **Others (normal user):** Auto public, bank/total shown as "???"
- **Others (with finance permission):** Private with 2 buttons (Show All publicly / Show Public with bank hidden)

### 🎰 `/gamble`

Interactive gambling with PvE and PvP modes:

**PvE Mode (vs Bot):**
- 🪙 **Coinflip** - Heads/Tails (2x multiplier)
- 🎲 **Dice** - Roll higher than bot (2x multiplier)
- 🎰 **Slots** - Match symbols (up to 10x multiplier)
- ✊ **RPS** - Rock Paper Scissors (2x multiplier)

**PvP Mode (vs Player):**
- Challenge another player with bet amount
- Target gets Accept/Reject buttons
- Winner takes the bet from loser
- Results shown publicly

**UI:** All games use interactive buttons and dropdowns. Only final results are public; selection is private.

### 📊 `/level`

XP and ranking system with milestone rewards:

| Action | Description |
|--------|-------------|
| **rank** | View your level, XP, and progress |
| **leaderboard** | Top users by XP |
| **rewards** | View configured level rewards |
| **setreward** (staff) | Configure level-based rewards |

**How XP Works:**
- Gain 15-25 XP per message
- 60 second cooldown between XP gains
- Auto coin rewards at levels 10, 20, 30, 40, 50+ (level × 100 coins)

### 🛡️ `/moderation`

Staff-only moderation commands:

| Action | Description | Permission | Logged |
|--------|-------------|------------|--------|
| **kick** | Kick a member | hr_moderation | ✅ |
| **ban** | Ban a member | admin | ✅ |
| **unban** | Unban by user ID | admin | ✅ |
| **mute** | Mute with role | hr_moderation | ✅ |
| **unmute** | Remove mute | hr_moderation | ✅ |
| **timeout** | Discord timeout | hr_moderation | ✅ |
| **warn** | Warn a member | hr_moderation | ✅ |
| **warnings** | View member warnings | hr_moderation | - |
| **purge** | Delete messages (1-100) | operations | ✅ |
| **slowmode** | Set channel slowmode | operations | ✅ |
| **lock/unlock** | Lock/unlock channel | operations | ✅ |

All moderation actions are logged to configured log channel with format:
`#channel @staff performed action on @target`

### 🎭 `/role`

Role management with interactive UI (staff only):

**Create Role Menu:**
1. Select "Create Role Menu"
2. Multi-select roles from dropdown (shows ALL guild roles)
3. Click "Create Menu" button
4. Enter title and description in modal
5. Bot sends public message with dropdown showing ONLY selected roles

**Reaction Roles:**
- Create reaction role message with custom embed
- Add emoji → role mappings to existing messages
- Auto add/remove roles on reaction

### ℹ️ `/info`

Information commands:

| Action | Description | Visibility | Permission |
|--------|-------------|------------|------------|
| **Server Info** | Server details, member count, boost level | Public | None |
| **User Info** | User profile (select from dropdown) | Public | None |
| **Bot Info** | Bot stats, latency, guild count | Private | admin/tech |
| **Role Info** | Role details, member count, permissions | Private | admin/operations |

### ⏰ `/remind`

Set reminders with time format (10m, 1h, 2h30m):

| Action | Description | Permission |
|--------|-------------|------------|
| **Remind Me** | Set reminder for yourself | None |
| **Remind Others** | Set reminder for another user | admin/operations |

**Reminder format:**
- Self: `⏰ @user Reminder: message`
- Others: `⏰ @creator remind @target: message`

### 🤗 `/social`

Social interaction commands (results shown publicly):

**Actions:** Hug, slap, pat, poke, high-five

### 🎉 `/fun`

Entertainment commands:

| Action | Description |
|--------|-------------|
| **roll** | Roll dice (NdS format, e.g., 2d6) |
| **flip** | Flip a coin |
| **8ball** | Ask a question |
| **choose** | Pick from options |
| **rate** | Rate something 0-10 |
| **mock** | SpOnGeBoB text |
| **reverse** | Reverse text |

### 🎫 `/ticket`

Support ticket system:

- **create** - Open ticket (creates private channel under configured category)
- **close** - Close current ticket
- **add** - Add user to ticket
- **remove** - Remove user from ticket

### 🎁 `/giveaway`

Giveaway system (staff only):

- **start** - Create timed giveaway
- **reroll** - Pick new winner
- **end** - End giveaway early

### ⚙️ `/config`

Bot configuration (admin/tech only):

- Log channel, welcome channel, mute role
- Starboard configuration
- Join-to-create VC setup
- View current config
- Reload permissions

### 👑 `/admin`

Admin tools (admin only):

- Set user XP/level
- Reset user data
- List all roles/channels

### 📚 `/help`

Interactive help with category dropdown showing detailed command info.

---

## Project Structure

```
cc-discord-bot/
├── src/
│   ├── bot.py              # Entry point
│   ├── config.py           # PostgreSQL JSONB manager
│   ├── permissions.py      # Role-based permission system
│   ├── data/
│   │   ├── guild_config.jsonc   # Static config (roles, channels, permissions)
│   │   └── schema.sql           # PostgreSQL JSONB schema
│   └── cog/
│       ├── admin/          # /admin
│       ├── config/         # /config
│       ├── economy/        # /economy
│       ├── fun/            # /fun
│       ├── gamble/         # /gamble (PvE & PvP)
│       ├── giveaway/       # /giveaway
│       ├── help/           # /help
│       ├── info/           # /info
│       ├── level/          # /level
│       ├── moderation/     # /moderation
│       ├── remind/         # /remind
│       ├── role/           # /role
│       ├── social/         # /social
│       ├── ticket/         # /ticket
│       └── utility/        # Dynamic VC
├── pyproject.toml          # Dependencies
├── Dockerfile              # Docker image
├── docker-compose.yml      # Docker compose
└── .env.example            # Environment template
```

---

## Database Architecture

**JSONB-Based Schema:**
- Flexible schema - add new fields without migrations
- Single `user_data` table with JSONB `data` column
- Stores economy, XP, warnings, stats all in one row per user
- Indexes on JSONB fields for fast queries

**Benefits:**
- Easy to add new features without ALTER TABLE
- Automatic handling with psycopg2
- Clean queries with `->` and `->>` operators

---

## UI/UX Design

**Interactive Pattern:**
1. User runs `/command`
2. Bot shows ephemeral (private) dropdown menu
3. User selects action
4. Modal or nested dropdown appears
5. Final action executed
6. Public notification sent (if applicable)

**Key Features:**
- All selections are private (ephemeral)
- Final results can be public or private
- Button-based confirmations
- Multi-step flows for complex actions

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Commands not showing | Guild ID is read from `guild_config.jsonc`. Commands sync automatically on bot start. |
| "Application not responding" | Check DATABASE_URL format, URL-encode special characters in password |
| "could not translate host name" | Password not URL-encoded, encode special characters |
| "Network is unreachable" (Docker IPv6) | Docker IPv6 issue with Supabase. Fixed by using `network_mode: "host"` in docker-compose.yml |
| PrivilegedIntentsRequired | Enable Server Members + Message Content in Discord Developer Portal |
| Scripts disabled (Windows) | Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| Database tables missing | Run `src/data/schema.sql` in Supabase SQL Editor |
| CommandAlreadyRegistered | Old cog files in wrong folders, check bot.py COGS list |
| Daily/Work not awarding coins | Database tables not created, run schema.sql |

---

## License

MIT