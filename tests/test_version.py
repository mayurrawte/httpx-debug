import re

import httpx_debug


def test_version_is_exposed():
    assert isinstance(httpx_debug.__version__, str)
    assert httpx_debug.__version__


def test_version_looks_like_a_version():
    assert re.match(r"^\d+\.\d+", httpx_debug.__version__)
