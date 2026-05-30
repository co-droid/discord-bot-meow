import discord
import os
import json
import random
from discord.ext import commands
from discord import app_commands, ui
from datetime import datetime, date
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from supabase import create_client, Client

SUPABASE_URL = "https://xkybxpogpeuguutjnjlf.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InhreWJ4cG9ncGV1Z3V1dGpuamxmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODAxNDYyODksImV4cCI6MjA5NTcyMjI4OX0.Rme-Sc2XN9q014It3QeWwCxddjY2maY8RaS7folmkH0"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# CHANNEL_ID = 1510286419262836776
CHANNEL_ID= 1510286042287050782

CAT_DATE = date(2026, 11, 29)
JUNE_END = date(2026, 6, 30)

def days_to_cat():
    return (CAT_DATE - date.today()).days

def days_left_in_june():
    today = date.today()
    if today > JUNE_END:
        return 0
    return (JUNE_END - today).days

SHAME_MESSAGES = [
    "was too busy scrolling to study today. Classic. 📱",
    "let the whole group down today. Deadpool is disappointed. 🔪",
    "chose Netflix over CAT today. Bold strategy. 📺",
    "disappeared today. The syllabus won't finish itself. 👻",
    "forgot that CAT is in November. Just a reminder. 📅",
    "took a day off without asking Deadpool. Unacceptable. 😤",
    "is currently experiencing what we call a motivation crisis. 💀",
    "was last seen doom scrolling at 2am. We know. 👀",
    "has 151 days. And chose to waste one. Noted. ⏳",
]

WELL_DONE_MESSAGES = [
    "Everyone showed up today. Deadpool respects that. 🔥",
    "Full house. This is what 99 percentile looks like in the making. ⚡",
    "All committed. Keep it ugly and keep it real. 💪",
    "Nobody slipped today. June is looking good. 🎯",
]

def get_user(user_id: str):
    result = supabase.table("streaks").select("*").eq("user_id", user_id).execute()
    if result.data:
        return result.data[0]
    return None

def create_user(user_id: str, username: str):
    supabase.table("streaks").insert({
        "user_id": user_id,
        "username": username,
        "streak": 0,
        "committed_today": False,
        "freeze_available": 1,
        "history": "[]",
        "remind_hour": None
    }).execute()
    return get_user(user_id)

def update_user(user_id: str, data: dict):
    supabase.table("streaks").update(data).eq("user_id", user_id).execute()

def get_all_users():
    result = supabase.table("streaks").select("*").execute()
    return result.data or []

class CommitModal(ui.Modal, title="Log Your Day — CAT 2026"):
    quant = ui.TextInput(
        label="📚 Quant",
        placeholder="Topic + questions solved (e.g. Percentages 20 questions)",
        required=True,
        max_length=200
    )
    dilr = ui.TextInput(
        label="🧩 DILR",
        placeholder="Sets attempted (e.g. 2 linear arrangement sets)",
        required=True,
        max_length=200
    )
    varc = ui.TextInput(
        label="📖 VARC",
        placeholder="RC count or topic (e.g. 1 RC passage)",
        required=True,
        max_length=200
    )
    personal = ui.TextInput(
        label="⚡ Personal Challenge",
        placeholder="Energy today + honest reflection",
        required=True,
        max_length=300,
        style=discord.TextStyle.paragraph
    )

    async def on_submit(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        user = get_user(user_id)
        if not user:
            user = create_user(user_id, interaction.user.name)

        if user["committed_today"]:
            await interaction.response.send_message(
                f"Already committed today! Streak: **{user['streak']} days** 🔥",
                ephemeral=True
            )
            return

        history = json.loads(user["history"] or "[]")
        history.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "quant": str(self.quant),
            "dilr": str(self.dilr),
            "varc": str(self.varc),
            "personal": str(self.personal)
        })

        new_streak = user["streak"] + 1
        new_freeze = user["freeze_available"]
        if new_streak % 5 == 0:
            new_freeze += 1

        update_user(user_id, {
            "streak": new_streak,
            "committed_today": True,
            "history": json.dumps(history),
            "freeze_available": new_freeze,
            "username": interaction.user.name
        })

        if new_streak >= 30:
            streak_emoji = "🏆"
        elif new_streak >= 14:
            streak_emoji = "⚡"
        elif new_streak >= 7:
            streak_emoji = "🔥"
        else:
            streak_emoji = "✅"

        embed = discord.Embed(
            title=f"{streak_emoji} Day {new_streak} — Commit Logged",
            description=f"**{interaction.user.mention}** showed up today.",
            color=discord.Color.green()
        )
        embed.add_field(name="📚 Quant", value=str(self.quant), inline=False)
        embed.add_field(name="🧩 DILR", value=str(self.dilr), inline=False)
        embed.add_field(name="📖 VARC", value=str(self.varc), inline=False)
        embed.add_field(name="⚡ Personal", value=str(self.personal), inline=False)
        embed.add_field(name="🔥 Streak", value=f"**{new_streak} days**", inline=True)
        embed.add_field(name="📅 June left", value=f"**{days_left_in_june()} days**", inline=True)
        embed.add_field(name="⏳ Days to CAT", value=f"**{days_to_cat()} days**", inline=True)
        embed.set_footer(text="CAT 2026 — November 29")
        await interaction.response.send_message(embed=embed)

