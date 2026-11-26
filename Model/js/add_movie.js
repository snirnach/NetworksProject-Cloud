const form = document.getElementById("uploadForm");
const uploadButton = document.getElementById("uploadButton");
const titleInput = document.getElementById("titleInput");
const fileInput = document.getElementById("fileInput");

const uploadingBox = document.getElementById("uploadingBox");
const uploadingText = document.getElementById("uploadingText");

const progressBox = document.getElementById("progressBox");
const progressFill = document.getElementById("progressFill");
const progressPercent = document.getElementById("progressPercent");
const statusText = document.getElementById("statusText");

const errorBox = document.getElementById("errorBox");
const successBox = document.getElementById("successBox");

let currentInterval = null;

function showElement(el){
    el.classList.remove("hidden");
}

function hideElement(el){
    el.classList.add("hidden");
}

function setFormEnabled(enabled){
    titleInput.disabled = !enabled;
    fileInput.disabled = !enabled;
}

function resetProgress(){
    progressFill.style.width = "0%";
    progressPercent.innerText = "0%";
    statusText.innerText = "Waiting...";
}

function setProgress(value){
    const progress = Math.max(0, Math.min(100, Number(value) || 0));
    progressFill.style.width = progress + "%";
    progressPercent.innerText = progress + "%";
}

function showError(message){
    errorBox.innerText = message;
    showElement(errorBox);
}

function hideError(){
    errorBox.innerText = "";
    hideElement(errorBox);
}

function showSuccess(message){
    successBox.innerText = message;
    showElement(successBox);
}

function hideSuccess(){
    successBox.innerText = "";
    hideElement(successBox);
}

function backToReadyState(){
    hideElement(uploadingBox);
    hideElement(progressBox);
    uploadButton.classList.remove("hidden");
    setFormEnabled(true);
}

function startUploadingState(){
    hideError();
    hideSuccess();
    resetProgress();
    hideElement(progressBox);
    uploadButton.classList.add("hidden");
    setFormEnabled(false);
    uploadingText.innerText = "Uploading movie to server...";
    showElement(uploadingBox);
}

function startProgressState(){
    hideElement(uploadingBox);
    showElement(progressBox);
}

form.addEventListener("submit", async function(e){
    e.preventDefault();

    const file = fileInput.files[0];

    if(!file || file.size === 0){
        showError("Please choose a valid movie file.");
        return;
    }

    if(currentInterval){
        clearInterval(currentInterval);
        currentInterval = null;
    }

    hideError();
    hideSuccess();
    resetProgress();

    const formData = new FormData(form);

    startUploadingState();

    try{
        const res = await fetch("/media/addmovie", {
            method: "POST",
            body: formData
        });

        let data = null;
        try{
            data = await res.json();
        }catch{
            throw new Error("Server returned an invalid response.");
        }

        if(!res.ok){
            throw new Error(data.error || data.status || "Upload failed.");
        }

        if(!data.job_id){
            throw new Error("Missing job id from server.");
        }

        startProgressState();
        statusText.innerText = "Movie uploaded to server. Starting processing...";
        setProgress(data.progress ?? 0);

        pollStatus(data.job_id);

    }catch(err){
        backToReadyState();
        showError(err.message || "Upload failed.");
    }
});

function pollStatus(jobId){
    currentInterval = setInterval(async function(){
        try{
            const res = await fetch("/media/status/" + encodeURIComponent(jobId), {
                method: "GET"
            });

            let data = null;
            try{
                data = await res.json();
            }catch{
                throw new Error("Invalid status response from server.");
            }

            if(!res.ok){
                throw new Error(data.error || data.status || "Failed to fetch status.");
            }

            if(typeof data.progress !== "undefined"){
                setProgress(data.progress);
            }

            if(data.status){
                if(data.status === "uploaded"){
                    statusText.innerText = "Movie uploaded to server.";
                }
                else if(data.status === "processing"){
                    statusText.innerText = "Processing movie...";
                }
                else if(data.status === "done"){
                    setProgress(100);
                    statusText.innerText = "Movie added successfully.";
                    clearInterval(currentInterval);
                    currentInterval = null;

                    hideElement(progressBox);
                    showSuccess("Movie added successfully.");

                    setTimeout(function(){
                        window.location = "/";
                    }, 1200);
                    return;
                }
                else if(data.status === "error"){
                    throw new Error(data.error || "Movie processing failed.");
                }
                else{
                    statusText.innerText = data.status;
                }
            }

        }catch(err){
            if(currentInterval){
                clearInterval(currentInterval);
                currentInterval = null;
            }

            backToReadyState();
            showError(err.message || "Something went wrong.");
        }
    }, 1000);
}