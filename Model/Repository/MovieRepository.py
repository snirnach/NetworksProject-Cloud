from Model.Repository import IRepository
from Model.DB.MoviesDB import MoviesDB
import json

class MovieRepository(IRepository.IRepository):
    def __init__(self):
        self.db = MoviesDB

    def add_item(self, key, value):
        self.db[key] = value
        self.write_to_file()

    def get_item(self, key):
        return self.db.get(key, None)

    def remove_item(self, key):
        if key in self.db:
            del self.db[key]
        self.write_to_file()

    def list_items(self):
        return self.db.items()

    def update_item(self, key, value):
        if key in self.db:
            self.db[key] = value
        self.write_to_file()

    def get_new_id(self):
        i=1
        while str(i) in self.db:
            i+=1
        return str(i)
    
    def write_to_file(self):
        with open("Model/DB/moviesDB.txt","w",encoding="utf-8") as file:
            json.dump(self.db,file)

            
