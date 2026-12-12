from app.number_format import indian_number, indian_ticks


def test_indian_display():
    assert indian_number(400000) == '4,00,000.00'
    assert indian_number(12345678, 0) == '1,23,45,678'
    assert indian_number('-500000.50') == '-5,00,000.50'
    assert indian_number(None) == 'N/A'
    axis = {}
    indian_ticks(axis, [130000, 170000, 180000])
    assert '1,00,000' in axis['ticktext']
    assert 100000 in axis['tickvals']
