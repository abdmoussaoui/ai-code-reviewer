def validate_input(value):
    return isinstance(value, str) and bool(value.strip())