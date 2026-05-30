import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import json
import os
import random

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

DATA_FILE = "streaks.json"
CHANNEL_ID = 1510286419262836776

SHAME_MESSAGES = [
    "was too busy scrolling to study today. Classic.",
    "let the whole group down today. Duo is crying.",
    "chose Netflix over CAT today. Bold strategy.",
    "disappeared today. The syllabus won't finish itself.",
    "forgot that CAT is in November. Just a reminder.",
    "took a day off without asking Duo. Unacceptable.",
    "is currently experiencing what we call a motivation crisis.",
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
    scheduler.start()

@bot.tree.command(name="commit", description="Log what you studied today and save your streak!")
@app_commands.describe(context="What did you study today?")
async def commit(interaction: discord.Interaction, context: str):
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
            f"Already committed today! Streak: **{data[user_id]['streak']} days**",
            ephemeral=True
        )
        return
    data[user_id]["streak"] += 1
    data[user_id]["committed_today"] = True
    data[user_id]["history"].append({
        "date": datetime.now().strftime("%Y-%m-%d"),
        "context": context
    })
    save_data(data)
    embed = discord.Embed(
        title="Daily Commit Logged!",
        description=f"**{interaction.user.mention}** just saved their streak!",
        color=discord.Color.green()
    )
    embed.add_field(name="What I did today", value=f"*{context}*", inline=False)
    embed.add_field(name="Current Streak", value=f"**{data[user_id]['streak']} Days**", inline=True)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="stats", description="See your personal prep history")
async def stats(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    data = load_data()
    if user_id not in data:
        await interaction.response.send_message("No commits yet! Use /commit to start.", ephemeral=True)
        return
    user = data[user_id]
    history = user.get("history", [])
    last_5 = history[-5:] if len(history) >= 5 else history
    history_text = ""
    for entry in reversed(last_5):
        history_text += f"**{entry['date']}** - {entry['context']}\n"
    embed = discord.Embed(
        title=f"{interaction.user.name}'s Prep Stats",
        color=discord.Color.blue()
    )
    embed.add_field(name="Current Streak", value=f"**{user['streak']} days**", inline=True)
    embed.add_field(name="Total Commits", value=f"**{len(history)} days**", inline=True)
    embed.add_field(name="Freeze Available", value=f"**{user.get('freeze_available', 0)}**", inline=True)
    embed.add_field(name="Last 5 Days", value=history_text or "Nothing yet", inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="freeze", description="Skip today without losing your streak (1 per week)")
async def freeze(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    data = load_data()
    if user_id not in data:
        await interaction.response.send_message("No streak to freeze yet!", ephemeral=True)
        return
    if data[user_id].get("freeze_available", 0) < 1:
        await interaction.response.send_message(
            "No freezes available. Earn one back next week by committing 5 days straight.",
            ephemeral=True
        )
        return
    data[user_id]["committed_today"] = True
    data[user_id]["freeze_available"] -= 1
    save_data(data)
    embed = discord.Embed(
        title="Streak Freeze Used",
        description=f"**{interaction.user.mention}** used a streak freeze. Streak protected for today.",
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
        summary_text += f"**{info['username']}** - {info['streak']} day streak | {commits_this_week} commits this week\n"
    embed = discord.Embed(
        title="Weekly Group Summary",
        description=summary_text or "Nothing yet!",
        color=discord.Color.purple()
    )
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="remind", description="Set your daily personal reminder time")
@app_commands.describe(hour="Hour in 24hr format (e.g. 21 for 9pm)")
async def remind(interaction: discord.Interaction, hour: int):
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
    data[user_id]["remind_hour"] = hour
    save_data(data)
    await interaction.response.send_message(
        f"Reminder set for {hour}:00 daily. Don't make Duo come find you.",
        ephemeral=True
    )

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
        if user_info["streak"] > 0 and user_info["streak"] % 5 == 0:
            user_info["freeze_available"] = user_info.get("freeze_available", 0) + 1
    save_data(data)
    if shame_list:
        shame_text = "\n".join(shame_list)
        embed = discord.Embed(
            title="Duo checked in...",
            description=f"{shame_text}\n\nTomorrow is a new day. Don't waste it.",
            color=discord.Color.red()
        )
        await channel.send(embed=embed)
    else:
        await channel.send("Everyone committed today. Duo is pleased. Keep going.")

bot.run("MTUxMDI4OTkyOTg5OTQ3NTA3NA.G3V05G.RavErxZW8Fk54f1pkbK_z_GzVPS9Nj5sVR4128")
