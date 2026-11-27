from prices import calculate_price


def create_order(amount):
    if amount <= 0:
        raise ValueError("Invalid amount")
    return calculate_price(amount)