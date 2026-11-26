
from View.HtmlCode import HtmlCode


class WatchHtmlCode(HtmlCode):
    def __init__(self, model=None):
        super().__init__(model)
    
    def get_html(self):
        try:
            html = open("View/watch/index.html", "r", encoding="utf-8").read()
            return html
        except FileNotFoundError:
            return "HTML file not found", 404, "text/plain; charset=utf-8", None