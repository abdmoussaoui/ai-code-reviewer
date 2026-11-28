from src.tools.ast_tools import extract_imports
from src.tools.ast_tools import extract_internal_imports

def test_imports_before():
    imports = extract_imports("examples/before/orders.py")
    assert imports == {"prices"}


def test_imports_after():
    imports = extract_imports("examples/after/prices.py")
    assert imports == {"orders"}


def test_no_imports():
    imports = extract_imports("examples/before/prices.py")
    assert imports == set()
    
    
def test_relative_import(tmp_path):
    file = tmp_path / "orders.py"

    file.write_text(
        "from .prices import calculate_price",
        encoding="utf-8"
    )

    result = extract_internal_imports(
        str(file),
        "services.orders",
        {"services.orders", "services.prices"}
    )

    assert result == {"services.prices": 1}


def test_parent_relative_import(tmp_path):
    file = tmp_path / "orders.py"

    file.write_text(
        "from ..models import product",
        encoding="utf-8"
    )

    result = extract_internal_imports(
        str(file),
        "shop.services.orders",
        {"shop.services.orders", "shop.models.product"}
    )

    assert result == {"shop.models.product": 1}


def test_absolute_package_import(tmp_path):
    file = tmp_path / "orders.py"

    file.write_text(
        "from services import prices",
        encoding="utf-8"
    )

    result = extract_internal_imports(
        str(file),
        "routes.orders",
        {"routes.orders", "services.prices"}
    )

    assert result == {"services.prices": 1}