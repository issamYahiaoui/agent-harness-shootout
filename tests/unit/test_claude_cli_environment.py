"""The Claude Code CLI the harness starts must not pick up the host's own Claude Code setup."""

from shootout.adapters.harnesses.claude_agent_harness import cli_environment


def test_clears_the_hosts_claude_code_and_anthropic_variables() -> None:
    host = {
        "PATH": "/usr/bin",
        "HOME": "/home/me",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_USER_EMAIL": "someone@example.com",
        "CLAUDE_CODE_SESSION_ID": "session",
        "CCR_SESSION_PROFILE": "profile",
        "ANTHROPIC_AUTH_TOKEN": "token",
        "ANTHROPIC_MODEL": "a-model",
    }
    env = cli_environment(host, "http://127.0.0.1:9000", "/tmp/run-home")

    assert env["CLAUDE_CODE_USER_EMAIL"] == ""
    assert env["CLAUDE_CODE_SESSION_ID"] == ""
    assert env["CLAUDECODE"] == ""
    assert env["CCR_SESSION_PROFILE"] == ""
    assert env["ANTHROPIC_AUTH_TOKEN"] == ""
    assert env["ANTHROPIC_MODEL"] == ""
    assert "PATH" not in env
    assert "HOME" not in env


def test_points_the_cli_at_the_local_endpoint_with_its_own_config() -> None:
    host = {"ANTHROPIC_BASE_URL": "https://api.anthropic.com", "CLAUDE_CONFIG_DIR": "/home/me"}
    env = cli_environment(host, "http://127.0.0.1:9000", "/tmp/run-home")

    assert env["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:9000"
    assert env["ANTHROPIC_API_KEY"] == "shootout-local-endpoint"
    assert env["CLAUDE_CONFIG_DIR"] == "/tmp/run-home"
    assert env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] == "1"


def test_sends_the_sdks_entrypoint_whatever_the_host_set() -> None:
    inside_claude_code = cli_environment(
        {"CLAUDE_CODE_ENTRYPOINT": "cli"}, "http://127.0.0.1:9000", "/tmp/run-home"
    )
    plain_shell = cli_environment({}, "http://127.0.0.1:9000", "/tmp/run-home")

    assert inside_claude_code["CLAUDE_CODE_ENTRYPOINT"] == "sdk-py"
    assert inside_claude_code == plain_shell
