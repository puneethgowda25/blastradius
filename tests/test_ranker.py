from app.models import Use
from app.ranker import rank


def use(name, state, public=False):
    return Use("t", f"//x/{name}", "f", state, public)


def test_running_public_first_and_stopped_last():
    uses = [use("vm", "stopped"), use("job", "configured"), use("api", "running"),
            use("web", "running", public=True)]
    assert [(level, u.short_name) for level, u in rank(uses)] == [
        ("HIGH", "web"), ("HIGH", "api"), ("MEDIUM", "job"), ("LOW", "vm")]
