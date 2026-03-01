"""
Telegram Bot with Simple Referral System - Clean Version
"""

import os
import json
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from dotenv import load_dotenv
from luhn_validator import validate_card_data
from bot_instance import check_bot_instance, release_bot_lock
from nowpayments import process_nowpayments_payment, SUPPORTED_CRYPTOS
from simple_referral import generate_referral_link, process_referral_join, get_user_referrals, add_referral_bonus

# Load environment variables
load_dotenv()

# File to store user data
USER_DATA_FILE = "user_data.json"

def load_user_data():
    """Loads user data from JSON file"""
    try:
        if os.path.exists(USER_DATA_FILE):
            with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if data else {}
        return {}
    except Exception as e:
        print(f"Error loading data: {e}")
        return {}

def save_user_data(data):
    """Saves user data to JSON file"""
    try:
        with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving data: {e}")

def get_user_remaining_checks(user_id):
    """Gets remaining checks for a user"""
    user_data = load_user_data()
    user_id_str = str(user_id)
    
    if user_id_str not in user_data:
        # New user, give them 5 free checks
        user_data[user_id_str] = {
            'remaining_checks': 5,
            'total_checks': 0,
            'daily_reset': datetime.now().strftime('%Y-%m-%d'),
            'referrals': 0,
            'referral_code': f"REF_{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            'referred_by': None,
            'created_at': datetime.now().isoformat()
        }
        save_user_data(user_data)
    else:
        # Migrate existing users to new structure
        user = user_data[user_id_str]
        
        # Add missing fields with defaults
        if 'daily_reset' not in user:
            user['daily_reset'] = datetime.now().strftime('%Y-%m-%d')
        
        if 'referrals' not in user:
            user['referrals'] = 0
        
        if 'referral_code' not in user:
            user['referral_code'] = f"REF_{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        if 'referred_by' not in user:
            user['referred_by'] = None
        
        if 'total_checks' not in user:
            user['total_checks'] = 0
        
        if 'created_at' not in user:
            user['created_at'] = datetime.now().strftime('%Y-%m-%d')
        
        # Check if daily reset is needed - add 5 free checks, don't reset total
        today = datetime.now().strftime('%Y-%m-%d')
        if user['daily_reset'] != today:
            user['remaining_checks'] += 5  # Add daily free checks
            user['daily_reset'] = today
        
        save_user_data(user_data)
    
    return user_data[user_id_str]['remaining_checks']

