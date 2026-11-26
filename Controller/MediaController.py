import os
import re
import json
import uuid
import shutil
import threading
import subprocess

from Controller.Controller import ControllerClass
from Model.Repository.MovieRepository import MovieRepository
from Model.moviesModel import MoviesModel


UPLOAD_JOBS = {}


class MediaController(ControllerClass):
    def __init__(self):
        super().__init__()

        self.getFuncs = {
            "index": self.getIndex,
            "movie": self.getMovie,
            "addmovie": self.getAddMovie,
            "removemovie": self.getRemoveMovie,
            "status": self.getStatus
        }

        self.postFuncs = {
            "addmovie": self.postAddMovie
        }

    def type(self, file):
        f = file.lower()

        if f.endswith(".mpd"):
            return "application/dash+xml"
        if f.endswith(".webm"):
            return "video/webm"
        if f.endswith(".mp4"):
            return "video/mp4"
        if f.endswith(".m4s"):
            return "video/iso.segment"
        if f.endswith(".js"):
            return "application/javascript; charset=utf-8"
        if f.endswith(".css"):
            return "text/css; charset=utf-8"
        if f.endswith(".html"):
            return "text/html; charset=utf-8"
        if f.endswith(".jpg") or f.endswith(".jpeg"):
            return "image/jpeg"
        if f.endswith(".png"):
            return "image/png"

        return "application/octet-stream"

    def getIndex(self, value):
        return self.getHtml("media/index")

    def getMovie(self, value, headers=None):
        if headers is None:
            headers = {}

        id, file = value.split("/", 1)

        repository = MovieRepository()
        movie = repository.get_item(id)

        if movie is None:
            return "Movie not found", 404, "text/plain; charset=utf-8", {}

        file_path = f"View/{movie["path"]}/{file}"

        if not os.path.exists(file_path):
            return "File not found", 404, "text/plain; charset=utf-8", {}

        range_header = headers.get("range", None)

        if not range_header:
            with open(file_path, "rb") as f:
                data = f.read()
            return data, 200, self.type(file), {"Accept-Ranges": "bytes"}

        m = re.match(r"bytes=(\d*)-(\d*)", range_header)

        if not m:
            with open(file_path, "rb") as f:
                data = f.read()
            return data, 200, self.type(file), {"Accept-Ranges": "bytes"}

        start = m.group(1)
        end = m.group(2)

        if start == "" and end == "":
            with open(file_path, "rb") as f:
                data = f.read()
            return data, 200, self.type(file), {"Accept-Ranges": "bytes"}

        total = os.path.getsize(file_path)

        if start == "":
            n = int(end)
            start = max(total - n, 0)
            end = total - 1
        else:
            start = int(start)
            end = int(end) if end != "" else total - 1

        if start >= total:
            return "Requested range not satisfiable", 416, "text/plain; charset=utf-8", {
                "Content-Range": f"bytes */{total}",
                "Accept-Ranges": "bytes"
            }

        end = min(end, total - 1)
        length = end - start + 1

        with open(file_path, "rb") as f:
            f.seek(start)
            chunk = f.read(length)

        return chunk, 206, self.type(file), {
            "Content-Range": f"bytes {start}-{end}/{total}",
            "Accept-Ranges": "bytes"
        }

    def getAddMovie(self, value):
        return self.getHtml("Media/addmovie")

    def getRemoveMovie(self, value: str):
        if value:
            id = value.strip().strip("/")
            repository = MovieRepository()

            try:
                movie = repository.get_item(id)
                dir_path = f'View/{movie["path"]}'

                shutil.rmtree(dir_path)
                repository.remove_item(id)

                return b"", 303, "text/plain", {"Location": "/"}
            except:
                return b"", 300, "text/plain", {"Location": "/"}

        repository = MovieRepository()
        movies = repository.list_items()

        model = MoviesModel()
        model.movies = movies

        return self.getHtml("Media/removemovie", model)

    def getStatus(self, value):
        job_id = value.strip().strip("/")

        job = UPLOAD_JOBS.get(job_id)
        if job is None:
            return json.dumps({"status": "not_found"}), 404, "application/json; charset=utf-8", {}

        return json.dumps(job), 200, "application/json; charset=utf-8", {}

    def get_video_duration_seconds(self, file_path):
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            file_path
        ]

        out = subprocess.check_output(cmd, text=True)
        data = json.loads(out)
        return float(data["format"]["duration"])

    def format_duration(self, seconds):
        seconds = int(round(seconds))
        minutes = seconds // 60
        seconds = seconds % 60
        return f"{minutes:02d}:{seconds:02d}"

    def process_movie_job(self, job_id, new_id, fileDir, video_name, video_location):
        try:
            UPLOAD_JOBS[job_id]["status"] = "processing"
            UPLOAD_JOBS[job_id]["progress"] = 20

            duration_seconds = self.get_video_duration_seconds(video_location)
            duration_mmss = self.format_duration(duration_seconds)

            UPLOAD_JOBS[job_id]["progress"] = 30

            script_location = "tools/make_dash_webm.py"

            cmd = [
                "py",
                script_location,
                "-InFile",
                video_location,
                "-OutDir",
                fileDir,
                "-SegDur",
                "2"
            ]

            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )

            for raw_line in proc.stdout:
                line = raw_line.strip()

                if line.startswith("PROGRESS:"):
                    try:
                        script_progress = int(line.split(":", 1)[1])
                        UPLOAD_JOBS[job_id]["progress"] = 30 + int(script_progress * 0.6)
                    except:
                        pass

            rc = proc.wait()
            if rc != 0:
                raise subprocess.CalledProcessError(rc, cmd)

            UPLOAD_JOBS[job_id]["progress"] = 90

            repository = MovieRepository()
            movie = {
                "id": str(new_id),
                "title": video_name,
                "time": duration_mmss,
                "path": fileDir.removeprefix("View/")
            }

            repository.add_item(new_id, movie)

            UPLOAD_JOBS[job_id]["progress"] = 100
            UPLOAD_JOBS[job_id]["status"] = "done"
            UPLOAD_JOBS[job_id]["time"] = duration_mmss

        except Exception as e:
            UPLOAD_JOBS[job_id]["status"] = "error"
            UPLOAD_JOBS[job_id]["error"] = str(e)

    def postAddMovie(self, body, headers):
        if "content-type" not in headers:
            return json.dumps({"status": "bad_request"}), 400, "application/json; charset=utf-8", {}

        content_type = headers.get("content-type")
        fields, files = self.read_multipart(body, content_type)

        if "fileInput" not in files:
            return json.dumps({"status": "bad_request", "error": "fileInput missing"}), 400, "application/json; charset=utf-8", {}

        fileinfo = files["fileInput"]
        data = fileinfo["data"]

        repository = MovieRepository()
        new_id = repository.get_new_id()

        fileDir = f"View/Media/Movies/{new_id}"
        os.makedirs(fileDir, exist_ok=True)

        video_name = fields.get("title", "").strip()
        if not video_name:
            video_name = f"Movie {new_id}"

        video_location = f"{fileDir}/{new_id}.mp4"

        with open(video_location, "wb") as file:
            file.write(data)

        job_id = str(uuid.uuid4())

        UPLOAD_JOBS[job_id] = {
            "status": "uploaded",
            "movie_title": video_name,
            "movie_id": str(new_id)
        }

        t = threading.Thread(
            target=self.process_movie_job,
            args=(job_id, new_id, fileDir, video_name, video_location),
            daemon=True
        )
        t.start()

        return json.dumps({
            "status": "uploaded",
            "job_id": job_id,
            "movie_id": str(new_id)
        }), 202, "application/json; charset=utf-8", {}