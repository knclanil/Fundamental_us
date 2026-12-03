"""Check dashboard hierarchy API without requiring Streamlit or market data."""
def test_hierarchy_import_contract():
    from rotation.hierarchy import (classes, subcategories, level, exposures_level,
                                    quadrant, unique_colors, PALETTE)
    assert all(callable(f) for f in (classes, subcategories, level, exposures_level, quadrant, unique_colors))
    assert set(PALETTE) == {'Leading','Improving','Weakening','Lagging','Neutral','Unavailable'}
