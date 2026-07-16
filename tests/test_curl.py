import httpx
import pytest

from httpx_debug import to_curl


def test_simple_get_has_no_explicit_method():
    req = httpx.Request("GET", "https://api.example.com/users")
    curl = to_curl(req)
    assert curl.startswith("curl ")
    assert " -X " not in curl
    assert curl.rstrip().endswith("https://api.example.com/users")


def test_non_get_method_is_explicit():
    req = httpx.Request("DELETE", "https://api.example.com/users/1")
    assert " -X DELETE " in to_curl(req)


def test_query_params_preserved_in_url():
    req = httpx.Request("GET", "https://api.example.com/users", params={"page": "2", "q": "a b"})
    curl = to_curl(req)
    assert "page=2" in curl
    assert "q=a+b" in curl or "q=a%20b" in curl


def test_headers_included():
    req = httpx.Request("GET", "https://api.example.com/", headers={"X-Custom": "yes"})
    assert "X-Custom: yes" in to_curl(req)


def test_host_and_content_length_skipped():
    req = httpx.Request("POST", "https://api.example.com/", json={"a": 1})
    curl = to_curl(req)
    assert "content-length" not in curl.lower()
    assert "host:" not in curl.lower()


def test_authorization_redacted_by_default():
    req = httpx.Request("GET", "https://api.example.com/", headers={"Authorization": "Bearer sk-secret"})
    curl = to_curl(req)
    assert "sk-secret" not in curl
    assert "Authorization: <redacted>" in curl


def test_redaction_covers_common_secret_headers():
    req = httpx.Request(
        "GET",
        "https://api.example.com/",
        headers={"X-API-Key": "k123", "Cookie": "session=abc"},
    )
    curl = to_curl(req)
    assert "k123" not in curl
    assert "session=abc" not in curl


def test_redact_false_keeps_secrets():
    req = httpx.Request("GET", "https://api.example.com/", headers={"Authorization": "Bearer sk-secret"})
    assert "Bearer sk-secret" in to_curl(req, redact=False)


def test_custom_redact_headers():
    req = httpx.Request("GET", "https://api.example.com/", headers={"X-Tenant": "acme"})
    curl = to_curl(req, redact_headers={"x-tenant"})
    assert "acme" not in curl
    assert "X-Tenant: <redacted>" in curl


def test_json_body_included_as_data():
    req = httpx.Request("POST", "https://api.example.com/users", json={"name": "mayur"})
    curl = to_curl(req)
    assert '-d \'{"name": "mayur"}\'' in curl or '-d \'{"name":"mayur"}\'' in curl


def test_body_with_single_quotes_is_shell_safe():
    req = httpx.Request("POST", "https://api.example.com/", content=b"it's fine")
    curl = to_curl(req)
    # shlex-style quoting: the result must be a single shell token containing the text
    assert "it" in curl and "fine" in curl
    import shlex

    # the command must round-trip through a shell tokenizer without error
    tokens = shlex.split(curl)
    assert "it's fine" in tokens


def test_binary_body_omitted_with_comment():
    req = httpx.Request("POST", "https://api.example.com/", content=b"\xff\xfe\x00\x01")
    curl = to_curl(req)
    assert "-d" not in curl
    assert "# binary request body (4 bytes) not shown" in curl


def test_streamed_body_noted_not_consumed():
    def gen():
        yield b"chunk"

    req = httpx.Request("POST", "https://api.example.com/", content=gen())
    curl = to_curl(req)
    assert "streamed" in curl
    assert "-d" not in curl


def test_output_is_single_command_line_plus_optional_comment():
    req = httpx.Request("GET", "https://api.example.com/")
    curl = to_curl(req)
    command_lines = [l for l in curl.splitlines() if not l.startswith("#")]
    assert len(command_lines) == 1
