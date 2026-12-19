from html import escape
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound


def paint(code, language, attrs):
    if language in ("python","js","javascript","json","css","html","sql","bash","typescript","php") and len(code)<9000:
        try:
            return highlight(code, get_lexer_by_name(language), HtmlFormatter(nowrap=True,noclasses=True))
        except ClassNotFound:
            pass
    return escape(code)


def render_answer(text, creative):
    if not creative:
        return "<p>"+escape(text).replace("\n","<br>")+"</p>"
    parser=MarkdownIt("commonmark",{"html":False,"breaks":True,"highlight":paint})
    parser.enable("table")
    parser.disable(["image","link","autolink"])
    return parser.render(text)
