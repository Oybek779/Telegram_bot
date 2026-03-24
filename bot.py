import yt_dlp
import asyncio
import io
import os
import requests
from shazamio import Shazam
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, MessageHandler, CallbackQueryHandler, CommandHandler, filters, ContextTypes

TOKEN = "8773050354:AAHrVJzgtY_NF08sGMxROn9Dyrd2XaKs5sk"

sessions = {}

# ================= VIDEO DOWNLOAD (RAM) =================
def get_video_bytes(url):
    ydl_opts = {"format": "best", "quiet": True}

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        video_url = info["url"]

        r = requests.get(video_url)
        return io.BytesIO(r.content)

# ================= START =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 Instagram link yuboring")

# ================= VIDEO =================
async def get_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text
    user_id = update.message.from_user.id

    if "instagram.com" not in url:
        await update.message.reply_text("❗ Instagram link yuboring")
        return

    await update.message.reply_text("⚡ Yuklanmoqda...")

    try:
        video_bytes = await asyncio.to_thread(get_video_bytes, url)
    except:
        await update.message.reply_text("❌ Video olinmadi")
        return

    sessions[user_id] = {"video": video_bytes}

    # 🔥 BU YERGA OVOZ QO‘SHILDI
    keyboard = [[
        InlineKeyboardButton("🔊 Video ovozi", callback_data="audio"),
        InlineKeyboardButton("🎵 Musiqani topish", callback_data="music")
    ]]

    video_bytes.seek(0)

    await update.message.reply_document(
        document=video_bytes,
        filename="video.mp4",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ================= BUTTON =================
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    if user_id not in sessions:
        await query.message.reply_text("❌ Video yo‘q")
        return

    video_bytes = sessions[user_id]["video"]

    # 🔊 AUDIO (YANGI QO‘SHILDI)
    if query.data == "audio":
        await query.message.reply_text("⏳ Ovoz olinmoqda...")

        video_bytes.seek(0)

        import tempfile
        import subprocess

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_video:
            temp_video.write(video_bytes.read())
            video_path = temp_video.name

        audio_path = video_path.replace(".mp4", ".mp3")

        subprocess.run([
            "ffmpeg", "-i", video_path,
            "-q:a", "0", "-map", "a",
            audio_path, "-y"
        ])

        if os.path.exists(audio_path):
            with open(audio_path, "rb") as f:
                await query.message.reply_audio(f)

    # 🎵 MUSIC
    elif query.data == "music":
        await query.message.reply_text("🎧 Qidirilmoqda...")

        shazam = Shazam()

        video_bytes.seek(0)
        result = await shazam.recognize(video_bytes.read())

        track = result.get("track")

        if not track:
            await query.message.reply_text("❌ Musiqa topilmadi")
            return

        title = track.get("title")
        artist = track.get("subtitle")

        await query.message.reply_text(f"🎵 Musiqa topildi:\n{artist} - {title}")

        def search(q):
            with yt_dlp.YoutubeDL({"quiet": True}) as ydl:
                data = ydl.extract_info(f"ytsearch10:{q}", download=False)
                return data.get("entries", [])

        results = await asyncio.to_thread(search, f"{artist} {title}")

        if not results:
            await query.message.reply_text("❌ Natija topilmadi")
            return

        text = ""
        buttons = []
        row = []

        for i, v in enumerate(results):
            duration = v.get("duration") or 0
            m = duration // 60
            s = duration % 60

            text += f"{i+1}. {v['title']} ({m}:{str(s).zfill(2)})\n"

            row.append(InlineKeyboardButton(str(i+1), callback_data=f"dl_{i}"))

            if len(row) == 5:
                buttons.append(row)
                row = []

        if row:
            buttons.append(row)

        sessions[user_id]["results"] = results

        await query.message.reply_text(
            text,
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    # 🔘 DOWNLOAD MUSIC
    elif query.data.startswith("dl_"):
        index = int(query.data.split("_")[1])

        results = sessions[user_id].get("results")

        if not results:
            await query.message.reply_text("❌ Natija yo‘q")
            return

        selected = results[index]
        url = selected.get("webpage_url")

        await query.message.reply_text("⬇️ Yuklanmoqda...")

        def download_audio():
            ydl_opts = {
                "format": "bestaudio",
                "quiet": True,
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3"
                }]
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return ydl.prepare_filename(info).replace(".webm", ".mp3")

        file = await asyncio.to_thread(download_audio)

        if os.path.exists(file):
            with open(file, "rb") as f:
                await query.message.reply_audio(
                    audio=f,
                    title=selected.get("title"),
                    performer=selected.get("uploader", "Unknown")
                )

# ================= MAIN =================
def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT, get_video))
    app.add_handler(CallbackQueryHandler(buttons))

    print("Bot ishga tushdi...")
    app.run_polling()

if __name__ == "__main__":
    main()