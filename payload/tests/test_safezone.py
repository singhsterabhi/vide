from PIL import Image

from tools.safezone import check


def png(tmp_path, block=None):
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    if block:
        x, y = block
        img.paste((255, 0, 0, 255), (x, y, x + 10, y + 10))
    path = tmp_path / "s.png"
    img.save(path)
    return path


def test_block_in_the_safe_area_is_clean(tmp_path):
    assert check(png(tmp_path, (300, 500))) == []


def test_empty_still_is_reported(tmp_path):
    assert "empty" in check(png(tmp_path))[0]


def test_empty_still_can_be_allowed(tmp_path):
    assert check(png(tmp_path), allow_empty=True) == []


def test_right_edge_is_reported(tmp_path):
    errs = check(png(tmp_path, (1000, 500)))
    assert len(errs) == 1 and "right" in errs[0]


def test_bottom_fifth_is_reported(tmp_path):
    errs = check(png(tmp_path, (500, 1700)))
    assert len(errs) == 1 and "bottom" in errs[0]


def test_wrong_size_is_reported(tmp_path):
    path = tmp_path / "small.png"
    Image.new("RGBA", (540, 960), (0, 0, 0, 0)).save(path)
    assert "1080x1920" in check(path)[0]
