from View.HtmlCode import HtmlCode

class IndexHtmlCode(HtmlCode):
    def __init__(self, model):
        self.model = model

    def get_html(self):
        videos = self.model.list_items()
        videos_html = ""
        for video in videos:
            movie_path= f"/movie/{video[0]}"
            video_html = open("View/home/movie.html", "r", encoding="utf-8").read()
            movie_url = "watch/movie/"+video[0]
            image_url = f"media/movie/{video[0]}/img.jpg"
            video_html = video_html.replace('{movie_url}',movie_url).replace('{image_url}',image_url).replace('{title}',video[1]["title"]).replace('{time}',video[1]["time"])
            videos_html+=video_html
        try:
            html = open("View/home/index.html", "r", encoding="utf-8").read()
            html = html.replace('{movies}',videos_html)
            return html
        except FileNotFoundError:
            return "HTML file not found", 404, "text/plain; charset=utf-8", None
        return 
        