import discord
import os
import json
import random
from discord.ext import commands
from discord import app_commands
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

DATA_FILE = "streaks.json"
CHANNEL_ID = 1510286419262836776

SHAME_MESSAGES = [
    "was too busy scrolling to study today. Classic. 📱",
    "let the whole group down today. Deadpool is disappointed. 🔪",
    "chose Netflix over CAT today. Bold strategy. 📺",
    "disappeared today. The syllabus won't finish itself. 👻",
    "forgot that CAT is in November. Just a reminder. 📅",
    "took a day off without asking Deadpool. Unacceptable. 😤",
    "is currently experiencing what we call a motivation crisis. 💀",
    "was last seen doom scrolling at 2am. We know. 👀",
    "has 6 months. And chose to waste one day of it. Noted. ⏳",
]

WELL_DONE_MESSAGES = [
    "Everyone showed up today. Deadpool respects that. 🔥",
    "Full house. This is what 99 percentile looks like in the making. ⚡",
    "All committed. The consistency is building. Keep it ugly and keep it real. 💪",
    "Nobody slipped today. June is looking good. 🎯",
]

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user.name}")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} commands.")
    except Exception as e:
        print(e)
    scheduler = AsyncIOScheduler()
    scheduler.add_job(daily_streak_check, "cron", hour=23, minute=59)
    scheduler.add_job(reminder_first, "cron", hour=18, minute=0)
    scheduler.add_job(reminder_second, "cron", hour=21, minute=0)
    scheduler.add_job(reminder_final, "cron", hour=23, minute=30)
    scheduler.start()

@bot.tree.command(name="commit", description="Log your full day of CAT prep and save your streak!")
@app_commands.describe(
    quant="What did you do in Quant? (topic + questions solved)",
    dilr="What did you do in DILR? (sets attempted)",
    varc="What did you do in VARC? (RC count or topic)",
    personal="Your energy today + any personal challenge"
)
async def commit(
    interaction: discord.Interaction,
    quant: str,
    dilr: str,
    varc: str,
    personal: str
):
    user_id = str(interaction.user.id)
    data = load_data()
    if user_id not in data:
        data[user_id] = {
            "streak": 0,
            "committed_today": False,
            "username": interaction.user.name,
            "history": [],
            "freeze_available": 1,
            "remind_hour": None
        }
    if data[user_id]["committed_today"]:
        await interaction.response.send_message(
            f"Already committed today! Current streak: **{data[user_id]['streak']} days** 🔥",
            ephemeral=True
        )
        return
    data[user_id]["streak"] += 1
    data[user_id]["committed_today"] = True
    data[user_id]["history"].append({
        "date": datetime.now().strftime("%Y-%m-%d"),
        "quant": quant,
        "dilr": dilr,
        "varc": varc,
        "personal": personal
    })
    if data[user_id]["streak"] % 5 == 0:
        data[user_id]["freeze_available"] = data[user_id].get("freeze_available", 0) + 1
    save_data(data)

    streak = data[user_id]["streak"]
    if streak >= 30:
        streak_emoji = "🏆"
    elif streak >= 14:
        streak_emoji = "⚡"
    elif streak >= 7:
        streak_emoji = "🔥"
    else:
        streak_emoji = "✅"

    embed = discord.Embed(
        title=f"{streak_emoji} Day {streak} — Commit Logged",
        description=f"**{interaction.user.mention}** showed up today.",
        color=discord.Color.green()
    )
    embed.add_field(name="📚 Quant", value=quant, inline=False)
    embed.add_field(name="🧩 DILR", value=dilr, inline=False)
    embed.add_field(name="📖 VARC", value=varc, inline=False)
    embed.add_field(name="⚡ Personal", value=personal, inline=False)
    embed.set_footer(text=f"Streak: {streak} days | CAT 2026")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="stats", description="See your personal prep history")
