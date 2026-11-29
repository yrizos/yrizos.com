import functools
import http.server
import threading

import pytest

import sitefiles


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args: object) -> None:
        pass


@pytest.fixture(scope="session", autouse=True)
def server():
    """Serve the built site on the port its baseURL was built for."""
    assert sitefiles.SITE.is_dir(), f"built site not found at {sitefiles.SITE}, run make test-e2e"
    handler = functools.partial(_QuietHandler, directory=str(sitefiles.SITE))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def _offline(route) -> None:
    """Only the local site is reachable, everything else is refused."""
    if route.request.url.startswith(sitefiles.BASE):
        route.continue_()
    else:
        route.abort()


@pytest.fixture
def page(context):
    """A page that is offline and fails its test on any local console or network error."""
    context.route("**/*", _offline)
    page = context.new_page()
    problems: list[str] = []

    page.on("pageerror", lambda error: problems.append(f"uncaught exception: {error}"))
    page.on(
        "console",
        lambda msg: msg.type == "error"
        and (msg.location.get("url") or sitefiles.BASE).startswith(sitefiles.BASE)
        and problems.append(f"console error: {msg.text}"),
    )
    page.on(
        "response",
        lambda r: r.url.startswith(sitefiles.BASE)
        and r.status >= 400
        and problems.append(f"HTTP {r.status}: {r.url}"),
    )
    page.on(
        "requestfailed",
        lambda r: r.url.startswith(sitefiles.BASE) and problems.append(f"request failed: {r.url}"),
    )

    yield page

    assert not problems, "browser problems:\n" + "\n".join(problems)
