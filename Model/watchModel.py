class watchModel:
    def __init__(self):
        self.name = "WatchModel"
        self.movies = []

    def get_title(self):
        return self.movie["title"] if self.movie else "Unknown Movie"
    
    def get_url(self):
        return self.url
    
    def list_items(self):
        return self.movies
