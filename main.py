import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, InlineQueryResultArticle, InputTextMessageContent
from flask import Flask
from threading import Thread
import os
import random
import psycopg2 # مكتبة الاتصال بـ Supabase

# 1. ضع التوكن الخاص بك هنا
TOKEN = "8701480294:AAGQcV57JiWjhmwNWRoKBwn2V2t9qGH63Xo"
bot = telebot.TeleBot(TOKEN)

# 2. ضع رابط قاعدة بيانات Supabase الذي نسخته هنا (تأكد من كتابة باسورك فيه)
DATABASE_URL = "رابط_قاعدة_بيانات_SUPABASE_هنا"

# ==========================================
# الاتصال بقاعدة البيانات السحابية
# ==========================================
def get_db_connection():
    return psycopg2.connect(DATABASE_URL)

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id BIGINT PRIMARY KEY,
            username TEXT,
            score INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    cursor.close()
    conn.close()

def add_score(user_id, username, points):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO users (user_id, username, score)
        VALUES (%s, %s, %s)
        ON CONFLICT(user_id) DO UPDATE SET score = users.score + EXCLUDED.score, username = EXCLUDED.username
    ''', (user_id, username, points))
    conn.commit()
    cursor.close()
    conn.close()

def get_leaderboard():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username, score FROM users ORDER BY score DESC LIMIT 10")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    
    if not rows:
        return "🏆 لا توجد نقاط مسجلة حتى الآن! كن أول من يلعب."
    
    leaderboard_text = "🏆 **لوحة صدارة الأبطال السحابية** 🏆\n\n"
    medals = ["🥇", "🥈", "🥉"]
    for i, row in enumerate(rows):
        medal = medals[i] if i < 3 else f"{i+1}."
        leaderboard_text += f"{medal} {row[0]} ➖ {row[1]} نقطة\n"
    return leaderboard_text

# تهيئة قاعدة البيانات السحابية عند بدء التشغيل
init_db()

# ==========================================
# خادم الويب المصغر (مطلوب لمنصة Render)
# ==========================================
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running online on Render with Supabase!"

def run():
    port = int(os.environ.get('PORT', 8080))
    app.run(host="0.0.0.0", port=port)

def keep_alive():
    t = Thread(target=run)
    t.start()

# ==========================================
# أوامر البوت الأساسية في الخاص
# ==========================================
@bot.message_handler(commands=['start'])
def send_welcome(message):
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🤖 تفاصيل البوت", callback_data="about"))
    bot.reply_to(message, "مرحباً بك! أنا مساعد الألعاب الخاص بك.\n\nقم بكتابة معرف البوت في أي قناة أو مجموعة متبوعاً بمسافة للعب الشطرنج أو الجوكر ومتابعة النقاط دون الحاجة لرفعي أدمن! 🎮", reply_markup=markup)

# ==========================================
# وضع الإنلاين للعمل في القنوات
# ==========================================
@bot.inline_handler(lambda query: len(query.query) >= 0)
def inline_query(query):
    try:
        # 1. لعبة الشطرنج
        chess_markup = InlineKeyboardMarkup()
        chess_markup.add(InlineKeyboardButton("♟️ ابدأ تحدي الشطرنج", callback_data="start_chess"))
        game_chess = InlineQueryResultArticle(
            id='chess_1',
            title='👑 لعبة الشطرنج (Chess)',
            description='ابدأ مباراة شطرنج تفاعلية في القناة (+5 نقاط للفائز)',
            input_message_content=InputTextMessageContent('♔ تـم بـدء تـحـدي الـشـطـرنـج! 👑\n\nاضغط على الزر أدناه لبدء اللعب.'),
            reply_markup=chess_markup
        )
        
        # 2. لعبة الجوكر
        joker_markup = InlineKeyboardMarkup()
        joker_markup.add(InlineKeyboardButton("🃏 اسحب كرت الجوكر", callback_data="draw_joker"))
        game_joker = InlineQueryResultArticle(
            id='joker_1',
            title='🃏 لعبة الجوكر والورق',
            description='ابحث عن الجوكر واربح نقاط (+10 نقاط للجوكر)',
            input_message_content=InputTextMessageContent('🃏 تـم بـدء تـحـدي الـجـوكـر والـورق! ♦️♣️\n\nاضغط على الزر أدناه لسحب كرتك ومعرفة حظك!'),
            reply_markup=joker_markup
        )

        # 3. لوحة الصدارة
        board_markup = InlineKeyboardMarkup()
        board_markup.add(InlineKeyboardButton("🔄 تحديث الترتيب", callback_data="refresh_leaderboard"))
        leaderboard_view = InlineQueryResultArticle(
            id='leaderboard_1',
            title='🏆 لوحة صدارة القناة',
            description='عرض ترتيب اللاعبين والنقاط بشكل دائم',
            input_message_content=InputTextMessageContent(get_leaderboard(), parse_mode="Markdown"),
            reply_markup=board_markup
        )

        bot.answer_inline_query(query.id, [game_chess, game_joker, leaderboard_view], cache_time=1)
    except Exception as e:
        print(f"Inline error: {e}")

# ==========================================
# أزرار التفاعل داخل القنوات
# ==========================================
@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    user_id = call.from_user.id
    user_name = call.from_user.first_name if call.from_user.first_name else "لاعب مجهول"

    if call.data == "start_chess":
        board = (
            "♜ ♞ ♝ ♛ ♚ ♝ ♞ ♜\n"
            "♙ ♙ ♙ ♙ ♙ ♙ ♙ ♙\n\n"
            f"👤 التحدي بدأ بواسطة: {user_name}\n"
            "اضغط لتسجيل نقلة الفوز:"
        )
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("👑 كش ملك وفوز! (+5 نقاط)", callback_data="chess_win"))
        bot.edit_message_text(text=board, inline_message_id=call.inline_message_id, reply_markup=markup)

    elif call.data == "chess_win":
        add_score(user_id, user_name, 5)
        result = f"🎉 مبروك للفائز: {user_name}\n🏆 حصل على +5 نقاط في الترتيب!"
        bot.edit_message_text(text=result, inline_message_id=call.inline_message_id)

    elif call.data == "draw_joker":
        cards = ["♥️ 7", "♣️ 9", "🃏 الـجـوكر الكـبـيـر!! 🃏", "♣️ جاك (J)"]
        player_card = random.choice(cards)
        result_text = f"👤 اللاعب: {user_name}\n🎲 سحب كرت: {player_card}\n\n"
        
        if "الجوكر" in player_card:
            add_score(user_id, user_name, 10)
            result_text += "🎉 ممتاز! لقد سحبت الجوكر وحصلت على +10 نقاط! 👑"
        else:
            add_score(user_id, user_name, 1)
            result_text += "⏱️ كرت عادي (حصلت على +1 نقطة للمحاولة)."

        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("🃏 اسحب كرت جديد", callback_data="draw_joker"))
        try:
            bot.edit_message_text(text=result_text, inline_message_id=call.inline_message_id, reply_markup=markup)
        except Exception:
            bot.answer_callback_query(call.id, f"كرتك هو: {player_card}")

    elif call.data == "refresh_leaderboard":
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("🔄 تحديث الترتيب", callback_data="refresh_leaderboard"))
        try:
            bot.edit_message_text(text=get_leaderboard(), inline_message_id=call.inline_message_id, reply_markup=markup, parse_mode="Markdown")
        except Exception:
            bot.answer_callback_query(call.id, "اللوحة محدثة بالفعل!")
            
    elif call.data == "about":
        bot.send_message(call.message.chat.id, "بوت ألعاب يعمل بنظام الإنلاين وقاعدة بيانات Supabase سحابية دائمية.")

if __name__ == "__main__":
    keep_alive()
    print("Bot is ready...")
    bot.infinity_polling()
