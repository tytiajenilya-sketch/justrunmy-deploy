"""
Simple Referral System - User Generated Links
Each user gets a unique referral link that gives them 5 checks when someone joins
"""

import json
import os
from datetime import datetime

REFERRAL_FILE = "referrals.json"

def load_referrals():
    """Load referral data"""
    try:
        if os.path.exists(REFERRAL_FILE):
            with open(REFERRAL_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if data else {}
        return {}
    except Exception as e:
        print(f"Error loading referrals: {e}")
        return {}

def save_referrals(data):
    """Save referral data"""
    try:
        with open(REFERRAL_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving referrals: {e}")

def generate_referral_link(user_id, bot_username):
    """Generate unique referral link for user"""
    referral_code = f"REF_{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    referral_link = f"https://t.me/{bot_username}?start={referral_code}"
    
    # Store the referral
    referrals = load_referrals()
    referrals[referral_code] = {
        'referrer_id': user_id,
        'created_at': datetime.now().isoformat(),
        'used': False
    }
    save_referrals(referrals)
    
    return referral_link, referral_code

def has_user_used_referral(user_id):
    """Check if user has already used any referral link"""
    referrals = load_referrals()
    
    for ref_data in referrals.values():
        if ref_data.get('used_by') == user_id:
            return True
    
    return False

def process_referral_join(referral_code, new_user_id):
    """Process when someone joins with referral code"""
    referrals = load_referrals()
    
    # Check if user has already used any referral link
    if has_user_used_referral(new_user_id):
        print(f"DEBUG: User {new_user_id} has already used a referral link")
        return None
    
    if referral_code in referrals and not referrals[referral_code]['used']:
        # Get referrer info
        referrer_id = referrals[referral_code]['referrer_id']
        
        # Mark as used
        referrals[referral_code]['used'] = True
        referrals[referral_code]['used_by'] = new_user_id
        referrals[referral_code]['used_at'] = datetime.now().isoformat()
        save_referrals(referrals)
        
        return referrer_id
    
    return None

def get_user_referrals(user_id):
    """Get how many people a user has referred"""
    referrals = load_referrals()
    count = 0
    
    for ref_data in referrals.values():
        if ref_data['referrer_id'] == user_id and ref_data['used']:
            count += 1
    
    return count

def add_referral_bonus(user_id):
    """Add 5 checks to user for successful referral"""
    try:
        # Load user data
        with open('user_data.json', 'r', encoding='utf-8') as f:
            user_data = json.load(f)
        
        user_id_str = str(user_id)
        if user_id_str in user_data:
            user_data[user_id_str]['remaining_checks'] += 5
            user_data[user_id_str]['referrals'] = user_data[user_id_str].get('referrals', 0) + 1
            
            # Save updated data
            with open('user_data.json', 'w', encoding='utf-8') as f:
                json.dump(user_data, f, ensure_ascii=False, indent=2)
            
            return True
        
        return False
    except Exception as e:
        print(f"Error adding referral bonus: {e}")
        return False
