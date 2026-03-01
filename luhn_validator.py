def luhn_check(card_number):
    """
    Checks if a card number is valid according to the Luhn algorithm.
    
    Args:
        card_number (str): The card number to check
        
    Returns:
        bool: True if the number is valid, False otherwise
    """
    if not card_number.isdigit():
        return False
    
    # Convert to list of integers
    digits = [int(d) for d in card_number]
    
    # Starting from the rightmost digit (excluding check digit), double every second digit
    check_digit = digits[-1]
    digits_to_check = digits[:-1]
    
    # Reverse the digits to process from right to left
    digits_to_check.reverse()
    
    # Double every second digit
    for i in range(len(digits_to_check)):
        if i % 2 == 0:  # Every second digit (0, 2, 4, ...)
            digits_to_check[i] *= 2
            if digits_to_check[i] > 9:
                digits_to_check[i] -= 9
    
    # Calculate sum
    total = sum(digits_to_check) + check_digit
    
    # Valid if total is divisible by 10
    return total % 10 == 0


def validate_format(input_string):
    """
    Validates the specific format: number:month:year:cvv
    
    Args:
        input_string (str): The string to validate
        
    Returns:
        tuple: (bool, str) - (valid, error_message)
    """
    parts = input_string.split(':')
    
    if len(parts) != 4:
        return False, "Invalid format. Required format is: number:month:year:cvv"
    
    card_number, month, year, cvv = parts
    
    # Check card number (must be 13-19 digits)
    if not card_number.isdigit() or len(card_number) < 13 or len(card_number) > 19:
        return False, "Invalid card number. Must contain 13-19 digits."
    
    # Check month (01-12)
    if not month.isdigit() or len(month) != 2 or not (1 <= int(month) <= 12):
        return False, "Invalid month. Must be between 01 and 12."
    
    # Check year (2 or 4 digits)
    if not year.isdigit() or len(year) not in [2, 4]:
        return False, "Invalid year. Must contain 2 or 4 digits."
    
    # Check CVV (3 or 4 digits)
    if not cvv.isdigit() or len(cvv) not in [3, 4]:
        return False, "Invalid CVV. Must contain 3 or 4 digits."
    
    return True, ""


def validate_card_data(input_string):
    """
    Completely validates card data (format + Luhn)
    
    Args:
        input_string (str): The string to validate
        
    Returns:
        tuple: (bool, str) - (valid, message)
    """
    # First validate the format
    format_valid, format_error = validate_format(input_string)
    if not format_valid:
        return False, format_error
    
    # Extract card number and check with Luhn
    card_number = input_string.split(':')[0]
    if not luhn_check(card_number):
        return False, "Invalid card number according to Luhn algorithm."
    
    return True, "Valid card number!"
