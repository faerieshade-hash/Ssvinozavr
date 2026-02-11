#!/usr/bin/env python3
"""
Maksimka’s Calorie‑Deficit Bot
"""

import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

# --------------------------------------------------------------
# Logging (helps you see what went wrong when the bot misbehaves)
# --------------------------------------------------------------
# 1️⃣ Grab a logger that’s tied to this module’s name.
name = 'Maksimka'
logger = logging.getLogger(name)   # <-- correct spelling, correct case
# 2️⃣ (Optional) Give it a nice, human‑readable format if you haven’t configured logging elsewhere.
if not logger.handlers:                # avoid adding duplicate handlers on reloads
    handler = logging.StreamHandler()  # prints to stdout / the console
    handler.setLevel(logging.DEBUG)    # show everything for our demo
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(name)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)


# --------------------------------------------------------------
# Conversation states (internal enum)
# --------------------------------------------------------------
(
    ASK_WEIGHT,
    ASK_HEIGHT,
    ASK_AGE,
    ASK_GENDER,
    ASK_ACTIVITY,
    ASK_DEFICIT,
) = range(6)

# --------------------------------------------------------------
# Helper maths – BMR & activity factors
# --------------------------------------------------------------
def bmr_mifflin_st_jeor(weight_kg, height_cm, age, gender):
    """Mifflin‑St Jeor equation (the gold‑standard)."""
    s = 5 if gender.lower() == "male" else -161
    return 10 * weight_kg + 6.25 * height_cm - 5 * age + s

ACTIVITY_FACTORS = {
    "sedentary (little or no exercise)": 1.2,
    "light (1‑3 days/week)": 1.375,
    "moderate (3‑5 days/week)": 1.55,
    "active (6‑7 days/week)": 1.725,
    "very active (hard exercise daily)": 1.9,
}

# --------------------------------------------------------------
# /start – greeting
# --------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Hey {update.effective_user.first_name}! 👋\n"
        "I’m your personal calorie‑deficit whisperer. I’ll ask you a few boring numbers, then tell you how many calories you should eat to lose weight.\n"
        "If math makes you cry, just type /cancel anytime.\n\n"
        "Start the data collection with /setinfo."
    )
    return ConversationHandler.END

# --------------------------------------------------------------
# /setinfo – conversation to gather user data
# --------------------------------------------------------------
async def setinfo_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Your weight in kilograms? (e.g., 73)")
    return ASK_WEIGHT

