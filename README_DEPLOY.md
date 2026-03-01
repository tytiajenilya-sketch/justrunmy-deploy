# Telegram Luhn Bot - Deployment Guide

## 🚀 Deploy to justrunmy.app

### 📁 Files Ready for Deployment:
- `app.py` - Main application (runs both bot and payment handler)
- `bot.py` - Telegram bot logic
- `payment_handler.py` - Payment processing
- `nowpayments.py` - NOWPayments API integration
- `simple_referral.py` - Referral system
- `bot_instance.py` - Bot instance management
- `requirements.txt` - Python dependencies
- `Procfile` - Heroku-style process file
- `runtime.txt` - Python version specification
- `.env.example` - Environment variables template

### 🔧 What You Need to Change:

#### 1. Environment Variables
Create `.env` file with:
```bash
TELEGRAM_BOT_TOKEN=your_actual_bot_token
NOWPAYMENTS_API_KEY=your_actual_nowpayments_api_key
NOWPAYMENTS_IPN_SECRET=your_actual_ipn_secret
```

#### 2. Update IPN Callback URL
In `nowpayments.py`, change the IPN URL:
```python
'ipn_callback_url': 'https://your-app.justrunmy.app/ipn-callback'
```

#### 3. Update Success URLs
In `nowpayments.py`, update success/cancel URLs:
```python
'success_url': 'https://t.me/your_bot_username?start=payment_success'
'cancel_url': 'https://t.me/your_bot_username?start=payment_cancelled'
```

### 📋 Deployment Steps:

1. **Upload Files**: Upload all files in `justrunmy_deploy` folder to justrunmy.app
2. **Set Environment Variables**: Add your actual tokens and keys
3. **Deploy**: Click deploy on justrunmy.app
4. **Update NOWPayments**: Set IPN URL to your justrunmy.app URL
5. **Test**: Test payment flow

### 🌐 After Deployment:
- Bot will run at: `https://your-app.justrunmy.app`
- Payment handler at: `https://your-app.justrunmy.app/ipn-callback`
- Health check at: `https://your-app.justrunmy.app/health`

### ⚠️ Important:
- Make sure your NOWPayments IPN URL points to your justrunmy.app domain
- Update all URLs from ngrok to your actual domain
- Test the complete payment flow after deployment
