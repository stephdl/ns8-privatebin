#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import os
import pathlib
import re
import subprocess

import pytest

EXPECTED = pathlib.Path(__file__).parent / "expected"
CREATORS = "127.0.0.0/8,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,::1/128,fc00::/7"


def parse_value(raw):
    """Read a value like PHP does for INI_SCANNER_NORMAL. A bare word stays as it is."""
    if not raw.startswith('"'):
        return raw
    value = ""
    i = 1
    while i < len(raw):
        char = raw[i]
        if char == "\\" and i + 1 < len(raw):
            # Inside double quotes only these three lose their backslash
            if raw[i + 1] in '"\\$':
                value += raw[i + 1]
            else:
                value += raw[i:i + 2]
            i += 2
        elif char == '"':
            assert raw[i + 1:].strip() == "", f"text after the closing quote: {raw!r}"
            return value
        elif raw.startswith("${", i):
            pytest.fail(f"PHP would expand a variable: {raw!r}")
        else:
            value += char
            i += 1
    pytest.fail(f"quote not closed: {raw!r}")


def parse_ini(text):
    """The sections of an INI text. A line that is not a section or a key = value fails."""
    sections = {}
    current = None
    for line in text.split("\n"):
        if line == "" or line.startswith(";"):
            continue
        header = re.fullmatch(r"\[(\w+)\]", line)
        if header:
            current = sections.setdefault(header.group(1), {})
            continue
        key, sep, raw = line.partition(" = ")
        assert sep and current is not None, f"not a directive: {line!r}"
        assert key not in current, f"directive twice: {line!r}"
        current[key] = parse_value(raw)
    return sections


def test_default_settings(config):
    config.run()
    assert config.read("conf.php") == (EXPECTED / "default.conf.php").read_text()
    assert config.read("php.ini") == (EXPECTED / "default.php.ini").read_text()
    assert config.read("nginx.conf") == (EXPECTED / "default.nginx.conf").read_text()


def test_discover_ldap_runs_last_and_must_succeed(config):
    config.run()
    assert [args for args, _ in config.calls] == [["discover-ldap"]]
    assert config.calls[0][1] == {"check": True}
    assert config.files_at_call == ["conf.php", "logo.env", "nginx.conf", "php.ini", "session.env"]


def test_discover_ldap_failure_stops_the_script(config):
    config.failure = subprocess.CalledProcessError(1, "discover-ldap")
    with pytest.raises(subprocess.CalledProcessError):
        config.run()


def test_only_the_expected_files(config):
    config.run()
    assert sorted(os.listdir(config.state)) == ["privatebin"]
    assert sorted(os.listdir(config.state / "privatebin")) == [
        "conf.php", "logo.env", "nginx.conf", "php.ini", "session.env"]


def test_settings_file_overrides_the_defaults_one_by_one(config):
    config.settings(name="Team notes")
    config.run()
    conf = parse_ini(config.read("conf.php"))
    assert conf["main"]["name"] == "Team notes"
    assert conf["main"]["sizelimit"] == "10485760"
    assert conf["expire"]["default"] == "1week"


TEXTS = [
    ('say "hi"', 'say "hi"'),
    ("back\\slash", "back\\slash"),
    ("ends with a backslash\\", "ends with a backslash\\"),
    ("price $5", "price $5"),
    ("${HOME} and $USER", "${HOME} and $USER"),
    ('\\"', '\\"'),
    ("\\$", "\\$"),
    ("semi; colon # hash = equal [section]", "semi; colon # hash = equal [section]"),
    ("line one\nline two", "line one line two"),
    ("windows\r\nbreak", "windows break"),
    ("old mac\rbreak", "old mac break"),
    ("trailing break\n", "trailing break"),
]


@pytest.mark.parametrize("field", ["name", "notice", "info"])
@pytest.mark.parametrize("text, value", TEXTS)
def test_text_setting_stays_inside_its_value(config, field, text, value):
    config.settings(**{field: text})
    config.run()
    conf = parse_ini(config.read("conf.php"))
    assert conf["main"][field] == value
    # A line break must not open a directive, a quote must not close the value early
    assert set(conf["main"]) == {
        "name", "basepath", "discussion", "opendiscussion", "burnafterreadingselected",
        "fileupload", "sizelimit", "qrcode", "languageselection", "templateselection",
        "template"} | {field}
    assert list(conf) == ["main", "expire", "expire_options", "traffic", "model", "model_options"]


