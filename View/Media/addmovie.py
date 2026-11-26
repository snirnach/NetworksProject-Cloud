from View.HtmlCode import HtmlCode

class AddmovieHtmlCode(HtmlCode):
    def __init__(self, model):
        self.model = model

    def get_html(self):
        try:
            html = open("View/Media/addMovie.html", "r", encoding="utf-8").read()
            return html
        except FileNotFoundError:
            return "HTML file not found", 404, "text/plain; charset=utf-8", None