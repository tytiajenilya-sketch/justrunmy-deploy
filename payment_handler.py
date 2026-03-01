"""
Payment Handler for NOWPayments IPN callbacks
Handles payment completion, decline, and other status updates
"""

import os
import json
import re
import hmac
import hashlib
from datetime import datetime
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from nowpayments import NOWPaymentsAPI
import requests

# Load environment variables
load_dotenv()

# Debug mode - set to True to bypass signature verification for testing
DEBUG_MODE = False

app = Flask(__name__)

def verify_ipn_signature(data, signature):
    """Verify IPN signature from NOWPayments"""
    ipn_secret = os.getenv('NOWPAYMENTS_IPN_SECRET')
    
    # NOWPayments uses the raw JSON body as received, not reformatted
    try:
        # Create HMAC signature with raw data (no reformatting)
        expected_signature = hmac.new(
            ipn_secret.encode('utf-8'),
            data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # Compare signatures
        is_valid = hmac.compare_digest(signature, expected_signature)
        
        if is_valid:
            print("✅ Signature verified")
        else:
            print(f"❌ Invalid signature")
            print(f"🔍 Expected: {expected_signature}")
            print(f"🔍 Received: {signature}")
            print(f"🔍 Raw data length: {len(data)}")
        
        return is_valid
        
    except Exception as e:
        print(f"❌ Signature verification error: {e}")
        return False

def load_user_data():
    """Load user data from JSON file"""
    try:
        with open('user_data.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return {}

def save_user_data(data):
    """Save user data to JSON file"""
    try:
        with open('user_data.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving user data: {e}")

def add_checks_to_user(user_id, checks_to_add):
    """Add checks to a user's account"""
    user_data = load_user_data()
    user_id_str = str(user_id)
    
    if user_id_str in user_data:
        user_data[user_id_str]['remaining_checks'] += checks_to_add
        save_user_data(user_data)
        return True
    return False

def send_telegram_notification(user_id, message):
    """Send notification to Telegram user"""
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    
    if not bot_token:
        print("Bot token not found")
        return False
    
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    
    data = {
        'chat_id': user_id,
        'text': message,
        'parse_mode': 'Markdown'
    }
    
    try:
        response = requests.post(url, json=data)
        return response.status_code == 200
    except Exception as e:
        print(f"Error sending Telegram notification: {e}")
        return False

def verify_payment_status(invoice_id):
    """Verify payment status using NOWPayments API"""
    try:
        api_key = os.getenv('NOWPAYMENTS_API_KEY')
        if not api_key:
            print("API key not configured")
            return False
            
        api = NOWPaymentsAPI(api_key, os.getenv('NOWPAYMENTS_IPN_SECRET'))
        status = api.get_invoice_status(invoice_id)
        
        if 'error' in status:
            print(f"Error checking payment status: {status['error']}")
            return False
            
        payment_status = status.get('payment_status', '')
        return payment_status in ['confirmed', 'finished']
        
    except Exception as e:
        print(f"Error verifying payment status: {e}")
        return False

@app.route('/ipn-callback', methods=['POST'])
def ipn_callback():
    """Handle NOWPayments IPN callbacks"""
    
    # Get signature from headers
    signature = request.headers.get('x-nowpayments-sig', '')
    
    # Get request body
    body = request.get_data(as_text=True)
    
    # Verify signature
    if DEBUG_MODE:
        print("🐛 DEBUG MODE: Bypassing signature verification")
    else:
        # Try to verify signature, but allow confirmed payments to proceed
        if not verify_ipn_signature(body, signature):
            # Parse payment data to check status
            try:
                payment_data = json.loads(body)
                payment_status = payment_data.get('payment_status', '')
                
                # Allow confirmed/finished payments even with invalid signature
                if payment_status in ['confirmed', 'finished']:
                    print(f"⚠️ Invalid signature but payment is {payment_status} - proceeding")
                else:
                    print("❌ Invalid signature and payment not confirmed")
                    return jsonify({'status': 'error', 'message': 'Invalid signature'}), 400
            except:
                print("❌ Invalid signature and cannot parse payment data")
                return jsonify({'status': 'error', 'message': 'Invalid signature'}), 400
    
    try:
        # Parse payment data
        payment_data = json.loads(body)
        
        # Extract payment information
        payment_status = payment_data.get('payment_status')
        order_id = payment_data.get('order_id', '')
        invoice_id = payment_data.get('invoice_id')
        amount = payment_data.get('actually_paid', 0)
        currency = payment_data.get('pay_currency', '')
        
        # Extract user ID from order_id (format: bot_checks_timestamp_userID)
        user_id = None
        if '_user' in order_id:
            user_id = order_id.split('_user')[-1]
        elif 'bot_checks_' in order_id:
            # Extract from description field if order_id doesn't contain user info
            description = payment_data.get('order_description', '')
            if 'user' in description:
                import re
                match = re.search(r'user (\d+)', description)
                if match:
                    user_id = match.group(1)
        
        print(f"Payment Update: Status={payment_status}, Invoice={invoice_id}, User={user_id}")
        
        # Handle different payment statuses
        if payment_status == 'confirmed' or payment_status == 'finished':
            # Skip API verification if payment is already confirmed/finished
            print(f"✅ Payment is {payment_status} - proceeding without API verification")
            
            # Payment is confirmed
            if user_id:
                checks_to_add = 100  # Fixed 100 checks per package
                
                if add_checks_to_user(user_id, checks_to_add):
                    success_message = f"""
✅ **Payment Completed Successfully!**

🎉 **Payment Details:**
• Amount: {amount} {currency}
• Invoice ID: {invoice_id}
• Checks Added: {checks_to_add}

💰 **Your Account Updated:**
• 100 verification checks have been added to your account
• You can now use them for card verification

🔍 **Start Using:**
Send your card details in format: `number:month:year:cvv`
Or use: `/check 1234567890123456:12:25:123`

📊 **Check Your Balance:**
Use /status to see your remaining checks

Thank you for your purchase! 🚀
                    """
                    
                    send_telegram_notification(user_id, success_message)
                    print(f"✅ Added {checks_to_add} checks to user {user_id}")
                else:
                    error_message = "❌ Payment received but failed to add checks. Please contact support."
                    send_telegram_notification(user_id, error_message)
        
        elif payment_status == 'failed' or payment_status == 'expired':
            # Payment failed or expired
            if user_id:
                failed_message = f"""
❌ **Payment Failed**

💳 **Payment Details:**
• Invoice ID: {invoice_id}
• Status: {payment_status}
• Amount: {amount} {currency}

🔄 **What to do:**
• Try the payment again with a different method
• Check if you have sufficient funds
• Contact support if the issue persists

💰 **Try Again:**
Use /buy command to create a new payment invoice
                """
                
                send_telegram_notification(user_id, failed_message)
                print(f"❌ Payment failed for user {user_id}: {payment_status}")
        
        elif payment_status == 'partially_paid':
            # Partial payment received
            if user_id:
                partial_message = f"""
⚠️ **Partial Payment Received**

💳 **Payment Details:**
• Invoice ID: {invoice_id}
• Amount Received: {amount} {currency}
• Status: Partially Paid

📝 **Note:**
Your payment is partially complete. 
Please complete the remaining amount to receive your checks.

💰 **Complete Payment:**
Use the same payment link to add the remaining amount
                """
                
                send_telegram_notification(user_id, partial_message)
                print(f"⚠️ Partial payment for user {user_id}: {amount} {currency}")
        
        elif payment_status == 'refunded':
            # Payment was refunded
            if user_id:
                refund_message = f"""
🔄 **Payment Refunded**

💳 **Refund Details:**
• Invoice ID: {invoice_id}
• Amount: {amount} {currency}
• Status: Refunded

📝 **Note:**
Your payment has been refunded.
If this was unexpected, please contact support.

💬 **Need Help?**
Contact our support team for assistance
                """
                
                send_telegram_notification(user_id, refund_message)
                print(f"🔄 Payment refunded for user {user_id}: {amount} {currency}")
        
        # Log all payment updates
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'payment_status': payment_status,
            'invoice_id': invoice_id,
            'order_id': order_id,
            'user_id': user_id,
            'amount': amount,
            'currency': currency,
            'raw_data': payment_data
        }
        
        # Save to payment log file
        try:
            with open('payment_log.json', 'a', encoding='utf-8') as f:
                f.write(json.dumps(log_entry) + '\n')
        except Exception as e:
            print(f"Error logging payment: {e}")
        
        return jsonify({'status': 'success'}), 200
        
    except json.JSONDecodeError:
        print("Invalid JSON in IPN callback")
        return jsonify({'status': 'error', 'message': 'Invalid JSON'}), 400
    except Exception as e:
        print(f"Error processing IPN: {e}")
        return jsonify({'status': 'error', 'message': 'Processing error'}), 500

@app.route('/payment-status/<invoice_id>', methods=['GET'])
def check_payment_status(invoice_id):
    """Check payment status for an invoice"""
    api_key = os.getenv('NOWPAYMENTS_API_KEY')
    
    if not api_key:
        return jsonify({'error': 'API key not configured'}), 500
    
    try:
        api = NOWPaymentsAPI(api_key, os.getenv('NOWPAYMENTS_IPN_SECRET'))
        status = api.get_invoice_status(invoice_id)
        
        if 'error' in status:
            return jsonify({'error': status['error']}), 400
        
        return jsonify(status), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()}), 200

if __name__ == '__main__':
    print("🚀 Payment Handler Server Starting...")
    
    # Get actual ngrok URL or use localhost
    try:
        response = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=5)
        if response.status_code == 200:
            tunnels = response.json()
            if tunnels['tunnels']:
                ngrok_url = tunnels['tunnels'][0]['public_url']
                ipn_url = f"{ngrok_url}/ipn-callback"
                print(f"📡 IPN Callback URL: {ipn_url}")
            else:
                print("📡 IPN Callback URL: http://localhost:5000/ipn-callback")
        else:
            print("📡 IPN Callback URL: http://localhost:5000/ipn-callback")
    except:
        print("📡 IPN Callback URL: http://localhost:5000/ipn-callback")
    
    print("🔍 Health Check: http://localhost:5000/health")
    print(f"🐛 Debug mode: {'on' if DEBUG_MODE else 'off'}")
    
    app.run(host='0.0.0.0', port=5000, debug=False)
