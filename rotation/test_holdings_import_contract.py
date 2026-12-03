"""Ensure the holdings UI and calculation module ship together."""
import ast
from pathlib import Path
from rotation import holdings


def test_holdings_ui_import_contract():
    path = Path(__file__).resolve().parents[1] / 'frontend' / 'india_holdings.py'
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if isinstance(node, ast.ImportFrom) and node.module == 'rotation.holdings':
            for name in node.names:
                assert hasattr(holdings, name.name), f'Missing holdings API: {name.name}'