def decrement_user_checks(user_id):
    """Decrements remaining checks for a user"""
    user_data = load_user_data()
    user_id_str = str(user_id)
    
    if user_id_str in user_data and user_data[user_id_str]['remaining_checks'] > 0:
        user_data[user_id_str]['remaining_checks'] -= 1
        user_data[user_id_str]['total_checks'] += 1
        save_user_data(user_data)
        return True
    return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles /start command with simple referral system"""
    
    # Get bot username
    bot = context.bot
    bot_username = (await bot.get_me()).username
    user_id = update.effective_user.id
    
    # Handle start with referral code
    if context.args:
        referral_code = context.args[0]
        print(f"DEBUG: Processing start parameter: {referral_code}")
        
        # Handle payment success
        if referral_code == "payment_success":
            await update.message.reply_text(
                "✅ **Payment Successful!**\n\n"
                "Your payment is being processed.\n"
                "You will receive your 100 checks shortly.\n\n"
                "Please wait for the confirmation message.\n\n"
                "Thank you for your purchase! 🎉",
                parse_mode='Markdown'
            )
            return
        
        elif referral_code == "payment_cancelled":
            await update.message.reply_text(
                "❌ **Payment Cancelled**\n\n"
                "Your payment was cancelled.\n\n"
                "You can try purchasing again anytime.\n\n"
                "Use /buy to see payment options.",
                parse_mode='Markdown'
            )
            return
        
        # Handle actual referral codes
        print(f"DEBUG: Processing referral code: {referral_code}")
        
        # Process the referral
        referrer_id = process_referral_join(referral_code, user_id)
        
        if referrer_id:
            # Give 5 checks to referrer
            if add_referral_bonus(referrer_id):
                print(f"DEBUG: Added 5 checks to referrer {referrer_id}")
                
                try:
                    # Notify referrer
                    await bot.send_message(
                        referrer_id,
                        f"🎉 **New Referral!**\n\n"
                        f"Someone joined using your referral link!\n"
                        f"You've received +5 bonus checks.\n\n"
                        f"Total referrals: {get_user_referrals(referrer_id)}\n"
                        f"Use /stats to see your progress!"
                    )
                except Exception as e:
                    print(f"Could not notify referrer: {e}")
            
            # Welcome new user
            await update.message.reply_text(
                f"✅ **Welcome!**\n\n"
                f"You've been invited by a friend!\n"
                f"You now have 5 free daily checks.\n\n"
                f"Your referrer also got +5 checks.\n\n"
                f"Thank you for joining! 🎉",
                parse_mode='Markdown'
            )
        else:
            # Check if user already used a referral link
            from simple_referral import has_user_used_referral
            if has_user_used_referral(user_id):
                await update.message.reply_text(
                    "⚠️ **Referral Already Used**\n\n"
                    "You have already used a referral link to join the bot.\n\n"
                    "Each user can only use one referral link.\n\n"
                    f"Use /start to access the bot normally.",
                    parse_mode='Markdown'
                )
            else:
                # Invalid or used referral code
                await update.message.reply_text(
                    "❌ **Invalid Referral Code**\n\n"
                    "This referral code is either invalid or already used.\n\n"
                    "Please check the link and try again.",
                    parse_mode='Markdown'
                )
    else:
        # Regular start - show menu
        keyboard = [
            [
                InlineKeyboardButton("🔍 Check Card", callback_data="check_card"),
                InlineKeyboardButton("📊 My Status", callback_data="status")
            ],
            [
                InlineKeyboardButton("👥 Generate Referral Link", callback_data="generate_referral"),
                InlineKeyboardButton("💰 Buy Checks", callback_data="buy_checks")
            ],
            [
                InlineKeyboardButton("📊 My Stats", callback_data="stats"),
                InlineKeyboardButton("❓ Help", callback_data="help")
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        welcome_message = f"""🤖 **Free CC Verification Bot** 🤖

Welcome! I'm a bot that verifies your legitmetly earned credit cards to check if your seller is gonna make you hit or fooled you.

**Required format:**
`number:month:year:cvv`
Example: `1234567890123456:12:25:123`

**Features:**
✅ 5 free verifications per day
✅ Quick respond time (optimized bot)
✅ Referral system - Generate your link!

👇 **Choose an option below:**"""
        
        await update.message.reply_text(welcome_message, reply_markup=reply_markup, parse_mode='Markdown')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles the /help command"""
    help_text = """📖 **Help - Available Commands**

/start - Shows welcome message
/help - Shows this help
/check - Verifies a card number
/status - Shows your status (remaining checks)
/format - Shows required format
/stats - Shows your referral stats
/buy - Shows payment options

**How to use /check:**
Send: `/check 4111111111111111:10:25:123`

The format must be: `number:month:year:cvv`
- number: 13-19 digits
- month: 01-12
- year: 2 or 4 digits
- cvv: 3 or 4 digits

🔙 Back to Menu"""
    
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
    ]])
    
    await update.message.reply_text(help_text, reply_markup=keyboard, parse_mode='Markdown')

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /stats command"""
    user_id = update.effective_user.id
    referrals = get_user_referrals(user_id)
    
    stats_text = f"""🎉 **Your Stats**

📊 **Referrals:** {referrals}
💰 **Bonus Checks Earned:** {referrals * 5}

Use /start to see your current checks!"""
    
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
    ]])
    
    await update.message.reply_text(stats_text, reply_markup=keyboard, parse_mode='Markdown')

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Shows user status"""
    remaining = get_user_remaining_checks(update.effective_user.id)
    status_text = f"""📊 **Your Status**

Remaining checks: {remaining}

{'⚠️ Only {} checks left!'.format(remaining) if remaining <= 2 else '✅ You still have checks available.'}

🔙 Back to Menu"""
    
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
    ]])
    
    await update.message.reply_text(status_text, reply_markup=keyboard, parse_mode='Markdown')

async def format_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Shows required format information"""
    format_text = """📝 **Required Format**

The exact format to follow is:
`number:month:year:cvv`

**Examples:**
- `4111111111111111:10:25:123`
- `1234567890123456:12:25:123`

