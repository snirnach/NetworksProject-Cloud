class MoviesModel:
    def __init__(self):
        self.movies = []
    
    def list_items(self):
        return self.movies
    
    def get_movie_by_id(self, movie_id):
        for movie in self.movies:
            if movie["id"] == movie_id:
                return movie
        return None