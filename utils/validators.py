import re
from email_validator import validate_email as validate_email_lib, EmailNotValidError

def validate_email(email):
    """Validate email format"""
    try:
        validate_email_lib(email)
        return True
    except EmailNotValidError:
        return False

def validate_password(password):
    """Validate password strength (min 6 characters)"""
    if not password or len(password) < 6:
        return False
    return True

def validate_phone(phone):
    """Validate phone number format"""
    # Simple validation: 10-15 digits, may include +, -, (, )
    pattern = r'^[\d\-\(\)\+\s]{10,15}$'
    return bool(re.match(pattern, phone.strip()))

def validate_url(url):
    """Validate URL format"""
    pattern = r'^https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)$'
    return bool(re.match(pattern, url))

def validate_job_title(title):
    """Validate job title"""
    return title and len(title) >= 3 and len(title) <= 150

def validate_company_name(name):
    """Validate company name"""
    return name and len(name) >= 2 and len(name) <= 150