def test_text_with_a_line_break_cannot_add_a_section(config):
    config.settings(info='first\n[traffic]\nlimit = 0\ncreators = ""', private_creators=False, rate_limit=30)
    config.run()
    conf = parse_ini(config.read("conf.php"))
    assert conf["main"]["info"] == 'first [traffic] limit = 0 creators = ""'
    assert conf["traffic"] == {"limit": "30"}


def test_escaped_quote_text_is_written_with_backslashes(config):
    config.settings(name='a"b\\c$d')
    config.run()
    assert 'name = "a\\"b\\\\c\\$d"\n' in config.read("conf.php")


def test_empty_name_falls_back_to_privatebin(config):
    config.settings(name="")
    config.run()
    assert parse_ini(config.read("conf.php"))["main"]["name"] == "PrivateBin"


def test_empty_notice_and_info_write_no_line(config):
    config.settings(notice="", info="")
    config.run()
    main = parse_ini(config.read("conf.php"))["main"]
    assert "notice" not in main and "info" not in main


def test_language_default_is_written_unless_auto(config):
    config.settings(language_default="fr")
    config.run()
    assert parse_ini(config.read("conf.php"))["main"]["languagedefault"] == "fr"
    config.settings(language_default="auto")
    config.run()
    assert "languagedefault" not in parse_ini(config.read("conf.php"))["main"]


@pytest.mark.parametrize("setting, key, default", [
    ("open_discussion", "opendiscussion", "false"),
    ("burn_after_reading_selected", "burnafterreadingselected", "false"),
    ("file_upload", "fileupload", "false"),
    ("qrcode", "qrcode", "true"),
    ("language_selection", "languageselection", "true"),
])
def test_flag_follows_its_setting(config, setting, key, default):
    flags = {"opendiscussion": "false", "burnafterreadingselected": "false", "fileupload": "false",
             "qrcode": "true", "languageselection": "true"}
    flags[key] = "false" if default == "true" else "true"
    config.settings(**{setting: flags[key] == "true"})
    config.run()
    main = parse_ini(config.read("conf.php"))["main"]
    assert {name: main[name] for name in flags} == flags


def test_discussion_stays_on(config):
    config.settings(discussion=False)
    config.run()
    assert parse_ini(config.read("conf.php"))["main"]["discussion"] == "true"


def test_default_expiration_is_written(config):
    config.settings(expire_default="1day")
    config.run()
    assert parse_ini(config.read("conf.php"))["expire"] == {"default": "1day"}


ALL_EXPIRE = [
    ("5min", "300"), ("10min", "600"), ("1hour", "3600"), ("1day", "86400"),
    ("1week", "604800"), ("1month", "2592000"), ("1year", "31536000"), ("never", "0"),
]


@pytest.mark.parametrize("last", range(len(ALL_EXPIRE)))
def test_longest_expiration_cuts_the_list(config, last):
    config.settings(expire_max=ALL_EXPIRE[last][0])
    config.run()
    assert list(parse_ini(config.read("conf.php"))["expire_options"].items()) == ALL_EXPIRE[:last + 1]


@pytest.mark.parametrize("size, limit, body, memory", [
    (1, "1048576", "3M", "128M"),
    ("5", "5242880", "7M", "128M"),
    (10, "10485760", "12M", "128M"),
    (16, "16777216", "18M", "128M"),
    (17, "17825792", "19M", "132M"),
    (100, "104857600", "102M", "464M"),
])
def test_size_limit_reaches_the_three_files(config, size, limit, body, memory):
    config.settings(size_limit=size)
    config.run()
    assert parse_ini(config.read("conf.php"))["main"]["sizelimit"] == limit
    assert config.read("php.ini") == f"upload_max_filesize={body}\npost_max_size={body}\nmemory_limit={memory}\n"
    assert config.read("nginx.conf").startswith(f"client_max_body_size {body};\n")


@pytest.mark.parametrize("values, limit", [
    ({"private_creators": True, "ldap_domain": "", "rate_limit": 30}, "0"),
    ({"private_creators": False, "ldap_domain": "ad.example.org", "rate_limit": 30}, "0"),
    ({"private_creators": True, "ldap_domain": "ad.example.org", "rate_limit": 30}, "0"),
    ({"private_creators": False, "ldap_domain": "", "rate_limit": 30}, "30"),
    ({"private_creators": False, "ldap_domain": "", "rate_limit": 5}, "5"),
    ({"private_creators": False, "ldap_domain": "", "rate_limit": "7"}, "7"),
    ({"private_creators": False, "ldap_domain": "", "rate_limit": 0}, "0"),
])
def test_rate_limit(config, values, limit):
    config.settings(**values)
    config.run()
    traffic = parse_ini(config.read("conf.php"))["traffic"]
    assert traffic["limit"] == limit
    assert traffic.get("creators") == (CREATORS if values["private_creators"] else None)


