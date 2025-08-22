#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import logging
from datetime import datetime, timedelta
from telegram import (
    Update, InlineKeyboardButton,
    InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# ========================
# CONFIG VIA ENV VARS
# ========================
BOT_TOKEN = os.getenv("BOT_TOKEN")  # required
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # required
GROUP_USERNAME = os.getenv("GROUP_USERNAME", "NaijaAdsSubmission")  # without https://t.me/, e.g., NaijaAdsSubmission

# Optional constants (can hardcode safely)
BUYER_CHANNEL = "https://t.me/NaijaAdsMarket"
SUPPORT_LINK = "https://wa.me/2347079669145?text=Hello%20I%20need%20support%20please"

BANK_NAME = "GTBANK"
ACCOUNT_NAME = "FRANCIS OLUSI"
ACCOUNT_NUMBER = "0127859597"

INVITE_LINK_TTL_SECONDS = 5 * 60  # 5 minutes

# ========================
# LOGGING
# ========================
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


def main_menu_inline() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👤 Buyer", callback_data="buyer")],
        [InlineKeyboardButton("💼 Seller", callback_data="seller")],
        [InlineKeyboardButton("🆘 Support", url=SUPPORT_LINK)]
    ])


def plans_inline_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("1 Month - ₦1,000", callback_data="plan:1m:1000")],
        [InlineKeyboardButton("6 Months - ₦6,000", callback_data="plan:6m:6000")],
        [InlineKeyboardButton("12 Months - ₦12,000", callback_data="plan:12m:12000")]
    ])


def admin_approval_markup(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Approve", callback_data=f"approve:{user_id}"),
        InlineKeyboardButton("❌ Reject", callback_data=f"reject:{user_id}")
    ]])


def safe_username(u) -> str:
    if u.username:
        return f"@{u.username}"
    name = (u.full_name or "").strip()
    return name if name else f"id:{u.id}"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome to *Naija Ads Market Bot*.\nChoose an option:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=main_menu_inline()
    )
    context.user_data.clear()


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()

    if context.user_data.get("awaiting_referral"):
        context.user_data["referral_name"] = text
        context.user_data["awaiting_referral"] = False
        context.user_data["awaiting_proof"] = True
        await update.message.reply_text(
            "✅ Referral name saved.\n\n📸 Now *upload your payment screenshot* here.\n"
            "⏳ Confirmation takes about *30 minutes*.",
            parse_mode=ParseMode.MARKDOWN
        )
        return

    if text.lower() in ("menu", "main", "main menu", "/menu"):
        await update.message.reply_text(
            "Main menu:",
            reply_markup=main_menu_inline()
        )
        return

    await update.message.reply_text("Please use the buttons below:", reply_markup=main_menu_inline())


async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "buyer":
        await query.message.reply_text(f"🛒 Visit our channel:\n{BUYER_CHANNEL}", disable_web_page_preview=True)

    elif query.data == "seller":
        await query.message.reply_text("💼 Choose your seller plan:", reply_markup=plans_inline_markup())


async def plan_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    try:
        _, plan_label, amount_str = (query.data or "").split(":")
    except ValueError:
        await query.message.reply_text("Something went wrong. Please choose a plan again.")
        return

    context.user_data["selected_plan"] = {"label": plan_label, "amount": amount_str}

    bank_msg = (
        "🏦 *Bank Transfer Details*\n"
        f"*BANK NAME:* {BANK_NAME}\n"
        f"*ACCOUNT NAME:* {ACCOUNT_NAME}\n"
        f"*ACCOUNT NUMBER:* {ACCOUNT_NUMBER}\n\n"
        "After payment:\n"
        "1) Type your *referral name* here (the person who invited you)\n"
        "2) Then *upload your payment screenshot*\n\n"
        "⏳ Confirmation duration: *30 minutes*"
    )
    await query.message.reply_text(bank_msg, parse_mode=ParseMode.MARKDOWN)

    context.user_data["awaiting_referral"] = True
    context.user_data["awaiting_proof"] = False


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_proof"):
        return

    user = update.message.from_user
    user_id = user.id
    uname = safe_username(user)
    plan = context.user_data.get("selected_plan", {})
    referral = context.user_data.get("referral_name", "Not provided")

    caption = (
        "💳 *Payment Proof Submitted*\n"
        f"*User:* {uname} (id: {user_id})\n"
        f"*Plan:* {plan.get('label', '?')} — ₦{plan.get('amount', '?')}\n"
        f"*Referral:* {referral}"
    )

    photo = update.message.photo[-1]
    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=photo.file_id,
        caption=caption,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=admin_approval_markup(user_id),
    )

    await update.message.reply_text(
        "✅ Screenshot received.\nPlease wait while the admin confirms your payment."
    )
    context.user_data["awaiting_proof"] = False


async def admin_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data or ""
    actor_id = query.from_user.id

    if actor_id != ADMIN_ID:
        await query.answer("Only the admin can do this.", show_alert=True)
        return

    try:
        action, raw_user_id = data.split(":")
        target_user_id = int(raw_user_id)
    except Exception:
        await query.answer("Invalid action.")
        return

    if action == "approve":
        try:
            expire_ts = int((datetime.utcnow() + timedelta(seconds=INVITE_LINK_TTL_SECONDS)).timestamp())
            invite = await context.bot.create_chat_invite_link(
                chat_id=f"@{GROUP_USERNAME}",
                expire_date=expire_ts,
                member_limit=1,
            )
            link = invite.invite_link

            await context.bot.send_message(
                chat_id=target_user_id,
                text=(
                    "✅ *Payment confirmed!*\n\n"
                    "Here is your *private, one-time* access link:\n"
                    f"{link}\n\n"
                    "⚠️ The link expires in a few minutes and can be used once."
                ),
                parse_mode=ParseMode.MARKDOWN,
                disable_web_page_preview=True,
            )
            try:
                await query.edit_message_caption("✅ Approved — One-time link sent.")
            except Exception:
                pass

            await query.answer("Approved and link sent.")
        except Exception as e:
            logging.exception("Invite link error: %s", e)
            await query.answer("Could not create invite link. Is the bot an admin in the group?", show_alert=True)

    elif action == "reject":
        try:
            await context.bot.send_message(
                chat_id=target_user_id,
                text="❌ Payment could not be confirmed. Please try again or use Support."
            )
        except Exception:
            pass
        try:
            await query.edit_message_caption("❌ Rejected — User notified.")
        except Exception:
            pass
        await query.answer("Rejected.")


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("I didn’t understand that. Use the buttons below:", reply_markup=main_menu_inline())


def main():
    if not BOT_TOKEN or not ADMIN_ID:
        raise RuntimeError("BOT_TOKEN and ADMIN_ID environment variables are required.")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(main_menu, pattern=r"^(buyer|seller)$"))
    app.add_handler(CallbackQueryHandler(plan_selected, pattern=r"^plan:"))
    app.add_handler(CallbackQueryHandler(admin_decision, pattern=r"^(approve|reject):"))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.COMMAND | filters.ALL, unknown))

    print("🤖 Bot is running…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
