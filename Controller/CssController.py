from Controller.Controller import ControllerClass

class CssController(ControllerClass):
    def __init__(self):
        super().__init__()
        self.getFuncs = {
            "index": self.getIndex
        }
        self.postFuncs = {
        }

    def getIndex(self, value):
        fileName = f"Model/css/{value}"
        print(f"[CssController] Getting css file: {fileName}")
        try:
            with open(fileName, "rb") as f:
                css_content = f.read()
            return css_content, 200, "text/css; charset=utf-8", None   
        except FileNotFoundError:
            return "CSS file not found", 404, "text/plain; charset=utf-8", None