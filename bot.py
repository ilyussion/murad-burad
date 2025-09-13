import asyncio
import os
import sqlite3
import random
from datetime import date, datetime

import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from dotenv import load_dotenv

# --- Настройки ---
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
STEAM_KEY = os.getenv("STEAM_API_KEY")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

DB_PATH = "steam_today.db"

STEAM_ID = "76561199067889111"  # фиксированный друг
APPID_DOTA2 = 570
APPID_CS2 = 730

# --- DB для today и сессий ---
def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS baselines (
        ymd TEXT NOT NULL,
        appid INTEGER NOT NULL,
        playtime_forever INTEGER NOT NULL,
        PRIMARY KEY (ymd, appid)
    )
    """)
    # NEW: таблица для старта текущей сессии по каждой игре
    cur.execute("""
    CREATE TABLE IF NOT EXISTS sessions (
        appid INTEGER PRIMARY KEY,
        start_playtime INTEGER NOT NULL
    )
    """)
    con.commit()
    con.close()

def save_baseline(ymd: str, game_minutes: dict[int, int]):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    for appid, minutes in game_minutes.items():
        cur.execute("""
        REPLACE INTO baselines(ymd, appid, playtime_forever)
        VALUES (?,?,?)
        """, (ymd, appid, minutes))
    con.commit()
    con.close()

def load_baseline(ymd: str) -> dict[int, int]:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT appid, playtime_forever FROM baselines WHERE ymd=?", (ymd,))
    rows = cur.fetchall()
    con.close()
    return {appid: minutes for appid, minutes in rows}

# NEW: хелперы для учёта текущей игровой сессии
def get_session_start(appid: int) -> int | None:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT start_playtime FROM sessions WHERE appid=?", (appid,))
    row = cur.fetchone()
    con.close()
    return row[0] if row else None

def set_session_start(appid: int, start_playtime: int):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("REPLACE INTO sessions(appid, start_playtime) VALUES (?,?)", (appid, start_playtime))
    con.commit()
    con.close()

# --- Steam API ---
STEAM_BASE = "https://api.steampowered.com"

async def steam_get_recent() -> list[dict]:
    url = f"{STEAM_BASE}/IPlayerService/GetRecentlyPlayedGames/v1/"
    params = {"key": STEAM_KEY, "steamid": STEAM_ID}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json().get("response", {}).get("games", []) or []

async def steam_get_profile() -> dict | None:
    url = f"{STEAM_BASE}/ISteamUser/GetPlayerSummaries/v2/"
    params = {"key": STEAM_KEY, "steamids": STEAM_ID}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        resp = r.json().get("response", {}).get("players", [])
        return resp[0] if resp else None

# --- Утилиты ---
def minutes_to_hm(m: int) -> str:
    h = m // 60
    mm = m % 60
    if h and mm:
        return f"{h} ч {mm} мин"
    if h:
        return f"{h} ч"
    return f"{mm} мин"

def today_str() -> str:
    return date.today().isoformat()

def get_random_name():
    names = ["Мурик", "Бурик", "Сурик", "Мурзик", "Суад", "Бухтар", "Мухтар"]
    return random.choice(names)

def fancy_status(profile):
    name = get_random_name()
    game = profile.get("gameextrainfo")
    gameid = int(profile.get("gameid")) if profile.get("gameid") else None

    # --- если играет ---
    if gameid == APPID_CS2:
        return f"{name} в CS2 🔫💣 катка пошла! мама гордится ❤️"
    if gameid == APPID_DOTA2:
        return f"{name} в Dota 2 ⚔️🧙‍♂️ снова за героя, которого даже IceFrog не понял 😂 мама любит его 💕"
    if game:
        return f"{name} играет в {game} 🎮🔥 мама тоже бы заценила 🥰"

    # --- если оффлайн ---
    state = profile.get("personastate", 0)
    if state == 0:  # оффлайн
        now = datetime.now()
        weekday = now.weekday()  # 0 = понедельник, 6 = воскресенье
        hm = now.hour * 60 + now.minute

        if weekday <= 4:  # Пн–Пт
            if 8*60+1 <= hm <= 20*60:  # 08:01–20:00
                return f"{name} скорее всего чинит какую-то КАЛымагу 🔥"
            elif 20*60+1 <= hm <= 23*60+59:  # 20:01–23:59
                return f"{name} если он не с вами, то походу опять перерабатывает 😭"
            else:  # 00:00–08:00
                return f"{name} даёт жесткого храпака 💤"
        else:
            # Сб–Вс, кринжовые варианты
            cringe_variants = [
                f"{name} 💖 в оффлайне, но зато мама в ОМЕГЕ 😎",
                f"{name} ушёл в астрал 🌌✨ думает о маме 💕",
                f"{name} 🚶‍♂️ оффлайн, наверное, к маме пошёл 🍲",
                f"{name} скрывается 🕵️ но мама всё видит 👁️",
                f"{name} отдыхает 🌴 и думает о маме каждую секунду 🥹",
            ]
            return random.choice(cringe_variants)

    # --- если онлайн, но не играет ---
    if state == 1:
        return f"{name} в онлайне 🟢 готов катать (и маму любит 💕)"
    elif state == 2:
        return f"{name} занят 😤 но мама в приоритете ❤️"
    elif state == 3:
        return f"{name} отошёл 🚶 наверное, маме звонит 📱"
    else:
        return f"{name}: загадочный статус 🤔 но мама в курсе 👩‍👦"

# --- Команды ---
@dp.message(CommandStart())
async def cmd_start(m: Message):
    await m.answer(
        "Здарова! Я слежу за Муриком 👀\n\n"
        "Команды:\n"
        "/status — показать текущий статус (с деталями текущей сессии)\n"
        "/today — во что он играл сегодня\n"
        "/reset — сбросить baseline на сейчас"
    )

# NEW: переработанный /status с добавлением длительности текущей сессии и необязательных деталей
@dp.message(Command("status"))
async def status(m: Message):
    profile = await steam_get_profile()
    if not profile:
        await m.answer("Не удалось получить профиль.")
        return

    # 1) основной «игривый» текст остаётся без изменений
    base_text = fancy_status(profile)

    # 2) если сейчас не в игре — только базовый текст
    gameid = int(profile.get("gameid")) if profile.get("gameid") else None
    if not gameid:
        await m.answer(base_text)
        return

    # 3) тянем недавние игры, чтобы достать playtime_forever по ТЕКУЩЕЙ игре
    try:
        games = await steam_get_recent()
    except Exception:
        games = []

    game_row = next((g for g in games if g.get("appid") == gameid), None)

    # 4) считаем «сколько за сегодня» для текущей игры (как в /today)
    details_lines = []
    if game_row and "playtime_forever" in game_row:
        now_forever = int(game_row["playtime_forever"])
        title = game_row.get("name", f"App {gameid}")

        # baseline на сегодня (если его ещё нет — создадим из текущего снапшота)
        ymd = today_str()
        base = load_baseline(ymd)
        if not base:
            # создаём baseline для всех игр из текущего recent
            snapshot = {g["appid"]: g.get("playtime_forever", 0) for g in games}
            save_baseline(ymd, snapshot)
            base = snapshot

        start_forever = base.get(gameid, now_forever)
        delta_today = max(0, now_forever - start_forever)

        # Добавляем только «за сегодня», без сервера/2нед
        details_lines.append(f"📆 сегодня в {title}: {minutes_to_hm(delta_today)}")

    # 5) если Steam внезапно отдаст что-то «лишнее» в extra — можно показать как заметку
    extra = profile.get("gameextrainfo")
    if isinstance(extra, str):
        norm = extra.strip().lower()
        if norm not in {"counter-strike 2", "counter-strike: global offensive", "dota 2"} and extra.strip():
            details_lines.append(f"📝 детали: {extra}")

    # 6) отправляем: основной текст + блок деталей (если есть)
    if details_lines:
        await m.answer(base_text + "\n\n" + "— — —\n" + "\n".join(details_lines))
    else:
        await m.answer(base_text)

@dp.message(Command("reset"))
async def reset(m: Message):
    games = await steam_get_recent()
    baseline = {g["appid"]: g.get("playtime_forever", 0) for g in games}
    save_baseline(today_str(), baseline)
    await m.answer("Обновил baseline. Теперь /today покажет дельту с этого момента.")

@dp.message(Command("today"))
async def today(m: Message):
    ymd = today_str()
    games = await steam_get_recent()
    current = {g["appid"]: g.get("playtime_forever", 0) for g in games}
    names = {g["appid"]: g.get("name", f"App {g['appid']}") for g in games}

    base = load_baseline(ymd)
    if not base:
        save_baseline(ymd, current)
        await m.answer("Создал baseline на сегодня. Сыграет чуть — и /today покажет разницу 😉")
        return

    deltas = []
    for appid, now_forever in current.items():
        start_forever = base.get(appid, now_forever)
        delta = now_forever - start_forever
        if delta > 0:
            deltas.append((appid, names.get(appid, f"App {appid}"), delta))

    if not deltas:
        await m.answer("Сегодня пока нет зафиксированных игр.")
        return

    deltas.sort(key=lambda x: x[2], reverse=True)
    lines = ["🎮 Сегодня он играл:"]
    for _, title, minutes in deltas:
        lines.append(f"• {title} — {minutes_to_hm(minutes)}")
    await m.answer("\n".join(lines))

# Фолбэк
@dp.message(F.text)
async def any_text(m: Message):
    await m.answer("Команды:\n/status\n/today\n/reset")

# --- Run ---
async def sanity_check():
    me = await bot.get_me()
    print(f"Bot started as @{me.username}")
    await bot.delete_webhook(drop_pending_updates=True)
    print("Webhook deleted")

async def main():
    init_db()
    await sanity_check()
    print("Starting polling...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())