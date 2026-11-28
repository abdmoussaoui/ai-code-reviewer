from src.tools.metrics_tools import calculate_complexity
from src.tools.metrics_tools import calculate_nesting_depth
from src.tools.metrics_tools import calculate_function_length
from src.tools.metrics_tools import detect_duplicate_functions

def test_complexity_before():

    result = calculate_complexity(
        "examples/before/orders.py"
    )

    assert result["create_order"] == 2


def test_complexity_after():

    result = calculate_complexity(
        "examples/after/orders.py"
    )

    assert result["create_order"] == 5


def test_simple_function():

    result = calculate_complexity(
        "examples/before/prices.py"
    )

    assert result["calculate_price"] == 1
    
    
    
def test_nesting_before():
    result = calculate_nesting_depth(
        "examples/before/orders.py"
    )

    assert result["create_order"] == 1


def test_nesting_after():
    result = calculate_nesting_depth(
        "examples/after/orders.py"
    )

    assert result["create_order"] == 4


def test_no_nesting():
    result = calculate_nesting_depth(
        "examples/before/prices.py"
    )

    assert result["calculate_price"] == 0
    
    
def test_function_length_before():
    result = calculate_function_length(
        "examples/before/orders.py"
    )

    assert result["create_order"] == 4


def test_function_length_after():
    result = calculate_function_length(
        "examples/after/orders.py"
    )

    assert result["create_order"] == 14


def test_short_function():
    result = calculate_function_length(
        "examples/before/prices.py"
    )

    assert result["calculate_price"] == 2
    
    
def test_duplicate_functions(tmp_path):

    file = tmp_path / "duplicate.py"

    file.write_text(
        "def calculate_price(amount):\n"
        "    return amount * 1.2\n"
        "\n"
        "def calculate_total(amount):\n"
        "    return amount * 1.2\n",
        encoding="utf-8"
    )

    result = detect_duplicate_functions(str(file))

    assert len(result) == 1
    assert result[0]["original"] == "calculate_price"
    assert result[0]["duplicate"] == "calculate_total"
    assert result[0]["original_line"] == 1
    assert result[0]["duplicate_line"] == 4


def test_different_functions(tmp_path):

    file = tmp_path / "different.py"

    file.write_text(
        "def function_a(x):\n"
        "    return x + 1\n"
        "\n"
        "def function_b(x):\n"
        "    return x * 2\n",
        encoding="utf-8"
    )

    assert detect_duplicate_functions(str(file)) == []


def test_no_duplicates_in_example():

    result = detect_duplicate_functions(
        "examples/after/orders.py"
    )

    assert result == []
    


def test_functions_with_same_name(tmp_path):

    file = tmp_path / "models.py"

    file.write_text(
        "class Product:\n"
        "    def validate(self):\n"
        "        return True\n"
        "\n"
        "class Order:\n"
        "    def validate(self):\n"
        "        if self.amount > 0:\n"
        "            return True\n"
        "        return False\n",
        encoding="utf-8"
    )

    result = calculate_complexity(str(file))

    assert result == {
        "Product.validate": 1,
        "Order.validate": 2
    }