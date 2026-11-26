from View.HtmlCode import HtmlCode

class RemovemovieHtmlCode(HtmlCode):
    def __init__(self, model):
        self.model = model

    def get_html(self):
        try:
            html = open("View/Media/removeMovie.html", "r", encoding="utf-8").read()
            movieListHtml = """"""
            movies = self.model.list_items()
            for movie_id, movie in movies:
                movieListHtml += f'<div class="movie-item"><div class="movie-title">{movie["title"]}</div><a class="remove-btn" href="/media/removemovie/{movie_id}">Remove</a></div>'
            html = html.replace("{movie-list}",movieListHtml)
            return html
        except FileNotFoundError:
            return "HTML file not found", 404, "text/plain; charset=utf-8", None