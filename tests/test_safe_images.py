"""18 Nov security fix: uploaded pictures are opened with only JPEG, PNG, WEBP and GIF allowed (Pillow's rare formats
are where its known bugs are), and pictures claiming billions of pixels are refused."""
import io

import pytest
from PIL import Image

from notesynth.services import avatars, safeimage, staffid
from notesynth.services import Invalid


def _pic(fmt, size=(40, 30)):
    b = io.BytesIO()
    Image.new("RGB", size, (90, 120, 200)).save(b, fmt)
    return b.getvalue()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP", "GIF"])
def test_everyday_formats_open(fmt):
    assert safeimage.open_image(_pic(fmt)).size == (40, 30)


@pytest.mark.parametrize("fmt", ["TIFF", "BMP", "PCX", "PPM"])
def test_other_formats_are_refused_before_decoding(fmt):
    with pytest.raises(Exception):
        safeimage.open_image(_pic(fmt))
    with pytest.raises(Invalid):
        staffid.prepare(_pic(fmt))


def test_a_decompression_bomb_is_refused(monkeypatch):
    monkeypatch.setattr(safeimage, "MAX_PIXELS", 1000)
    with pytest.raises(ValueError):
        safeimage.open_image(_pic("PNG", (100, 100)))


def test_avatar_upload_refuses_a_tiff(db):
    from notesynth.db import Institution, User
    db.add(Institution(name="U", email_domain="u.edu")); db.commit()
    u = User(institution_id=1, email="a@u.edu", display_name="A", password_hash="-"); db.add(u); db.commit()
    with pytest.raises(Invalid):
        avatars.save(db, u, _pic("TIFF"))
    assert avatars.save(db, u, _pic("JPEG"))["has_avatar"]
