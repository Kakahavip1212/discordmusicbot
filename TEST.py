import discord
from discord.ext import commands
import os
from dotenv import load_dotenv

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True  # важно для работы с голосовыми каналами

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"Бот запущен как {bot.user}")


@bot.command()
async def play(ctx):
    # Проверка: пользователь в голосовом канале?
    if ctx.author.voice is None:
        await ctx.send("Ты не в голосовом канале ❌")
        return

    channel = ctx.author.voice.channel

    # Если бот уже подключён к каналу
    if ctx.voice_client is not None:
        await ctx.voice_client.move_to(channel)
    else:
        await channel.connect()

    await ctx.send(f"Я подключился к каналу {channel} 🎧")


# Токен загружается из переменной окружения DISCORD_BOT_TOKEN (файл .env)
TOKEN = os.getenv("DISCORD_BOT_TOKEN")
if not TOKEN:
    raise ValueError("DISCORD_BOT_TOKEN не найден! Создай файл .env и укажи токен.")
bot.run(TOKEN)