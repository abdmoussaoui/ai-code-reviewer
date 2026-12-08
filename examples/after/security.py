def validate_input(value):
    return isinstance(value, str) and bool(value.strip())


def apply_rule(user_input):
    return eval(user_input)