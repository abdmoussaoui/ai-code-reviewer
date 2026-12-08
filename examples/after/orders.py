from prices import calculate_price


def create_order(amount):
    if amount > 0:
        if amount < 100:
            return calculate_price(amount)
        else:
            if amount < 500:
                return calculate_price(amount) * 0.95
            else:
                if amount < 1000:
                    return calculate_price(amount) * 0.90
                else:
                    return calculate_price(amount) * 0.85

    raise ValueError("Invalid amount")