DEBUG = True

_real_print = print

def print(*args, **kwargs):
    if DEBUG:
        _real_print(*args, **kwargs)

class ControllerClass:
    getFuncs = {}
    postFuncs = {}

    def __init__(self):
        pass
    def control(self, route,body, method="GET",headers={}):
        dest = route.split("/",1)[0] if "/" in route else route
        value = route.split("/",1)[-1] if "/" in route else ""

        if method == "GET":
            if(dest in self.getFuncs):
                return self.getFuncs[dest](value)
            else:
                return self.getFuncs["index"](dest)
        if method == "POST":
            if(dest in self.postFuncs):
                return self.postFuncs[dest](body,headers)
            else:
                return self.postFuncs["index"](dest)
    def notFound(self):
        return self.getHtml("shared/notFound")

    def getHtml(self, route = "", model=None):
        filename = f"View/{route}" if route != "" else "View/home/index"
        classLocation = filename.replace("/",".")
        print(f"[{self.__class__.__name__}] Loading HTML for route '{route}' from '{classLocation}'")
        try:
            module = __import__(classLocation, fromlist=[""])
            htmlClass = getattr(module, route.split("/")[-1].capitalize() + "HtmlCode")
            htmlInstance = htmlClass(model)
            html = htmlInstance.get_html()
            HEADER = """
            <header class="topbar">
                <a class="home-btn" href="/">
                    Home
                </a>
            </header>
            """
            html = html.replace("<body>", f"<body>{HEADER}", 1)
            return html, 200, "text/html; charset=utf-8",None
        except (ImportError, AttributeError) as e:
            print(f"[{self.__class__.__name__}] Error loading HTML for route '{route}': {e}")
            return "HTML file not found", 404, "text/plain; charset=utf-8", None
        
    def get_headers(self, lines):
        headers={}
        for line in lines:
            if b":" in line:
                key,value = line.split(b":",1)
                headers[key.decode().lower()] = value.decode().strip()
        return headers
    
    def read_multipart(self,body:bytes,content_type:str):
        if "boundary" not in content_type:
            return {},{}
        
        boundary = content_type.split("boundary=")[1]
        boundary_bytes = ("--"+boundary).encode()
        fields = {}
        files = {}
        parts = body.split(boundary_bytes)
        for part in parts:
            if not part or part == b"--\r\n":
                continue
            if part.startswith(b"\r\n"):
                part = part[2:]
            if part.endswith(b"\r\n"):
                part = part[:-2]
            if part.endswith(b"--"):
                part = part[:-2]
            if b"\r\n\r\n" not in part:
                continue
            header_bytes, data = part.split(b"\r\n\r\n",1)
            headers = header_bytes.decode()
            if "Content-Disposition" not in headers:
                continue
            name = None
            fileName=None
            for header in headers.split(";"):
                header = header.strip()
                if header.startswith("name="):
                    name = header.split("=")[1].strip('"')
                elif header.startswith("filename="):
                    fileName = header.split("=")[1].strip('"')
            if not name:
                continue

            if fileName:
                files[name]={"filename":fileName,"data":data}
            else:
                fields[name] = data.decode()
        return fields , files

            
        
        
    
    

