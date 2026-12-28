"""B370: #47's transport with a system prompt text. #42's and #47's files are imported and not changed. ask() sends one request."""
import conditions                      # noqa: F401  puts #47 on the path
import cli_tools
from cli_tools import cli


def ask(system, messages, tools=(), **kw):
    original = cli.args

    def args(model, effort, prompt):
        out = original(model, effort, prompt)
        at = out.index("--system-prompt") + 1
        assert out[at] == ""
        return out[:at] + [system] + out[at + 1:]
    cli.args = args
    try:
        return cli_tools.ask(messages, tools, **kw)
    finally:
        cli.args = original