**Requirements:**
- **number**: 13-19 digits (card number)
- **month**: 01-12 (expiration month)
- **year**: 2 or 4 digits (expiration year)
- **cvv**: 3 or 4 digits (security code)

**Separate each part with colons (:)**

The bot will check:
1. ✅ Correct format
2. ✅ Validity according to Luhn algorithm

🔙 Back to Menu"""
    
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
    ]])
    
    await update.message.reply_text(format_text, reply_markup=keyboard, parse_mode='Markdown')

async def check_card(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Verifies a card number"""
    user_id = update.effective_user.id
    remaining_checks = get_user_remaining_checks(user_id)
    
    if remaining_checks <= 0:
        await update.message.reply_text(
            "❌ **Checks exhausted!**\n\n"
            "You have used your 5 free verifications.\n"
            "Contact the administrator for more information.",
            parse_mode='Markdown'
        )
        return
    
    # Check if a message was provided
    if not context.args:
        await update.message.reply_text(
            "❌ Please provide a number to verify.\n\n"
            "Format: `/check number:month:year:cvv`\n"
            "Example: `/check 4111111111111111:10:25:123`",
            parse_mode='Markdown'
        )
        return
    
    card_data = ' '.join(context.args)
    
    # Validate card data
    is_valid, message = validate_card_data(card_data)
    
    if is_valid:
        # Decrement counter only if validation succeeds
        decrement_user_checks(user_id)
        new_remaining = get_user_remaining_checks(user_id)
        
        response = f"""✅ **Validation Successful!**

{message}

📊 **Remaining checks:** {new_remaining}

Thank you for using our service!"""
    else:
        # Don't decrement if validation fails
        response = f"""❌ **Validation Failed**

{message}

📊 **Remaining checks:** {remaining_checks}

Check the format and try again."""
    
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
    ]])
    
    await update.message.reply_text(response, reply_markup=keyboard, parse_mode='Markdown')

