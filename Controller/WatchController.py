from Controller.Controller import ControllerClass
from Model.Repository.MovieRepository import MovieRepository
from Model.watchModel import watchModel

class WatchController(ControllerClass):
    def __init__(self):
        super().__init__()
        self.getFuncs = {
            "index": self.getIndex,
            "movie": self.getMovie,
            "js": self.getJs
        }
        self.postFuncs = {
        }


    def notFound(self):
        return "Route not found", 404, "text/plain; charset=utf-8", None
    
    def getIndex(self, value):
        return self.getHtml("watch/index")
    
    def getMovie(self, value):
        print(f"[WatchController] Getting movie: {value}")
        repository = MovieRepository()
        id = str(value).strip().strip("/")
        movie = repository.get_item(id)
        if movie is None:
            return "Movie not found", 404, "text/plain; charset=utf-8", None
        mpdPath = f"/media/movie/{movie['id']}/manifest.mpd"
        print(f"[WatchController] MPD Path: {mpdPath}")
        model = watchModel()
        model.movie = movie
        model.url = mpdPath
        model.movies = repository.list_items()
        model.movies = [m for m in model.movies if m[0] != id]
        return self.getHtml("watch/movie", model)
    
    def getJs(self, value):
        path = f"Model/js/{value}"
        print(f"[WatchController] Getting JS file: {path}")
        try:
            with open(path, "rb") as f:
                   js_content = f.read()
            return js_content, 200, "application/javascript; charset=utf-8", None
        except FileNotFoundError:
            return js_content, 200, "application/javascript; charset=utf-8", None
        except FileNotFoundError:
            return "JavaScript file not found", 404, "text/plain; charset=utf-8", None
    
    