class CommitButton(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Log My Day", style=discord.ButtonStyle.green, emoji="✅", custom_id="commit_button")
    async def commit_button(self, interaction: discord.Interaction, button: ui.Button):
        user_id = str(interaction.user.id)
        user = get_user(user_id)
        if user and user["committed_today"]:
            await interaction.response.send_message(
                f"Already committed today! Streak: **{user['streak']} days** 🔥",
                ephemeral=True
            )
            return
        await interaction.response.send_modal(CommitModal())

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user.name}")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} commands.")
    except Exception as e:
        print(e)
    bot.add_view(CommitButton())
    scheduler = AsyncIOScheduler()
    scheduler.add_job(daily_streak_check, "cron", hour=23, minute=59)
    scheduler.add_job(reminder_first, "cron", hour=18, minute=0)
    scheduler.add_job(reminder_second, "cron", hour=21, minute=0)
    scheduler.add_job(reminder_final, "cron", hour=23, minute=30)
    scheduler.start()

@bot.tree.command(name="commit", description="Log your day and save your streak!")
async def commit(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    user = get_user(user_id)
    if user and user["committed_today"]:
        await interaction.response.send_message(
            f"Already committed today! Streak: **{user['streak']} days** 🔥",
            ephemeral=True
        )
        return
    await interaction.response.send_modal(CommitModal())

@bot.tree.command(name="stats", description="See your personal prep history")
async def stats(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    user = get_user(user_id)
    if not user:
        await interaction.response.send_message("No commits yet. Use /commit to start.", ephemeral=True)
        return
    history = json.loads(user["history"] or "[]")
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
    embed.add_field(name="🔥 Streak", value=f"**{user['streak']} days**", inline=True)
    embed.add_field(name="📅 Total Days", value=f"**{len(history)}**", inline=True)
    embed.add_field(name="❄️ Freezes", value=f"**{user.get('freeze_available', 0)}**", inline=True)
    embed.add_field(name="📅 June left", value=f"**{days_left_in_june()} days**", inline=True)
    embed.add_field(name="⏳ Days to CAT", value=f"**{days_to_cat()} days**", inline=True)
    embed.add_field(name="Last 5 Days", value=history_text or "Nothing yet", inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="freeze", description="Skip today without losing your streak")
async def freeze(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    user = get_user(user_id)
    if not user:
        await interaction.response.send_message("No streak yet!", ephemeral=True)
        return
    if user.get("freeze_available", 0) < 1:
        await interaction.response.send_message(
            "No freezes left. Commit 5 days straight to earn one. 💪",
            ephemeral=True
        )
        return
    update_user(user_id, {
        "committed_today": True,
        "freeze_available": user["freeze_available"] - 1
    })
    embed = discord.Embed(
        title="❄️ Streak Freeze Used",
        description=f"**{interaction.user.mention}** used a freeze. Deadpool allows it. Once.",
        color=discord.Color.blue()
    )
    embed.add_field(name="Freezes Left", value=f"**{user['freeze_available'] - 1}**")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="weekly", description="Group weekly summary")
async def weekly(interaction: discord.Interaction):
    users = get_all_users()
    if not users:
        await interaction.response.send_message("No data yet!", ephemeral=True)
        return
    summary_text = ""
    for user in users:
        history = json.loads(user.get("history", "[]"))
        summary_text += f"**{user['username']}** — {user['streak']} day streak | {len(history)} total days\n"
    embed = discord.Embed(
        title="📊 June Progress",
        description=summary_text,
        color=discord.Color.purple()
    )
    embed.add_field(name="📅 June left", value=f"**{days_left_in_june()} days**", inline=True)
    embed.add_field(name="⏳ Days to CAT", value=f"**{days_to_cat()} days**", inline=True)
    await interaction.response.send_message(embed=embed)

async def reminder_first():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    embed = discord.Embed(
        title="🔴 Time to Log Your Day",
        description=f"Hey! Deadpool here.\n\nClick below and log what you did today.\n\n📚 Quant | 🧩 DILR | 📖 VARC | ⚡ Personal\n\n📅 June left: **{days_left_in_june()} days**\n⏳ Days to CAT: **{days_to_cat()} days**",
        color=discord.Color.orange()
    )
    embed.set_footer(text="Reminder 1 of 3 | Streak resets at midnight")
    await channel.send(embed=embed, view=CommitButton())

async def reminder_second():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    users = get_all_users()
    not_committed = [f"<@{u['user_id']}>" for u in users if not u["committed_today"]]
    if not not_committed:
        return
    names = " ".join(not_committed)
    embed = discord.Embed(
        title="⚠️ Still Waiting...",
        description=f"{names}\n\nDeadpool is getting impatient. 3 hours left.\n\nClick below. Now.\n\n⏳ **{days_to_cat()} days to CAT remaining.**",
        color=discord.Color.red()
    )
    embed.set_footer(text="Reminder 2 of 3 | 3 hours left")
    await channel.send(embed=embed, view=CommitButton())

async def reminder_final():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    users = get_all_users()
    not_committed = [f"<@{u['user_id']}>" for u in users if not u["committed_today"]]
    if not not_committed:
        return
    names = " ".join(not_committed)
    embed = discord.Embed(
        title="🚨 LAST CHANCE",
        description=f"{names}\n\n30 minutes left before streak dies.\n\nDeadpool does not forgive. 💀\n\n⏳ **{days_to_cat()} days to CAT. Don't waste them.**",
        color=discord.Color.dark_red()
    )
    embed.set_footer(text="Final reminder | Midnight reset incoming")
    await channel.send(embed=embed, view=CommitButton())

async def daily_streak_check():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return
    users = get_all_users()
    shame_list = []
    for user in users:
        if not user["committed_today"]:
            if user["streak"] > 0:
                roast = random.choice(SHAME_MESSAGES)
                shame_list.append(f"<@{user['user_id']}> {roast}")
            update_user(user["user_id"], {"streak": 0, "committed_today": False})
        else:
            update_user(user["user_id"], {"committed_today": False})
    if shame_list:
        shame_text = "\n\n".join(shame_list)
        embed = discord.Embed(
            title="🦉 Deadpool checked in...",
            description=f"{shame_text}\n\n━━━━━━━━━━━━\nTomorrow is a new day. Don't waste it.\n\n⏳ **{days_to_cat()} days to CAT.**",
            color=discord.Color.red()
        )
        await channel.send(embed=embed)
    else:
        msg = random.choice(WELL_DONE_MESSAGES)
        embed = discord.Embed(
            title="✅ Daily Check Complete",
            description=f"{msg}\n\n⏳ **{days_to_cat()} days to CAT. {days_left_in_june()} days left in June.**",
            color=discord.Color.green()
        )
        await channel.send(embed=embed)

bot.run(os.environ["DISCORD_TOKEN"])
