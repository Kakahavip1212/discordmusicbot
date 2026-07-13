import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import os
from dotenv import load_dotenv
from database import Database
from services.music_service import MusicService
import yt_dlp

load_dotenv()

# Настройки
TOKEN = os.getenv("DISCORD_BOT_TOKEN")
INTENTS = discord.Intents.default()
INTENTS.message_content = True
INTENTS.voice_states = True
INTENTS.guilds = True

bot = commands.Bot(command_prefix="!", intents=INTENTS)
db = Database()
music_service = MusicService()

# Очередь воспроизведения для каждого сервера
music_queues = {}

# Настройки yt-dlp
YDL_OPTIONS = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0'
}

FFMPEG_OPTIONS = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}

@bot.event
async def on_ready():
    print(f'✅ Бот {bot.user} запущен!')
    db.init_db()
    try:
        synced = await bot.tree.sync()
        print(f'✅ Синхронизировано {len(synced)} команд')
    except Exception as e:
        print(f'❌ Ошибка синхронизации: {e}')

@bot.tree.command(name="start", description="Главное меню бота")
async def start(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🎵 Музыкальный бот",
        description="Управляй своими плейлистами и находи любимые треки!",
        color=discord.Color.blue()
    )
    
    view = MainMenuView()
    await interaction.response.send_message(embed=embed, view=view)

class MainMenuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="🎵 Мои плейлисты", style=discord.ButtonStyle.primary)
    async def playlists_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await show_playlists(interaction)
    
    @discord.ui.button(label="🔎 Найти трек", style=discord.ButtonStyle.secondary)
    async def search_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Используй команду `/search <название трека>`", ephemeral=True)
    
    @discord.ui.button(label="⭐️ Подписка", style=discord.ButtonStyle.success)
    async def premium_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await show_premium(interaction)
    
    @discord.ui.button(label="ℹ️ О боте", style=discord.ButtonStyle.secondary)
    async def info_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="ℹ️ О боте",
            description="Простой музыкальный бот для управления плейлистами",
            color=discord.Color.green()
        )
        embed.add_field(name="Команды", value="/start - главное меню\n/search - поиск треков\n/playlist - управление плейлистами", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

async def show_playlists(interaction: discord.Interaction):
    user_id = interaction.user.id
    db.create_user_if_not_exists(user_id)
    playlists = db.get_user_playlists(user_id)
    
    if not playlists:
        embed = discord.Embed(
            title="🎵 Мои плейлисты",
            description="У тебя пока нет плейлистов. Создай первый!",
            color=discord.Color.orange()
        )
        view = CreatePlaylistView()
        await interaction.response.send_message(embed=embed, view=view)
    else:
        embed = discord.Embed(
            title="🎵 Мои плейлисты",
            color=discord.Color.blue()
        )
        for pl in playlists:
            track_count = db.get_playlist_track_count(pl[0])
            embed.add_field(name=f"📁 {pl[2]}", value=f"Треков: {track_count}", inline=False)
        
        view = PlaylistActionsView(playlists)
        await interaction.response.send_message(embed=embed, view=view)

class CreatePlaylistView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="➕ Создать плейлист", style=discord.ButtonStyle.success)
    async def create_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = CreatePlaylistModal()
        await interaction.response.send_modal(modal)