async def buy_checks(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles buying checks with NOWPayments"""
    
    # Create payment keyboard
    crypto_keyboard = []
    for crypto_code, crypto_name in SUPPORTED_CRYPTOS.items():
        crypto_keyboard.append([InlineKeyboardButton(f"💳 {crypto_name} ({crypto_code})", callback_data=f"pay_{crypto_code}")])
    
    # Add other options
    crypto_keyboard.append([InlineKeyboardButton("📋 All Payment Methods", callback_data="payment_methods")])
    crypto_keyboard.append([InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")])
    
    reply_markup = InlineKeyboardMarkup(crypto_keyboard)
    
    buy_text = f"""💰 **Buy More Checks - NOWPayments**

📦 **Package:**
• 100 checks for $1 USD

💳 **Available Cryptocurrencies:**
• Ethereum (ETH)
• Litecoin (LTC)
• Solana (SOL)

⚡ **Benefits:**
• Instant delivery
• No daily limits
• Valid for lifetime
• Secure payments

👇 **Choose payment method below:**"""
    
    await update.message.reply_text(buy_text, reply_markup=reply_markup, parse_mode='Markdown')

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle button callbacks"""
    query = update.callback_query
    await query.answer()  # Acknowledge the button press
    
    callback_data = query.data
    
    # Handle generate referral link
    if callback_data == "generate_referral":
        bot = context.bot
        bot_username = (await bot.get_me()).username
        user_id = query.from_user.id
        
        # Generate referral link
        referral_link, referral_code = generate_referral_link(user_id, bot_username)
        
        await query.edit_message_text(
            f"🔗 **Your Referral Link**\n\n"
            f"**Link:** `{referral_link}`\n\n"
            f"**Code:** `{referral_code}`\n\n"
            f"Share this link with friends!\n"
            f"When someone joins using your link, you'll get +5 checks automatically.\n\n"
            f"📊 Use /stats to track your referrals!\n\n"
            f"🔙 Back to Menu",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
            ]]),
            parse_mode='Markdown'
        )
        return
    
    if callback_data == "check_card":
        # Prompt user to enter card details
        await query.edit_message_text(
            "🔍 **Card Verification**\n\n"
            "Please send your card details in this format:\n"
            "`number:month:year:cvv`\n\n"
            "Example: `1234567890123456:12:25:123`\n\n"
            "Or use: `/check 1234567890123456:12:25:123`\n\n"
            "🔙 Back to Menu",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
            ]])
        )
        
    elif callback_data == "status":
        # Create status message for callback query
        remaining = get_user_remaining_checks(query.from_user.id)
        status_text = f"""📊 **Your Status**

Remaining checks: {remaining}

{'⚠️ Only {} checks left!'.format(remaining) if remaining <= 2 else '✅ You still have checks available.'}

🔙 Back to Menu"""
        
        await query.edit_message_text(status_text, reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
        ]]))
        
    elif callback_data == "stats":
        # Handle stats command - handle callback query
        query = update.callback_query
        user_id = query.from_user.id
        referrals = get_user_referrals(user_id)
        
        stats_text = f"""🎉 **Your Stats**

📊 **Referrals:** {referrals}
💰 **Bonus Checks Earned:** {referrals * 5}

Use /start to see your current checks!"""
        
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
        ]])
        
        await query.edit_message_text(stats_text, reply_markup=keyboard, parse_mode='Markdown')
        
    elif callback_data == "help":
        # Show help - handle callback query
        query = update.callback_query
        help_text = """📖 **Help - Available Commands**

/start - Shows welcome message
/help - Shows this help
/check - Verifies a card number
/status - Shows your status (remaining checks)
/format - Shows required format
/stats - Shows your referral stats
/buy - Shows payment options

**How to use /check:**
Send: `/check 4111111111111111:10:25:123`

The format must be: `number:month:year:cvv`
- number: 13-19 digits
- month: 01-12
- year: 2 or 4 digits
- cvv: 3 or 4 digits

🔙 Back to Menu"""
        
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
        ]])
        
        await query.edit_message_text(help_text, reply_markup=keyboard, parse_mode='Markdown')
        
    elif callback_data == "buy_checks":
        # Import and show payment options - handle callback query
        query = update.callback_query
        
        # Create payment keyboard
        crypto_keyboard = []
        for crypto_code, crypto_name in SUPPORTED_CRYPTOS.items():
            crypto_keyboard.append([InlineKeyboardButton(f"💳 {crypto_name} ({crypto_code})", callback_data=f"pay_{crypto_code}")])
        
        # Add other options
        crypto_keyboard.append([InlineKeyboardButton("📋 All Payment Methods", callback_data="payment_methods")])
        crypto_keyboard.append([InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")])
        
        reply_markup = InlineKeyboardMarkup(crypto_keyboard)
        
        buy_text = f"""💰 **Buy More Checks - NOWPayments**

📦 **Package:**
• 100 checks for $1 USD

💳 **Available Cryptocurrencies:**
• Ethereum (ETH)
• Litecoin (LTC)
• Solana (SOL)

⚡ **Benefits:**
• Instant delivery
• No daily limits
• Valid for lifetime
• Secure payments

👇 **Choose payment method below:**"""
        
        await query.edit_message_text(buy_text, reply_markup=reply_markup, parse_mode='Markdown')
        
    elif callback_data == "back_to_menu":
        # Go back to main menu - handle callback query
        query = update.callback_query
        
        # Create inline keyboard with referral button
        keyboard = [
            [
                InlineKeyboardButton("🔍 Check Card", callback_data="check_card"),
                InlineKeyboardButton("📊 My Status", callback_data="status")
            ],
            [
                InlineKeyboardButton("👥 Generate Referral Link", callback_data="generate_referral"),
                InlineKeyboardButton("💰 Buy Checks", callback_data="buy_checks")
            ],
            [
                InlineKeyboardButton("📊 My Stats", callback_data="stats"),
                InlineKeyboardButton("❓ Help", callback_data="help")
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        welcome_message = f"""🤖 **Free CC Verification Bot** 🤖

Welcome! I'm a bot that verifies your legitmetly earned credit cards to check if your seller is gonna make you hit or fooled you.

**Required format:**
`number:month:year:cvv`
Example: `1234567890123456:12:25:123`

**Features:**
✅ 5 free verifications per day
✅ Quick respond time (optimized bot)
✅ Referral system - Generate your link!

👇 **Choose an option below:**"""
        
        await query.edit_message_text(welcome_message, reply_markup=reply_markup, parse_mode='Markdown')
        
    elif callback_data == "payment_methods":
        # Show all available methods
        methods_text = "💳 **All Supported Payment Methods**\n\n"
        for crypto_code, crypto_name in SUPPORTED_CRYPTOS.items():
            methods_text += f"• {crypto_name} ({crypto_code})\n"
        
        methods_text += "\n🔒 **Secure payments via NOWPayments**\n"
        methods_text += "✅ **Instant delivery after confirmation**"
        
        await query.edit_message_text(methods_text, parse_mode='Markdown')
        
    elif callback_data.startswith("pay_"):
        # Extract crypto code
        crypto_code = callback_data.replace("pay_", "")
        crypto_name = SUPPORTED_CRYPTOS.get(crypto_code, crypto_code)
        
        # Create payment
        user_id = update.effective_user.id
        payment_result = await process_nowpayments_payment(user_id, amount=1.0)
        
        if payment_result['success']:
            payment_text = f"""💳 **Payment Created - {crypto_name}**

🔗 **Payment Link:** [Click Here to Pay]({payment_result['payment_url']})

📊 **Details:**
• Amount: $1 USD
• Package: 100 checks
• Method: {crypto_name}
• Invoice ID: {payment_result['invoice_id']}

⏰ **After Payment:**
• ✅ **Completed:** You'll get 100 checks automatically
• ❌ **Failed:** You'll be notified to retry
• ⚠️ **Partial:** You'll be asked to complete payment

🔒 **Secure payment via NOWPayments**
📡 **Payment status tracked automatically**

🔙 Back to Menu"""
            
            # Create payment button
            payment_button = InlineKeyboardButton(
                "🔗 Open Payment Page", 
                url=payment_result['payment_url']
            )
            reply_markup = InlineKeyboardMarkup([[payment_button], [
                InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
            ]])
            
            await query.edit_message_text(payment_text, reply_markup=reply_markup, parse_mode='Markdown')
        else:
            error_text = f"""❌ **Payment Error**

Failed to create payment invoice.
Please try again later or contact support.

Error: {payment_result.get('error', 'Unknown error')}

🔙 Back to Menu"""
            
            await query.edit_message_text(error_text, reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
            ]]))

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles messages that are not commands"""
    user_id = update.effective_user.id
    remaining_checks = get_user_remaining_checks(user_id)
    
    if remaining_checks <= 0:
        await update.message.reply_text(
            "❌ **Checks exhausted!**\n\n"
            "You have used your 5 free verifications.\n"
            "Contact the administrator for more information.",
            parse_mode='Markdown'
        )
        return
    
    card_data = update.message.text
    
    # Validate card data
    is_valid, message = validate_card_data(card_data)
    
    if is_valid:
        # Decrement counter only if validation succeeds
        decrement_user_checks(user_id)
        new_remaining = get_user_remaining_checks(user_id)
        
        response = f"""✅ **Validation Successful!**

{message}

📊 **Remaining checks:** {new_remaining}

Thank you for using our service!"""
    else:
        # Don't decrement if validation fails
        response = f"""❌ **Validation Failed**

{message}

📊 **Remaining checks:** {remaining_checks}

Check the format and try again."""
    
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")
    ]])
    
    await update.message.reply_text(response, reply_markup=keyboard, parse_mode='Markdown')

def main():
    """Main bot function"""
    # Check if bot is already running
    if not check_bot_instance():
        print("❌ Bot is already running!")
        return
    
    # Get token from environment variables
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        print("Error: TELEGRAM_BOT_TOKEN not found in environment variables")
        return
    
    try:
        # Create application
        application = Application.builder().token(token).build()
        
        # Add handlers
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("help", help_command))
        application.add_handler(CommandHandler("stats", stats_command))
        application.add_handler(CommandHandler("status", status))
        application.add_handler(CommandHandler("format", format_info))
        application.add_handler(CommandHandler("check", check_card))
        application.add_handler(CommandHandler("buy", buy_checks))
        application.add_handler(CallbackQueryHandler(button_callback))
        
        # Handle messages that are not commands
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        
        print("🤖 Bot started successfully!")
        
        # Start bot
        application.run_polling()
        
    except KeyboardInterrupt:
        print("\n🛑 Bot stopped by user")
    except Exception as e:
        print(f"❌ Error starting bot: {e}")
    finally:
        # Release lock on exit
        release_bot_lock()

if __name__ == '__main__':
    main()