def test_default_nginx_has_no_login_rule(config):
    config.run()
    nginx = config.read("nginx.conf")
    for word in ("location", "_login_required", "_auth", "@login", "auth_request", "rewrite", "proxy_pass"):
        assert word not in nginx


def test_user_domain_protects_the_editor_and_the_writes(config):
    config.settings(ldap_domain="ad.example.org")
    config.run()
    assert config.read("nginx.conf") == (EXPECTED / "ldap.nginx.conf").read_text()


def test_user_domain_login_rules(config):
    config.settings(ldap_domain="ad.example.org")
    config.run()
    nginx = config.read("nginx.conf")
    index = nginx.split("location = /index.php {")[1].split("\n}\n")[0]
    assert 'if ($request_method !~ ^(GET|HEAD)$) {\n        rewrite ^ /_login_required last;' in index
    assert 'if ($args = "") {\n        rewrite ^ /_login_required last;' in index
    login_required = nginx.split("location = /_login_required {")[1].split("\n}\n")[0]
    assert "internal;" in login_required
    assert "auth_request /_auth/check;" in login_required
    assert "error_page 401 = @login;" in login_required
    check = nginx.split("location = /_auth/check {")[1].split("\n}\n")[0]
    assert "internal;" in check
    assert "proxy_pass http://127.0.0.1:9080;" in check
    assert "return 401;" in nginx.split("location @login {")[1]
    assert "return 302 /_auth/login;" in nginx.split("location @login {")[1]


def test_session_secret_is_private(config):
    old = os.umask(0o022)
    try:
        config.run()
    finally:
        os.umask(old)
    path = config.state / "privatebin/session.env"
    assert path.stat().st_mode & 0o777 == 0o600
    assert re.fullmatch(r"SESSION_SECRET=[0-9a-f]{64}\n", path.read_text())


def test_session_secret_is_private_with_an_open_umask(config):
    old = os.umask(0)
    try:
        config.run()
    finally:
        os.umask(old)
    assert (config.state / "privatebin/session.env").stat().st_mode & 0o777 == 0o600


def test_session_secret_differs_between_modules(config, tmp_path_factory, monkeypatch):
    config.run()
    first = config.read("session.env")
    other = tmp_path_factory.mktemp("other")
    monkeypatch.chdir(other)
    config.state = other
    config.run()
    assert config.read("session.env") != first


def test_second_run_keeps_the_secret_and_changes_no_file(config):
    config.run()
    before = config.snapshot()
    config.run()
    assert config.snapshot() == before
    assert (config.state / "privatebin/session.env").stat().st_mode & 0o777 == 0o600


def test_existing_secret_is_kept(config):
    (config.state / "privatebin").mkdir()
    (config.state / "privatebin/session.env").write_text("SESSION_SECRET=kept\n")
    config.run()
    assert config.read("session.env") == "SESSION_SECRET=kept\n"


def test_logo_env_without_icon(config):
    config.run()
    assert config.read("logo.env") == "LOGO_VOLUME=\n"


def test_logo_env_with_icon(config, monkeypatch):
    monkeypatch.setenv("AGENT_STATE_DIR", "/var/lib/state1")
    (config.state / "privatebin").mkdir()
    (config.state / "privatebin/icon.svg").write_text("<svg/>")
    config.run()
    assert config.read("logo.env") == (
        "LOGO_VOLUME=--volume=/var/lib/state1/privatebin/icon.svg:/var/www/img/icon.svg:ro,z\n")


def test_logo_env_uses_the_current_directory_without_a_state_variable(config):
    (config.state / "privatebin").mkdir()
    (config.state / "privatebin/icon.svg").write_text("<svg/>")
    config.run()
    where = os.getcwd()
    assert config.read("logo.env") == f"LOGO_VOLUME=--volume={where}/privatebin/icon.svg:/var/www/img/icon.svg:ro,z\n"


def test_logo_env_follows_the_icon(config, monkeypatch):
    monkeypatch.setenv("AGENT_STATE_DIR", "/s")
    (config.state / "privatebin").mkdir()
    icon = config.state / "privatebin/icon.svg"
    icon.write_text("<svg/>")
    config.run()
    icon.unlink()
    config.run()
    assert config.read("logo.env") == "LOGO_VOLUME=\n"