async def stats(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    data = load_data()
    if user_id not in data or not data[user_id].get("history"):
        await interaction.response.send_message("No commits yet. Use /commit to start your streak.", ephemeral=True)
        return
    user = data[user_id]
    history = user.get("history", [])
    last_5 = history[-5:]
    history_text = ""
    for entry in reversed(last_5):
        history_text += f"**{entry['date']}**\n"
        history_text += f"📚 {entry.get('quant', '-')}\n"
        history_text += f"🧩 {entry.get('dilr', '-')}\n"
        history_text += f"📖 {entry.get('varc', '-')}\n"
        history_text += f"⚡ {entry.get('personal', '-')}\n\n"
    embed = discord.Embed(
        title=f"{interaction.user.name}'s Prep Journey",
        color=discord.Color.blue()
    )
    embed.add_field(name="🔥 Current Streak", value=f"**{user['streak']} days**", inline=True)
    embed.add_field(name="📅 Total Days", value=f"**{len(history)}**", inline=True)
    embed.add_field(name="❄️ Freezes Left", value=f"**{user.get('freeze_available', 0)}**", inline=True)
    embed.add_field(name="Last 5 Days", value=history_text or "Nothing yet", inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="freeze", description="Skip today without losing your streak (earn 1 every 5 days)")
async def freeze(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    data = load_data()
    if user_id not in data:
        await interaction.response.send_message("No streak to freeze yet!", ephemeral=True)
        return
    if data[user_id].get("freeze_available", 0) < 1:
        await interaction.response.send_message(
            "No freezes left. Commit 5 days straight to earn one back. 💪",
            ephemeral=True
        )
        return
    data[user_id]["committed_today"] = True
    data[user_id]["freeze_available"] -= 1
    save_data(data)
    embed = discord.Embed(
        title="❄️ Streak Freeze Used",
        description=f"**{interaction.user.mention}** used a freeze. Streak protected for today.\nDeadpool allows it. Once.",
        color=discord.Color.blue()
    )
    embed.add_field(name="Freezes Remaining", value=f"**{data[user_id]['freeze_available']}**", inline=True)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="weekly", description="See the group's weekly summary")
async def weekly(interaction: discord.Interaction):
    data = load_data()
    if not data:
        await interaction.response.send_message("No data yet!", ephemeral=True)
        return
    summary_text = ""
    for user_id, info in data.items():
        commits_this_week = len([
            h for h in info.get("history", [])
            if h["date"] >= datetime.now().strftime("%Y-%m-%d")[:8] + "01"
        ])
        summary_text += f"**{info['username']}** — {info['streak']} day streak | {commits_this_week} days this month\n"
    embed = discord.Embed(
        title="📊 June Progress — Group Summary",
        description=summary_text or "Nothing yet!",
        color=discord.Color.purple()
    )
    embed.set_footer(text="CAT 2026 | June prep")
    await interaction.response.send_message(embed=embed)

async def reminder_first():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    embed = discord.Embed(
        title="🔴 Daily Commit Time",
        description="Hey! Deadpool here.\n\nTime to reflect on your day and protect your streak.\n\nUse **/commit** and log:\n📚 Quant\n🧩 DILR\n📖 VARC\n⚡ Personal challenge",
        color=discord.Color.orange()
    )
    embed.set_footer(text="Reminder 1 of 3 | Streak resets at midnight")
    await channel.send(embed=embed)

async def reminder_second():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    data = load_data()
    not_committed = [info["username"] for uid, info in data.items() if not info["committed_today"]]
    if not not_committed:
        return
    names = ", ".join(not_committed)
    embed = discord.Embed(
        title="⚠️ Still Waiting...",
        description=f"**{names}** — Deadpool is getting impatient.\n\nYou have 3 hours left.\n\n**/commit** before midnight or the streak dies. 🔪",
        color=discord.Color.red()
    )
    embed.set_footer(text="Reminder 2 of 3 | 3 hours left")
    await channel.send(embed=embed)

async def reminder_final():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    data = load_data()
    not_committed = [info["username"] for uid, info in data.items() if not info["committed_today"]]
    if not not_committed:
        return
    names = ", ".join(not_committed)
    embed = discord.Embed(
        title="🚨 FINAL WARNING",
        description=f"**{names}**\n\n30 minutes left.\n\nDeadpool does not forgive. **/commit** NOW or lose everything. 💀",
        color=discord.Color.dark_red()
    )
    embed.set_footer(text="Final reminder | Midnight reset incoming")
    await channel.send(embed=embed)

async def daily_streak_check():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    data = load_data()
    shame_list = []
    for user_id, user_info in data.items():
        if not user_info["committed_today"]:
            if user_info["streak"] > 0:
                roast = random.choice(SHAME_MESSAGES)
                shame_list.append(f"<@{user_id}> {roast}")
            user_info["streak"] = 0
        else:
            user_info["committed_today"] = False
    save_data(data)
    if shame_list:
        shame_text = "\n\n".join(shame_list)
        embed = discord.Embed(
            title="🦉 Deadpool checked in...",
            description=f"{shame_text}\n\n━━━━━━━━━━━━━━━\nTomorrow is a new day. Don't waste it.",
            color=discord.Color.red()
        )
        await channel.send(embed=embed)
    else:
        msg = random.choice(WELL_DONE_MESSAGES)
        embed = discord.Embed(
            title="✅ Daily Check Complete",
            description=msg,
            color=discord.Color.green()
        )
        await channel.send(embed=embed)

bot.run(os.environ["DISCORD_TOKEN"])
