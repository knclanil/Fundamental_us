from frontend.responsive import shade, CSS

def test_stable_shades():
    colors=[shade('#FBBF24',t) for t in ['GLD','SLV','USO','DBC']]
    assert len(set(colors))==4
    assert colors[0]==shade('#FBBF24','GLD')
    assert all(len(c)==7 for c in colors)

def test_mobile_rules_present():
    assert '@media(max-width: 767px)' in CSS
    assert 'flex:1 1 100%' in CSS
    assert '44px' in CSS
