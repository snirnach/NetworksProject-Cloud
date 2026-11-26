from Controller.Controller import ControllerClass
from Model.Repository.MovieRepository import MovieRepository   
from Model.moviesModel import MoviesModel

class HomeController(ControllerClass):
    def __init__(self):
        super().__init__()
        self.getFuncs = {
            "index": self.getIndex
        }
        self.postFuncs = {
        }
        pass

    def getIndex(self, value):
        repository = MovieRepository()
        model = MoviesModel()
        model.movies = repository.list_items()
        return self.getHtml("home/index", model)

    



    
