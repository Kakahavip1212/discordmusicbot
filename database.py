import sqlite3
from typing import List, Tuple, Optional

class Database:
    def __init__(self, db_name: str = "music_bot.db"):
        self.db_name = db_name
    
    def get_connection(self):
        return sqlite3.connect(self.db_name)
    
    def init_db(self):
        """Инициализация базы данных"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Таблица пользователей
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id INTEGER UNIQUE NOT NULL,
                is_premium BOOLEAN DEFAULT 0
            )
        ''')
        
        # Таблица плейлистов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS playlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        
        # Таблица треков
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tracks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                playlist_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                artist TEXT NOT NULL,
                url TEXT,
                FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE
            )
        ''')
        
        conn.commit()
        conn.close()
        print("✅ База данных инициализирована")
    
    def create_user_if_not_exists(self, discord_id: int):
        """Создать пользователя если не существует"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('INSERT OR IGNORE INTO users (discord_id) VALUES (?)', (discord_id,))
        conn.commit()
        conn.close()
    
    def get_user(self, discord_id: int) -> Optional[Tuple]:
        """Получить пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE discord_id = ?', (discord_id,))
        user = cursor.fetchone()
        conn.close()
        return user
    
    def set_premium(self, discord_id: int, is_premium: bool):
        """Установить премиум статус"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE users SET is_premium = ? WHERE discord_id = ?', (is_premium, discord_id))
        conn.commit()
        conn.close()
    
    def create_playlist(self, discord_id: int, name: str):
        """Создать плейлист"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Получить user_id
        cursor.execute('SELECT id FROM users WHERE discord_id = ?', (discord_id,))
        user = cursor.fetchone()
        
        if user:
            cursor.execute('INSERT INTO playlists (user_id, name) VALUES (?, ?)', (user[0], name))
            conn.commit()
        
        conn.close()
    
    def get_user_playlists(self, discord_id: int) -> List[Tuple]:
        """Получить все плейлисты пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT p.* FROM playlists p
            JOIN users u ON p.user_id = u.id
            WHERE u.discord_id = ?
        ''', (discord_id,))
        playlists = cursor.fetchall()
        conn.close()
        return playlists
    
    def delete_playlist(self, playlist_id: int):
        """Удалить плейлист"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM playlists WHERE id = ?', (playlist_id,))
        conn.commit()
        conn.close()
    
    def add_track_to_playlist(self, playlist_id: int, title: str, artist: str, url: str):
        """Добавить трек в плейлист"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO tracks (playlist_id, title, artist, url)
            VALUES (?, ?, ?, ?)
        ''', (playlist_id, title, artist, url))
        conn.commit()
        conn.close()
    
    def get_playlist_tracks(self, playlist_id: int) -> List[Tuple]:
        """Получить все треки плейлиста"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM tracks WHERE playlist_id = ?', (playlist_id,))
        tracks = cursor.fetchall()
        conn.close()
        return tracks
    
    def get_playlist_track_count(self, playlist_id: int) -> int:
        """Получить количество треков в плейлисте"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM tracks WHERE playlist_id = ?', (playlist_id,))
        count = cursor.fetchone()[0]
        conn.close()
        return count
    
    def remove_track(self, track_id: int):
        """Удалить трек"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM tracks WHERE id = ?', (track_id,))
        conn.commit()
        conn.close()
