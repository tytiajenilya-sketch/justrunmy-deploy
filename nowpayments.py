"""
NOWPayments API Integration
Crypto payment processing with NOWPayments
"""

import os
import requests
import json
import hashlib
import hmac
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class NOWPaymentsAPI:
    def __init__(self, api_key, ipn_secret):
        self.api_key = api_key
        self.ipn_secret = ipn_secret
        self.base_url = "https://api.nowpayments.io/v1"
        
    def get_currencies(self):
        """Get available currencies"""
        headers = {
            'x-api-key': self.api_key,
            'Content-Type': 'application/json'
        }
        
        response = requests.get(f"{self.base_url}/currencies", headers=headers)
        return response.json() if response.status_code == 200 else None
    
    def create_invoice(self, amount, currency='USD', user_id=None, order_description=''):
        """Create payment invoice"""
        headers = {
            'x-api-key': self.api_key,
            'Content-Type': 'application/json'
        }
        
        data = {
            'price_amount': str(amount),
            'price_currency': currency,
            'order_description': order_description,
            'order_id': f"bot_checks_{datetime.now().timestamp()}_user{user_id}",
            'ipn_callback_url': 'https://pamela-semirespectable-lourdes.ngrok-free.dev/ipn-callback',  # Ngrok URL
            'success_url': 'https://t.me/cheap_cc_checker_bot?start=payment_success',
            'cancel_url': 'https://t.me/cheap_cc_checker_bot?start=payment_cancelled'
        }
        
        response = requests.post(f"{self.base_url}/invoice", headers=headers, json=data)
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"API Error: {response.status_code} - {response.text}")
            return {'error': f'Failed to create invoice: {response.status_code}'}
    
    def get_invoice_status(self, invoice_id):
        """Check invoice status"""
        headers = {
            'x-api-key': self.api_key,
            'Content-Type': 'application/json'
        }
        
        response = requests.get(f"{self.base_url}/invoice/{invoice_id}", headers=headers)
        
        if response.status_code == 200:
            return response.json()
        else:
            return {'error': 'Failed to get invoice status'}
    
    def verify_ipn(self, data):
        """Verify IPN callback from NOWPayments"""
        # Extract signature from headers
        signature = data.headers.get('x-nowpayments-sig', '')
        
        # Get the request body
        body = data.body.decode('utf-8')
        
        # Create HMAC signature
        expected_signature = hmac.new(
            self.ipn_secret.encode('utf-8'),
            body.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # Compare signatures
        if not hmac.compare_digest(signature, expected_signature):
            return False
        
        # Parse the JSON body
        try:
            payment_data = json.loads(body)
            return payment_data
        except:
            return False

# Usage example in bot
async def process_nowpayments_payment(user_id, amount=1.0):
    """Process payment via NOWPayments"""
    
    # Get API credentials from environment variables
    api_key = os.getenv('NOWPAYMENTS_API_KEY')
    ipn_secret = os.getenv('NOWPAYMENTS_IPN_SECRET')
    
    if not api_key or not ipn_secret:
        return {
            'success': False,
            'error': 'NOWPayments API credentials not configured'
        }
    
    # Initialize API
    api = NOWPaymentsAPI(
        api_key=api_key,
        ipn_secret=ipn_secret
    )
    
    # Create invoice for $1.00 USD
    invoice = api.create_invoice(
        amount=1.00,  # Back to $1.00 USD
        user_id=user_id,
        order_description=f"100 verification checks for user {user_id}"
    )
    
    if 'error' in invoice:
        return {
            'success': False,
            'error': invoice['error']
        }
    
    # Return payment details
    return {
        'success': True,
        'invoice_id': invoice.get('id'),
        'payment_url': invoice.get('invoice_url'),
        'amount': amount,
        'currency': 'USD'
    }

# Available cryptocurrencies through NOWPayments
SUPPORTED_CRYPTOS = {
    'ETH': 'Ethereum', 
    'LTC': 'Litecoin',
    'SOL': 'Solana'
}
