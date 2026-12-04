"""Check dashboard hierarchy API without requiring Streamlit or market data."""
def test_hierarchy_import_contract():
    from rotation.hierarchy import (classes, subcategories, level, exposures_level,
                                    quadrant, unique_colors, PALETTE)
    assert all(callable(f) for f in (classes, subcategories, level, exposures_level, quadrant, unique_colors))
    assert set(PALETTE) == {'Leading','Improving','Weakening','Lagging','Neutral','Unavailable'}


def test_holdings_render_contract():
    import ast
    from pathlib import Path
    root = Path(__file__).parent
    tree = ast.parse((root / 'india_holdings.py').read_text())
    render = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'render')
    assert [a.arg for a in render.args.args][:4] == ['reader', 'ref', 'manifest', 'scope']
