import os
import json
import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from dotenv import load_dotenv

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

load_dotenv()

# File to store the current score
SCORE_FILE = "score.json"
USERS_FILE = "users.json"

# Thresholds
THRESHOLD_POSITIVE = 150
THRESHOLD_NEGATIVE = -150

# Person names
PERSON_1_NAME = "Ангелина"
PERSON_2_NAME = "Паша"


def load_score():
    """Загрузить текущий счет из файла"""
    if os.path.exists(SCORE_FILE):
        with open(SCORE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('score', 0), data.get('history', [])
    return 0, []


def save_score(score, history):
    """Сохранить текущий счет в файл"""
    try:
        with open(SCORE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'score': score, 'history': history}, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Error saving score: {e}", exc_info=True)


def load_users():
    """Загрузить список chat_id всех пользователей"""
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('chat_ids', [])
    return []


def save_user_chat_id(chat_id):
    """Сохранить chat_id пользователя в список"""
    chat_ids = load_users()
    
    if chat_id not in chat_ids:
        chat_ids.append(chat_id)
        
        with open(USERS_FILE, 'w', encoding='utf-8') as f:
            json.dump({
                'chat_ids': chat_ids
            }, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved new user chat_id: {chat_id}")
    
    return chat_ids


async def send_status_to_all_users(context: ContextTypes.DEFAULT_TYPE, new_score, winner, points, sender_chat_id):
    """Отправить статус всем зарегистрированным пользователям"""
    chat_ids = load_users()
    
    # Формируем сообщение со статусом
    status_message = f"📊 Обновление статуса\n\n"
    status_message += f"{winner} получил(а) {points} баллов.\n\n"
    
    # Определяем, на чьей стороне перевес
    if new_score > 0:
        advantage = PERSON_1_NAME
    elif new_score < 0:
        advantage = PERSON_2_NAME
    else:
        advantage = "ничья"
    
    status_message += f"Текущий счет: {new_score} в пользу {advantage}\n\n"
    
    # Показываем статус порогов
    if new_score >= THRESHOLD_POSITIVE:
        status_message += f"⚠️ Порог достигнут! {PERSON_2_NAME} должен заплатить штраф.\n"
    elif new_score <= THRESHOLD_NEGATIVE:
        status_message += f"⚠️ Порог достигнут! {PERSON_1_NAME} должна заплатить штраф.\n"
    
    # Отправляем уведомления всем пользователям, кроме того, кто зарегистрировал баллы
    for chat_id in chat_ids:
        if chat_id != sender_chat_id:  # Не отправляем тому, кто зарегистрировал
            try:
                await context.bot.send_message(chat_id=chat_id, text=status_message)
                logger.info(f"Sent status update to chat_id: {chat_id}")
            except Exception as e:
                logger.error(f"Error sending status to chat_id {chat_id}: {e}", exc_info=True)


def create_points_keyboard():
    """Создать клавиатуру с кнопками баллов от 5 до 100"""
    keyboard = []
    # Создаем кнопки от 5 до 100 с шагом 5, по 5 в ряду
    buttons = []
    for i in range(5, 101, 5):
        buttons.append(InlineKeyboardButton(f"{i}", callback_data=f"points_{i}"))
        if len(buttons) == 5:
            keyboard.append(buttons)
            buttons = []
    if buttons:  # Добавляем оставшиеся кнопки, если есть
        keyboard.append(buttons)
    return InlineKeyboardMarkup(keyboard)


def create_person_keyboard(points):
    """Создать клавиатуру для выбора человека"""
    keyboard = [
        [
            InlineKeyboardButton(f"{PERSON_1_NAME}", callback_data=f"person_1_{points}"),
            InlineKeyboardButton(f"{PERSON_2_NAME}", callback_data=f"person_2_{points}")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправить сообщение при команде /start"""
    try:
        chat_id = update.effective_user.id
        logger.info(f"Received /start command from user {chat_id}")
        
        # Сохраняем chat_id пользователя (если еще не сохранен)
        chat_ids = load_users()
        if chat_id not in chat_ids:
            save_user_chat_id(chat_id)
            await update.message.reply_text("✅ Вы зарегистрированы! Теперь будете получать уведомления о баллах.")
        
        score, _ = load_score()
        
        welcome_message = (
            f"🏠 Бот для подсчета баллов\n\n"
            f"Текущий счет: {score}\n\n"
            f"Используйте кнопки ниже, чтобы зарегистрировать баллы!\n"
            f"Вы можете регистрировать баллы за любого из участников."
        )
        
        keyboard = create_points_keyboard()
        await update.message.reply_text(welcome_message, reply_markup=keyboard)
        logger.info("Sent welcome message")
    except Exception as e:
        logger.error(f"Error in start command: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data.startswith("points_"):
        # Пользователь выбрал количество баллов
        points = int(data.split("_")[1])
        message = f"Выберите, кто получил {points} баллов:"
        keyboard = create_person_keyboard(points)
        await query.edit_message_text(message, reply_markup=keyboard)
        
    elif data.startswith("person_"):
        # Пользователь выбрал человека
        parts = data.split("_")
        person_num = int(parts[1])
        points = int(parts[2])
        
        # Сохраняем chat_id пользователя, который регистрирует баллы
        current_chat_id = query.from_user.id
        save_user_chat_id(current_chat_id)  # Сохраняем пользователя, если еще не сохранен
        
        score, history = load_score()
        
        if person_num == 1:
            # Ангелина - добавляем баллы
            new_score = score + points
            person_name = PERSON_1_NAME
            action = 'add'
            winner = PERSON_1_NAME  # Ангелина побеждает
        else:
            # Паша - вычитаем баллы
            new_score = score - points
            person_name = PERSON_2_NAME
            action = 'subtract'
            winner = PERSON_2_NAME  # Паша побеждает
        
        # Добавляем в историю
        history.append({
            'timestamp': datetime.now().isoformat(),
            'action': action,
            'points': points,
            'old_score': score,
            'new_score': new_score,
            'person': person_name,
            'winner': winner
        })
        
        # Оставляем только последние 50 записей
        history = history[-50:]
        
        save_score(new_score, history)
        
        # Формируем сообщение
        message = f"{winner} получает {points} баллов.\n\n"
        # Определяем, на чьей стороне перевес
        if new_score > 0:
            advantage = PERSON_1_NAME  # Ангелина впереди
        elif new_score < 0:
            advantage = PERSON_2_NAME  # Паша впереди
        else:
            advantage = "ничья"
        message += f"Счет: {new_score} в пользу {advantage}"
        
        # Проверяем пороги
        if new_score >= THRESHOLD_POSITIVE:
            message += f"\n\n⚠️ ВНИМАНИЕ: Счет достиг {THRESHOLD_POSITIVE}!\n"
            message += f"💰 {PERSON_2_NAME} должен заплатить штраф!"
        elif new_score <= THRESHOLD_NEGATIVE:
            message += f"\n\n⚠️ ВНИМАНИЕ: Счет достиг {THRESHOLD_NEGATIVE}!\n"
            message += f"💰 {PERSON_1_NAME} должна заплатить штраф!"
        
        message += f"\n\nВыберите количество баллов для следующей записи:"
        
        keyboard = create_points_keyboard()
        await query.edit_message_text(message, reply_markup=keyboard)
        
        # Отправляем статус всем пользователям (кроме того, кто зарегистрировал)
        await send_status_to_all_users(context, new_score, winner, points, current_chat_id)


async def show_score(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать текущий счет"""
    try:
        score, history = load_score()
        
        message = f"Текущий счет: {score}\n\n"
        
        # Показываем статус
        if score >= THRESHOLD_POSITIVE:
            message += f"⚠️ Порог достигнут! {PERSON_2_NAME} должна заплатить штраф.\n\n"
        elif score <= THRESHOLD_NEGATIVE:
            message += f"⚠️ Порог достигнут! {PERSON_1_NAME} должен заплатить штраф.\n\n"
        else:
            remaining_pos = THRESHOLD_POSITIVE - score
            remaining_neg = abs(THRESHOLD_NEGATIVE - score)
            message += f"Баллов до штрафа {PERSON_2_NAME}: {remaining_pos}\n"
            message += f"Баллов до штрафа {PERSON_1_NAME}: {remaining_neg}\n\n"
        
        # Показываем недавнюю историю
        if history:
            message += "Последняя активность:\n"
            for entry in history[-5:]:
                # Определяем победителя: если action == 'add', то Паша побеждает, иначе Ангелина
                if 'winner' in entry:
                    winner = entry['winner']
                else:
                    winner = PERSON_1_NAME if entry['action'] == 'add' else PERSON_2_NAME
                timestamp = datetime.fromisoformat(entry['timestamp']).strftime("%H:%M")
                message += f"{winner} побеждает: {entry['points']} баллов ({timestamp})\n"
        
        keyboard = create_points_keyboard()
        await update.message.reply_text(message, reply_markup=keyboard)
    except Exception as e:
        logger.error(f"Error in show_score: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def show_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать полную историю"""
    try:
        score, history = load_score()
        
        if not history:
            await update.message.reply_text("История пока пуста!")
            return
        
        message = f"📜 История (Последние {len(history)} записей):\n\n"
        
        for entry in history[-20:]:  # Показываем последние 20 записей
            # Определяем победителя: если action == 'add', то Паша побеждает, иначе Ангелина
            if 'winner' in entry:
                winner = entry['winner']
            else:
                winner = PERSON_1_NAME if entry['action'] == 'add' else PERSON_2_NAME
            timestamp = datetime.fromisoformat(entry['timestamp']).strftime("%d.%m.%Y %H:%M")
            message += f"   Счет: {entry['new_score']} в пользу {winner}\n"
            message += f"   {timestamp}\n\n"
        
        await update.message.reply_text(message)
    except Exception as e:
        logger.error(f"Error in show_history: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def reset_score(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Сбросить счет до 0"""
    try:
        save_score(0, [])
        message = "✅ Счет сброшен до 0!"
        keyboard = create_points_keyboard()
        await update.message.reply_text(message, reply_markup=keyboard)
    except Exception as e:
        logger.error(f"Error in reset_score: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def add_points_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /add для обратной совместимости"""
    keyboard = create_points_keyboard()
    await update.message.reply_text("Выберите количество баллов:", reply_markup=keyboard)


def main():
    """Запустить бота"""
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    
    if not token:
        logger.error("TELEGRAM_BOT_TOKEN not found in environment variables!")
        print("ОШИБКА: TELEGRAM_BOT_TOKEN не найден в переменных окружения!")
        print("Пожалуйста, создайте файл .env с: TELEGRAM_BOT_TOKEN=your_token_here")
        return
    
    logger.info("Starting bot...")
    
    try:
        # Создаем приложение
        application = Application.builder().token(token).build()
        
        # Регистрируем обработчики
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("score", show_score))
        application.add_handler(CommandHandler("history", show_history))
        application.add_handler(CommandHandler("reset", reset_score))
        application.add_handler(CommandHandler("add", add_points_command))
        application.add_handler(CallbackQueryHandler(button_handler))
        
        # Запускаем бота
        logger.info("Bot is running and polling for updates...")
        print("Бот запущен...")
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except Exception as e:
        logger.error(f"Error starting bot: {e}", exc_info=True)
        print(f"ОШИБКА: {e}")


if __name__ == '__main__':
    main()