class CreatePlaylistModal(discord.ui.Modal, title="Создать плейлист"):
    name = discord.ui.TextInput(label="Название плейлиста", placeholder="Моя музыка", max_length=50)
    
    async def on_submit(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        user = db.get_user(user_id)
        is_premium = user[2] if user else False
        
        max_playlists = 10 if is_premium else 3
        current_count = len(db.get_user_playlists(user_id))
        
        if current_count >= max_playlists:
            await interaction.response.send_message(
                f"❌ Достигнут лимит плейлистов ({max_playlists}). {'Удали старые плейлисты.' if not is_premium else ''}",
                ephemeral=True
            )
            return
        
        db.create_playlist(user_id, str(self.name))
        await interaction.response.send_message(f"✅ Плейлист **{self.name}** создан!", ephemeral=True)

class PlaylistActionsView(discord.ui.View):
    def __init__(self, playlists):
        super().__init__(timeout=60)
        self.playlists = playlists
    
    @discord.ui.button(label="➕ Создать новый", style=discord.ButtonStyle.success)
    async def create_new(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = CreatePlaylistModal()
        await interaction.response.send_modal(modal)

@bot.tree.command(name="search", description="Поиск треков")
@app_commands.describe(query="Название трека или исполнитель")
async def search(interaction: discord.Interaction, query: str):
    await interaction.response.defer()
    
    results = await music_service.search_tracks(query)
    
    if not results:
        await interaction.followup.send("❌ Ничего не найдено")
        return
    
    embed = discord.Embed(
        title=f"🔎 Результаты поиска: {query}",
        color=discord.Color.purple()
    )
    
    for i, track in enumerate(results[:5], 1):
        embed.add_field(
            name=f"{i}. {track['title']}",
            value=f"👤 {track['artist']}\n🔗 [Слушать]({track['url']})",
            inline=False
        )
    
    view = SearchResultsView(results[:5], interaction.user.id)
    await interaction.followup.send(embed=embed, view=view)

class SearchResultsView(discord.ui.View):
    def __init__(self, tracks, user_id):
        super().__init__(timeout=60)
        self.tracks = tracks
        self.user_id = user_id
        self.add_track_select()
    
    def add_track_select(self):
        options = [
            discord.SelectOption(label=f"{track['title']}", description=track['artist'][:100], value=str(i))
            for i, track in enumerate(self.tracks)
        ]
        select = discord.ui.Select(placeholder="Выбери трек для добавления", options=options)
        select.callback = self.track_selected
        self.add_item(select)
    
    async def track_selected(self, interaction: discord.Interaction):
        track_index = int(interaction.data['values'][0])
        selected_track = self.tracks[track_index]
        
        playlists = db.get_user_playlists(self.user_id)
        if not playlists:
            await interaction.response.send_message("❌ Сначала создай плейлист!", ephemeral=True)
            return
        
        view = SelectPlaylistView(playlists, selected_track)
        await interaction.response.send_message("Выбери плейлист:", view=view, ephemeral=True)

class SelectPlaylistView(discord.ui.View):
    def __init__(self, playlists, track):
        super().__init__(timeout=60)
        self.track = track
        options = [
            discord.SelectOption(label=pl[2], value=str(pl[0]))
            for pl in playlists
        ]
        select = discord.ui.Select(placeholder="Выбери плейлист", options=options)
        select.callback = self.playlist_selected
        self.add_item(select)
    
    async def playlist_selected(self, interaction: discord.Interaction):
        playlist_id = int(interaction.data['values'][0])
        db.add_track_to_playlist(playlist_id, self.track['title'], self.track['artist'], self.track['url'])
        await interaction.response.send_message(f"✅ Трек **{self.track['title']}** добавлен!", ephemeral=True)

async def show_premium(interaction: discord.Interaction):
    user_id = interaction.user.id
    db.create_user_if_not_exists(user_id)
    user = db.get_user(user_id)
    is_premium = user[2] if user else False
    
    if is_premium:
        embed = discord.Embed(
            title="⭐️ Премиум активен!",
            description="У тебя уже есть премиум подписка",
            color=discord.Color.gold()
        )
        embed.add_field(name="Преимущества", value="• До 10 плейлистов\n• Приоритетная поддержка", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)
    else:
        embed = discord.Embed(
            title="⭐️ Премиум подписка",
            description="Получи больше возможностей!",
            color=discord.Color.gold()
        )
        embed.add_field(name="Бесплатно", value="• До 3 плейлистов", inline=True)
        embed.add_field(name="Премиум", value="• До 10 плейлистов\n• Приоритетная поддержка", inline=True)
        
        view = PremiumView()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class PremiumView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="🎁 Активировать (DEMO)", style=discord.ButtonStyle.success)
    async def activate_premium(self, interaction: discord.Interaction, button: discord.ui.Button):
        db.set_premium(interaction.user.id, True)
        await interaction.response.send_message("✅ Премиум активирован! (демо-режим)", ephemeral=True)

@bot.tree.command(name="playlist", description="Управление плейлистами")
@app_commands.describe(action="Действие", name="Название плейлиста")
@app_commands.choices(action=[
    app_commands.Choice(name="list - показать все", value="list"),
    app_commands.Choice(name="view - посмотреть треки", value="view"),
    app_commands.Choice(name="delete - удалить", value="delete")
])
async def playlist_command(interaction: discord.Interaction, action: str, name: str = None):
    user_id = interaction.user.id
    db.create_user_if_not_exists(user_id)
    
    if action == "list":
        await show_playlists(interaction)
    elif action == "view":
        if not name:
            await interaction.response.send_message("❌ Укажи название плейлиста", ephemeral=True)
            return
        
        playlists = db.get_user_playlists(user_id)
        playlist = next((pl for pl in playlists if pl[2].lower() == name.lower()), None)
        
        if not playlist:
            await interaction.response.send_message("❌ Плейлист не найден", ephemeral=True)
            return
        
        tracks = db.get_playlist_tracks(playlist[0])
        embed = discord.Embed(title=f"🎵 {playlist[2]}", color=discord.Color.blue())
        
        if not tracks:
            embed.description = "Плейлист пуст"
        else:
            for i, track in enumerate(tracks, 1):
                embed.add_field(
                    name=f"{i}. {track[2]}",
                    value=f"👤 {track[3]}\n🔗 [Ссылка]({track[4]})",
                    inline=False
                )
        
        await interaction.response.send_message(embed=embed)
    elif action == "delete":
        if not name:
            await interaction.response.send_message("❌ Укажи название плейлиста", ephemeral=True)
            return
        
        playlists = db.get_user_playlists(user_id)
        playlist = next((pl for pl in playlists if pl[2].lower() == name.lower()), None)
        
        if not playlist:
            await interaction.response.send_message("❌ Плейлист не найден", ephemeral=True)
            return
        
        db.delete_playlist(playlist[0])
        await interaction.response.send_message(f"✅ Плейлист **{name}** удалён", ephemeral=True)

# ============ КОМАНДЫ ВОСПРОИЗВЕДЕНИЯ ============

@bot.tree.command(name="play", description="Воспроизвести трек")
@app_commands.describe(query="Название трека или URL YouTube")
async def play(interaction: discord.Interaction, query: str):
    # Проверка голосового канала
    if not interaction.user.voice:
        await interaction.response.send_message("❌ Ты должен быть в голосовом канале!", ephemeral=True)
        return
    
    voice_channel = interaction.user.voice.channel
    await interaction.response.defer()
    
    # Подключение к голосовому каналу
    if not interaction.guild.voice_client:
        voice_client = await voice_channel.connect()
    else:
        voice_client = interaction.guild.voice_client
        if voice_client.channel != voice_channel:
            await voice_client.move_to(voice_channel)
    
    # Поиск трека
    if "youtube.com" in query or "youtu.be" in query:
        url = query
    else:
        results = await music_service.search_tracks(query, limit=1)
        if not results:
            await interaction.followup.send("❌ Трек не найден")
            return
        url = results[0]['url']
    
    # Добавление в очередь
    guild_id = interaction.guild.id
    if guild_id not in music_queues:
        music_queues[guild_id] = []
    
    music_queues[guild_id].append(url)
    
    # Если ничего не играет, начать воспроизведение
    if not voice_client.is_playing():
        await play_next(interaction.guild, interaction)
    else:
        await interaction.followup.send(f"✅ Трек добавлен в очередь (позиция {len(music_queues[guild_id])})")

async def play_next(guild, interaction=None):
    guild_id = guild.id
    
    if guild_id not in music_queues or not music_queues[guild_id]:
        return
    
    url = music_queues[guild_id].pop(0)
    voice_client = guild.voice_client
    
    if not voice_client:
        return
    
    try:
        with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
            info = ydl.extract_info(url, download=False)
            audio_url = info['url']
            title = info.get('title', 'Неизвестный трек')
        
        source = discord.FFmpegPCMAudio(audio_url, **FFMPEG_OPTIONS)
        
        def after_playing(error):
            if error:
                print(f"Ошибка воспроизведения: {error}")
            
            # Запуск следующего трека
            coro = play_next(guild)
            fut = asyncio.run_coroutine_threadsafe(coro, bot.loop)
            try:
                fut.result()
            except Exception as e:
                print(f"Ошибка при запуске следующего трека: {e}")
        
        voice_client.play(source, after=after_playing)
        
        if interaction:
            embed = discord.Embed(
                title="🎵 Сейчас играет",
                description=f"**{title}**",
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed)
    
    except Exception as e:
        print(f"Ошибка при воспроизведении: {e}")
        if interaction:
            await interaction.followup.send(f"❌ Ошибка воспроизведения: {e}")

@bot.tree.command(name="skip", description="Пропустить текущий трек")
async def skip(interaction: discord.Interaction):
    voice_client = interaction.guild.voice_client
    
    if not voice_client or not voice_client.is_playing():
        await interaction.response.send_message("❌ Ничего не играет", ephemeral=True)
        return
    
    voice_client.stop()
    await interaction.response.send_message("⏭️ Трек пропущен")

@bot.tree.command(name="stop", description="Остановить воспроизведение и отключиться")
async def stop(interaction: discord.Interaction):
    voice_client = interaction.guild.voice_client
    
    if not voice_client:
        await interaction.response.send_message("❌ Бот не подключен к голосовому каналу", ephemeral=True)
        return
    
    guild_id = interaction.guild.id
    if guild_id in music_queues:
        music_queues[guild_id].clear()
    
    await voice_client.disconnect()
    await interaction.response.send_message("⏹️ Воспроизведение остановлено")

@bot.tree.command(name="pause", description="Поставить на паузу")
async def pause(interaction: discord.Interaction):
    voice_client = interaction.guild.voice_client
    
    if not voice_client or not voice_client.is_playing():
        await interaction.response.send_message("❌ Ничего не играет", ephemeral=True)
        return
    
    voice_client.pause()
    await interaction.response.send_message("⏸️ Пауза")

@bot.tree.command(name="resume", description="Продолжить воспроизведение")
async def resume(interaction: discord.Interaction):
    voice_client = interaction.guild.voice_client
    
    if not voice_client or not voice_client.is_paused():
        await interaction.response.send_message("❌ Воспроизведение не на паузе", ephemeral=True)
        return
    
    voice_client.resume()
    await interaction.response.send_message("▶️ Продолжаю")

@bot.tree.command(name="queue", description="Показать очередь треков")
async def queue(interaction: discord.Interaction):
    guild_id = interaction.guild.id
    
    if guild_id not in music_queues or not music_queues[guild_id]:
        await interaction.response.send_message("📭 Очередь пуста", ephemeral=True)
        return
    
    embed = discord.Embed(
        title="📋 Очередь треков",
        color=discord.Color.blue()
    )
    
    for i, url in enumerate(music_queues[guild_id][:10], 1):
        embed.add_field(name=f"{i}.", value=f"[Трек]({url})", inline=False)
    
    if len(music_queues[guild_id]) > 10:
        embed.set_footer(text=f"И ещё {len(music_queues[guild_id]) - 10} треков...")
    
    await interaction.response.send_message(embed=embed)

if __name__ == "__main__":
    if not TOKEN:
        raise ValueError("DISCORD_BOT_TOKEN не найден! Создай файл .env и укажи токен.")
    bot.run(TOKEN)
