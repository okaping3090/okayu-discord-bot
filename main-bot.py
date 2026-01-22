import discord
from discord.ext import tasks
from discord import app_commands
from googleapiclient.discovery import build
import json
import os

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
OKAYU_CHANNEL_ID = os.getenv("OKAYU_CHANNEL_ID")

CHECK_INTERVAL_MINUTES = 5
STATE_FILE = "state.json"
# =================

# ---------- 状態管理 ----------
def load_state():
    if not os.path.exists(STATE_FILE):
        return {"live": None, "upcoming": None, "enabled": True}
    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

state = load_state()

# ---------- Discord ----------
intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

# ---------- YouTube ----------
youtube = build(
    "youtube",
    "v3",
    developerKey=YOUTUBE_API_KEY
)

# ---------- YouTube取得 ----------
def get_upcoming_video():
    request = youtube.search().list(
        part="snippet",
        channelId=OKAYU_CHANNEL_ID,
        eventType="upcoming",
        type="video",
        order="date",
        maxResults=1
    )
    response = request.execute()

    if not response["items"]:
        return None

    item = response["items"][0]
    return {
        "video_id": item["id"]["videoId"],
        "title": item["snippet"]["title"],
        "thumbnail": item["snippet"]["thumbnails"]["high"]["url"]
    }

def get_live_video():
    request = youtube.search().list(
        part="snippet",
        channelId=OKAYU_CHANNEL_ID,
        eventType="live",
        type="video",
        order="date",
        maxResults=1
    )
    response = request.execute()

    if not response["items"]:
        return None

    item = response["items"][0]
    return {
        "video_id": item["id"]["videoId"],
        "title": item["snippet"]["title"],
        "thumbnail": item["snippet"]["thumbnails"]["high"]["url"]
    }

# ---------- Discord通知 ----------
async def send_upcoming_notification(video):
    channel = client.get_channel(CHANNEL_ID)
    if channel is None:
        return

    embed = discord.Embed(
        title="📅 配信予定が立ったよ〜",
        description=video["title"],
        url=f"https://www.youtube.com/watch?v={video['video_id']}",
        color=0x8ED6FF
    )
    embed.set_thumbnail(url=video["thumbnail"])
    embed.set_footer(text="YouTube Upcoming")

    await channel.send(embed=embed)

async def send_live_notification(video):
    channel = client.get_channel(CHANNEL_ID)
    if channel is None:
        return

    embed = discord.Embed(
        title=f"🍙 {video['title']}",
        url=f"https://www.youtube.com/watch?v={video['video_id']}",
        color=0xB48EF7
    )
    embed.set_thumbnail(url=video["thumbnail"])
    embed.set_footer(text="YouTube Live")

    await channel.send(embed=embed)

# ---------- 定期チェック ----------
@tasks.loop(minutes=CHECK_INTERVAL_MINUTES)
async def youtube_check():
    if not state["enabled"]:
        return

    # 配信予定
    upcoming = get_upcoming_video()
    if upcoming:
        if upcoming["video_id"] != state["upcoming"]:
            state["upcoming"] = upcoming["video_id"]
            save_state(state)
            await send_upcoming_notification(upcoming)

    # 配信中
    live = get_live_video()
    if live:
        if live["video_id"] != state["live"]:
            state["live"] = live["video_id"]
            save_state(state)
            await send_live_notification(live)

# ---------- Slash Commands ----------
@tree.command(name="notify_on", description="配信通知をONにする")
async def notify_on(interaction: discord.Interaction):
    state["enabled"] = True
    save_state(state)
    await interaction.response.send_message(
        "🔔 配信通知をONにしたよ〜", ephemeral=True
    )

@tree.command(name="notify_off", description="配信通知をOFFにする")
async def notify_off(interaction: discord.Interaction):
    state["enabled"] = False
    save_state(state)
    await interaction.response.send_message(
        "🔕 配信通知をOFFにしたよ〜", ephemeral=True
    )

# ---------- 起動 ----------
@client.event
async def on_ready():
    print(f"ログインしたよ: {client.user}")
    await tree.sync()
    youtube_check.start()

client.run(DISCORD_TOKEN)