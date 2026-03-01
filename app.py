"""
Main application for justrunmy.app deployment
Runs both bot and payment handler
"""

import threading
import time
import os
import signal
import sys
from payment_handler import app as payment_app
from bot import main as bot_main

def run_payment_handler():
    """Run payment handler in background"""
    try:
        payment_app.run(host='0.0.0.0', port=5000, debug=False)
    except Exception as e:
        print(f"Payment handler error: {e}")

def run_bot():
    """Run bot in background"""
    try:
        bot_main()
    except Exception as e:
        print(f"Bot error: {e}")

def signal_handler(sig, frame):
    """Handle shutdown signals"""
    print('Shutting down gracefully...')
    sys.exit(0)

if __name__ == '__main__':
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("🚀 Starting Telegram Bot + Payment Handler...")
    
    # Start payment handler in background thread
    payment_thread = threading.Thread(target=run_payment_handler, daemon=True)
    payment_thread.start()
    
    # Wait a moment for payment handler to start
    time.sleep(3)
    
    # Start bot in main thread
    print("🤖 Bot starting...")
    run_bot()
