from Controller.Controller import ControllerClass

class JsController(ControllerClass):
    def __init__(self):
        super().__init__()
        self.getFuncs = {
            "index": self.getIndex,
            "video": self.getViedo
        }
        self.postFuncs = {
        }

    def getViedo(self,value):
        file_name = "Model/js/video.js"
        movie_url = value
        print(f"[JsController] Getting JS file: {file_name}")
        try:
            with open(file_name, "r") as f:
                js_content = f.read()
                js_content = js_content.replace("{self.model.get_url()}",movie_url)
            return js_content, 200, "application/javascript; charset=utf-8", None   
        except FileNotFoundError:
            return "JavaScript file not found", 404, "text/plain; charset=utf-8", None
        
    def getIndex(self, value):
        fileName = f"Model/js/{value}"
        print(f"[JsController] Getting JS file: {fileName}")
        try:
            with open(fileName, "rb") as f:
                js_content = f.read()
            return js_content, 200, "application/javascript; charset=utf-8", None   
        except FileNotFoundError:
            return "JavaScript file not found", 404, "text/plain; charset=utf-8", None