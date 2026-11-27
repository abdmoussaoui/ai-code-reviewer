from src.tools.git_tools import get_git_diff
from src.tools.git_tools import get_changed_files


def test_get_git_diff():
    diff = get_git_diff(
        "examples/before",
        "examples/after"
    )

    assert "prices.py" in diff
    assert "orders.py" in diff
    assert "security.py" in diff
    assert "+from orders import create_order" in diff
    assert "+    return eval(user_input)" in diff
    
    
    
#  addded

def test_get_changed_files():
    files = get_changed_files(
        "examples/before",
        "examples/after"
    )

    assert files == [
        "orders.py",
        "prices.py",
        "security.py"
    ]