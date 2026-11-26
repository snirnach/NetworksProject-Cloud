from View.HtmlCode import HtmlCode

class MovieHtmlCode(HtmlCode):
    def __init__(self, model):
        self.model = model

    def get_html(self):
        try:
            html = open("View/home/index.html", "r", encoding="utf-8").read()
            img_url = self.model.get_image_url()
            html = html.replace('{self.model.get_movie_url()}',self.model.get_movie_url()).replace('{self.model.get_image_url()}',img_url).replace('{self.model.get_title()}',self.model.get_title()).replace('{self.model.get_time()}',self.model.get_time())
            
            return html
        except FileNotFoundError:
            return "HTML file not found", 404, "text/plain; charset=utf-8", None
        return 