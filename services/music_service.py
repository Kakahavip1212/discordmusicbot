import aiohttp
from bs4 import BeautifulSoup
from typing import List, Dict
import urllib.parse
import re
import yt_dlp

RU_TO_EN = {
    "а": "a","б": "b","в": "v","г": "g","д": "d","е": "e","ё": "e",
    "ж": "zh","з": "z","и": "i","й": "y","к": "k","л": "l","м": "m",
    "н": "n","о": "o","п": "p","р": "r","с": "s","т": "t","у": "u",
    "ф": "f","х": "h","ц": "ts","ч": "ch","ш": "sh","щ": "sch",
    "ы": "y","э": "e","ю": "yu","я": "ya"
}

def transliterate(text: str) -> str:
    return "".join(RU_TO_EN.get(c, c) for c in text.lower())

def normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"\s+", " ", text)
    return text

class MusicService:
    def __init__(self):
        self.youtube_search = "https://www.youtube.com/results?search_query="

    async def _search_youtube(self, query: str):
        query_encoded = urllib.parse.quote(query)
        url = self.youtube_search + query_encoded

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                html = await response.text()

        soup = BeautifulSoup(html, "html.parser")
        video_ids = re.findall(r"watch\?v=(\S{11})", html)

        unique_ids = []
        for vid in video_ids:
            if vid not in unique_ids:
                unique_ids.append(vid)
            if len(unique_ids) >= 5:
                break

        return unique_ids

    async def search_tracks(self, query: str, limit: int = 5) -> List[Dict]:
        query_norm = normalize(query)
        query_translit = transliterate(query_norm)

        queries = [query, query_norm, query_translit]

        for q in queries:
            video_ids = await self._search_youtube(q)
            if video_ids:
                return await self._build_results(video_ids[:limit])

        return []

    async def _build_results(self, video_ids: List[str]) -> List[Dict]:
        results = []
        ydl_opts = {'quiet': True, 'no_warnings': True}
        
        for vid in video_ids:
            try:
                url = f"https://www.youtube.com/watch?v={vid}"
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                    results.append({
                        "title": info.get('title', 'Неизвестный трек'),
                        "artist": info.get('uploader', 'Неизвестный исполнитель'),
                        "url": url,
                        "preview_url": url,
                        "artwork": info.get('thumbnail', '')
                    })
            except Exception as e:
                print(f"Ошибка yt-dlp: {e}")

        return results

    async def get_similar_tracks(self, artist: str, limit: int = 5):
        return await self.search_tracks(artist, limit)