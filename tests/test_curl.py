import httpx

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
    req = httpx.Request(
        "GET", "https://api.example.com/", headers={"Authorization": "Bearer sk-secret"}
    )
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
    req = httpx.Request(
        "GET", "https://api.example.com/", headers={"Authorization": "Bearer sk-secret"}
    )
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
    command_lines = [line for line in curl.splitlines() if not line.startswith("#")]
    assert len(command_lines) == 1


def test_url_userinfo_password_redacted_username_kept():
    req = httpx.Request("GET", "https://user:s3cret@api.example.com/data")
    curl = to_curl(req)
    assert "s3cret" not in curl
    assert "user" in curl  # username is not a secret


def test_url_userinfo_kept_when_redact_false():
    req = httpx.Request("GET", "https://user:s3cret@api.example.com/data")
    assert "user:s3cret@" in to_curl(req, redact=False)


def test_sensitive_query_param_redacted_case_insensitive():
    req = httpx.Request("GET", "https://api.example.com/d?api_key=sk-SECRET&Token=abc&q=hi&page=2")
    curl = to_curl(req)
    assert "sk-SECRET" not in curl
    assert "abc" not in curl  # Token matched case-insensitively
    assert "q=hi" in curl  # non-sensitive params preserved
    assert "page=2" in curl


def test_query_secrets_kept_when_redact_false():
    req = httpx.Request("GET", "https://api.example.com/d?api_key=sk-SECRET")
    assert "sk-SECRET" in to_curl(req, redact=False)


def test_get_with_body_keeps_explicit_method():
    # curl treats -d as POST unless -X GET is given
    req = httpx.Request("GET", "https://api.example.com/d", content=b"hi")
    assert " -X GET " in to_curl(req)


def test_body_is_not_redacted_documented_limitation():
    req = httpx.Request("POST", "https://api.example.com/login", json={"password": "hunter2"})
    assert "hunter2" in to_curl(req)
