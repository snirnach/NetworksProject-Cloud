import json

MoviesDB = {}
with open("Model/DB/moviesDB.txt","rb") as db:
    MoviesDB = json.load(db)
