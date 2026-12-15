"""The connector's sign-in page: a plain HTML form with the app's own username and password."""

from html import escape

AUTHORIZE_FIELDS = (
    "response_type", "client_id", "redirect_uri", "code_challenge", "code_challenge_method",
    "state", "scope", "resource",
)

_STYLE = """
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f5f5f4;margin:0;
display:flex;min-height:100vh;align-items:center;justify-content:center;color:#1c1917}
main{background:#fff;border-radius:12px;box-shadow:0 1px 3px rgba(0,0,0,.12);padding:28px;width:min(360px,90vw)}
h1{font-size:1.25rem;margin:0 0 4px}p{margin:0 0 16px;color:#57534e;font-size:.9rem;line-height:1.4}
label{display:block;font-size:.85rem;margin:12px 0 4px}
input[type=text],input[type=password]{width:100%;box-sizing:border-box;padding:10px;border:1px solid #d6d3d1;
border-radius:8px;font-size:1rem}
button{margin-top:20px;width:100%;padding:11px;border:0;border-radius:8px;background:#1c1917;color:#fff;
font-size:1rem;cursor:pointer}
.err{background:#fef2f2;color:#991b1b;border-radius:8px;padding:10px;font-size:.85rem;margin-bottom:12px}
"""


def _page(title: str, body: str) -> str:
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{escape(title)}</title><style>{_STYLE}</style></head><body><main>{body}</main></body></html>"
    )


def login_form(params: dict, client_name: str, redirect_host: str, error: str | None = None,
               username: str = "") -> str:
    hidden = "".join(
        f"<input type='hidden' name='{f}' value='{escape(params.get(f) or '', quote=True)}'>"
        for f in AUTHORIZE_FIELDS
    )
    err = f"<div class='err' role='alert'>{escape(error)}</div>" if error else ""
    return _page("Connect Claude", (
        "<h1>Connect Claude to Field Survey</h1>"
        f"<p><strong>{escape(client_name)}</strong> ({escape(redirect_host)}) wants to read survey data and "
        "save drafts as you. Sign in with your Field Survey admin account to allow it.</p>"
        f"{err}<form method='post' action='/oauth/authorize'>{hidden}"
        "<label for='u'>Username</label>"
        f"<input id='u' type='text' name='username' autocomplete='username' required "
        f"value='{escape(username, quote=True)}' autocapitalize='none'>"
        "<label for='p'>Password</label>"
        "<input id='p' type='password' name='password' autocomplete='current-password' required>"
        "<button type='submit'>Sign in and allow</button></form>"
    ))


def error_page(message: str) -> str:
    return _page("Cannot connect", f"<h1>Cannot connect</h1><p>{escape(message)}</p>")
