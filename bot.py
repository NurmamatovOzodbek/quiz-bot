import asyncio
import re
from docx import Document
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

# Bot tokeningizni kiriting
BOT_TOKEN = "8970286738:AAFqoD2Gm4BCa8KATd4smi5wwvXmvlMg4Tk"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Testlarni saqlash uchun lug'at
user_quizzes = {}

def parse_docx(file_path):
    """Word (.docx) fayldan savollarni ajratib olish funksiyasi"""
    doc = Document(file_path)
    text = "\n".join([p.text.strip() for p in doc.paragraphs if p.text.strip()])
    return parse_text(text)

def parse_text(text):
    """Matn ko'rinishidagi testlarni parse qilish"""
    raw_blocks = re.split(r'\n(?=\d+\.\s*)', text)
    quizzes = []

    for block in raw_blocks:
        lines = [line.strip() for line in block.split('\n') if line.strip()]
        if not lines:
            continue

        question = ""
        options = {}
        correct_answer_key = None
        explanation = ""

        for line in lines:
            # Savol matni
            if re.match(r'^\d+\.\s*', line):
                question = line
            # Variantlar A), Б), В), Г)
            elif re.match(r'^[А-ЯA-Za-z]\)\s*', line):
                key = line[0].upper()
                options[key] = line
            # To'g'ri javob
            elif line.lower().startswith("to'g'ri javob:") or line.lower().startswith("to'g'me javob:"):
                match = re.search(r'([А-ЯA-Za-z])\)', line)
                if match:
                    correct_answer_key = match.group(1).upper()
            # Izoh
            elif line.lower().startswith("izoh:"):
                explanation = line.replace("Izoh:", "").replace("izoh:", "").strip()

        if question and options and correct_answer_key:
            quizzes.append({
                "question": question,
                "options": options,
                "correct": correct_answer_key,
                "explanation": explanation
            })

    return quizzes

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        "Assalomu alaykum! Test faylini (.docx Word formatida) yuboring, "
        "men sizga quiz qilib beraman."
    )

@dp.message(F.document)
async def handle_document(message: types.Message):
    if not message.document.file_name.endswith('.docx'):
        await message.answer("Iltimos, faqat `.docx` (Word) formatidagi fayl yuboring.")
        return

    file = await bot.get_file(message.document.file_id)
    file_path = f"temp_{message.from_user.id}.docx"
    await bot.download_file(file.file_path, file_path)

    quizzes = parse_docx(file_path)

    if not quizzes:
        await message.answer("Fayldan savollar topilmadi. Format to'g'riligini tekshiring.")
        return

    user_quizzes[message.from_user.id] = {
        "quizzes": quizzes,
        "current_index": 0,
        "score": 0
    }

    await send_quiz_question(message.chat.id, message.from_user.id)

async def send_quiz_question(chat_id: int, user_id: int):
    data = user_quizzes.get(user_id)
    if not data:
        return

    idx = data["current_index"]
    quizzes = data["quizzes"]

    if idx >= len(quizzes):
        await bot.send_message(
            chat_id,
            f"🎉 **Test yakunlandi!**\nNatijangiz: {data['score']} / {len(quizzes)}",
            parse_mode="Markdown"
        )
        del user_quizzes[user_id]
        return

    q = quizzes[idx]

    # Tugmalarni bir ustun qilib joylashtirish
    buttons = []
    for key, text in q["options"].items():
        buttons.append([InlineKeyboardButton(text=text, callback_data=f"ans_{key}")])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

    await bot.send_message(
        chat_id,
        f"**Savol {idx + 1}/{len(quizzes)}**\n\n{q['question']}",
        reply_markup=kb,
        parse_mode="Markdown"
    )

@dp.callback_query(F.data.startswith("ans_"))
async def handle_answer(callback: CallbackQuery):
    user_id = callback.from_user.id
    data = user_quizzes.get(user_id)

    if not data:
        await callback.answer("Test topilmadi. Qaytadan boshlang.", show_alert=True)
        return

    idx = data["current_index"]
    q = data["quizzes"][idx]
    selected_option = callback.data.split("_")[1]

    # Kirill va Lotin harflarini moslashtirish
    char_map = {'Б': 'Б', 'B': 'Б', 'А': 'А', 'A': 'А', 'В': 'В', 'V': 'В', 'Г': 'Г', 'G': 'Г'}

    selected = char_map.get(selected_option, selected_option)
    correct = char_map.get(q["correct"], q["correct"])

    # To'g'ri javobning to'liq matnini olish
    correct_text = q["options"].get(correct, q["options"].get(q["correct"], correct))

    if selected == correct:
        data["score"] += 1
        res_text = f"✅ **To'g'ri javob:** {correct_text}"
    else:
        res_text = f"❌ **Noto'g'ri!**\nTo'g'ri javob: **{correct_text}**"

    if q["explanation"]:
        res_text += f"\n\n💡 **Izoh:** {q['explanation']}"

    await callback.message.edit_text(
        f"{q['question']}\n\n{res_text}",
        parse_mode="Markdown"
    )

    data["current_index"] += 1
    await asyncio.sleep(2)  # Foydalanuvchi javob va izohni o'qib olishi uchun 2 soniya kutiladi
    await send_quiz_question(callback.message.chat.id, user_id)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())