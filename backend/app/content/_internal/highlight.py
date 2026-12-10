from __future__ import annotations

from pygments import highlight as _pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexer import Lexer
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

_PLAIN = {"", "text", "plain", "plaintext", "txt"}

_formatter = HtmlFormatter(nowrap=True)


def _lexer(language: str) -> Lexer | None:
    if language.lower() in _PLAIN:
        return None
    try:
        return get_lexer_by_name(language, stripnl=False, ensurenl=False)
    except ClassNotFound:
        return None


def highlight(code: str, language: str, _attrs: str) -> str:
    lexer = _lexer(language)
    if lexer is None:
        return ""
    return _pygments_highlight(code, lexer, _formatter)