async def ask_weight(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        w = float(update.message.text)
        if w <= 0: raise ValueError()
        context.user_data["weight"] = w
    except ValueError:
        await update.message.reply_text("Give me a *positive* number for weight.", parse_mode="Markdown")
        return ASK_WEIGHT
    await update.message.reply_text("Height in centimeters? (e.g., 175)")
    return ASK_HEIGHT

async def ask_height(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        h = float(update.message.text)
        if h <= 0: raise ValueError()
        context.user_data["height"] = h
    except ValueError:
        await update.message.reply_text("Enter a sensible height in cm.", parse_mode="Markdown")
        return ASK_HEIGHT
    await update.message.reply_text("Age in years?")
    return ASK_AGE

async def ask_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        a = int(update.message.text)
        if a <= 0: raise ValueError()
        context.user_data["age"] = a
    except ValueError:
        await update.message.reply_text("Age must be a positive integer.", parse_mode="Markdown")
        return ASK_AGE
    gender_kb = ReplyKeyboardMarkup(
        [[KeyboardButton("Male")], [KeyboardButton("Female")]],
        one_time_keyboard=True,
        resize_keyboard=True,
    )
    await update.message.reply_text("gender?", reply_markup=gender_kb)
    return ASK_GENDER
    
async def ask_gender(update: Update, context: ContextTypes.DEFAULT_TYPE):
    g = update.message.text.lower()
    
    context.user_data["gender"] = g
    activity_kb = ReplyKeyboardMarkup(
    [[KeyboardButton(k)] for k in ACTIVITY_FACTORS.keys()],
    one_time_keyboard=True,
    resize_keyboard=True,
    )
    await update.message.reply_text(
    "How active are you? Choose the description that best fits your lifestyle.",
    reply_markup=activity_kb,)
    return ASK_ACTIVITY

async def ask_activity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    act = update.message.text
    if act not in ACTIVITY_FACTORS:
        await update.message.reply_text("Please select one of the offered options.")
        return ASK_ACTIVITY
    context.user_data["activity"] = act
    await update.message.reply_text(
        "Now, tell me the *daily* calorie deficit you want (e.g., 300, 500, 750). "
        "Higher deficit = faster weight loss, but also higher chance of turning into a zombie.",
        parse_mode="Markdown",
    )
    return ASK_DEFICIT

async def ask_deficit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        d = int(update.message.text)
        if d <= 0: raise ValueError()
        context.user_data["deficit"] = d
    except ValueError:
        await update.message.reply_text("Enter a positive integer for the deficit (calories per day).")
        return ASK_DEFICIT
    await update.message.reply_text(
        "All set! 🎉\nRun /calc to see your target calories, or /reset to start over."
    )
    return ConversationHandler.END

# --------------------------------------------------------------
# /calc – compute and display the result
# --------------------------------------------------------------
async def calc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = context.user_data
    missing = [k for k in ("weight","height","age","gender","activity","deficit") if k not in data]
    if missing:
        await update.message.reply_text(
            f"You haven’t given me enough info yet. Missing: {', '.join(missing)}.\n"
            "Run /setinfo to fill the gaps."
        )
        return
    bmr = bmr_mifflin_st_jeor(data["weight"], data["height"], data["age"], data["gender"])
    tdee = bmr * ACTIVITY_FACTORS[data["activity"]]
    target = max(tdee - data["deficit"], 1200)  # safety floor
    await update.message.reply_text(
        f"🔢 Your numbers\n"
        f"- BMR (basal metabolic rate): {bmr:.0f} kcal/day\n"
        f"- TDEE (total daily energy expenditure): {tdee:.0f} kcal/day\n"
        f"- Desired deficit: {data['deficit']} kcal/day\n\n"
        f"➡️ Target daily intake: *{target:.0f} kcal*\n"
        "These are estimates – if you feel like a ravenous wolf, adjust accordingly.",
        parse_mode="Markdown",
    )

# --------------------------------------------------------------
# /reset – clear stored data
# --------------------------------------------------------------
async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("All your personal data has been wiped. Fresh start! ✨")

# --------------------------------------------------------------
# /cancel – abort a conversation
# --------------------------------------------------------------
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Conversation cancelled. Use /setinfo again whenever you feel like it.")
    return ConversationHandler.END

# --------------------------------------------------------------
# Main entry point – glue everything together
# --------------------------------------------------------------
def main():
    # 👉 Replace THIS with the token you copied from BotFather
    token = "8209562769:AAG-Criywfck605tsG5Z34HZ7zBZpsNXXmE"

    app = ApplicationBuilder().token(token).build()
    # Conversation handler for /setinfo
    conv = ConversationHandler(
        entry_points=[CommandHandler("setinfo", setinfo_start)],
        states={
            ASK_WEIGHT: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_weight)],
            ASK_HEIGHT: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_height)],
            ASK_AGE:    [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_age)],
            ASK_GENDER: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_gender)],
            ASK_ACTIVITY:[MessageHandler(filters.TEXT & ~filters.COMMAND, ask_activity)],
            ASK_DEFICIT:[MessageHandler(filters.TEXT & ~filters.COMMAND, ask_deficit)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Register all commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv)
    app.add_handler(CommandHandler("calc", calc))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("cancel", cancel))

    print("🚀 Bot is alive! Press Ctrl+C to stop.")
    app.run_polling()

if name == "Maksimka":
    main()