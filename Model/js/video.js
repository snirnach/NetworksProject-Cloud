(function () {{
        var url = "{self.model.get_url()}";
        var paused = true;
        var isBuffering = false;
        var player = dashjs.MediaPlayer().create();

        player.initialize(document.querySelector("#videoPlayer"), url, true);
        player.updateSettings({
            streaming: {
                jumpGaps: true,
                smallGapLimit: 0.2
            }
        });

        const controls = document.getElementById("controls");
        const videoPlayer = document.getElementById("videoPlayer");
        const playButton = document.getElementById("playButton");
        const progressBar = document.getElementById("progressBar");
        const qualityBtn = document.getElementById("qualityBtn");
        const qualityMenu = document.getElementById("qualityMenu");
        const fullscreenButton = document.getElementById("fullscreenButton");
        const volumeBtn = document.getElementById("volumeBtn");
        const volumeBar = document.getElementById("volume");
        const timeDisplay = document.getElementById("timeDisplay");
        const back = document.getElementById("back");
        const play = document.getElementById("play");
        const forward = document.getElementById("forward");

        function updateCenterIcon() {
            play.classList.remove("fa-play", "fa-pause", "fa-spinner", "fa-spin");

            if (isBuffering) {
                play.classList.add("fa-spinner", "fa-spin");
            } else if (paused) {
                play.classList.add("fa-play");
            } else {
                play.classList.add("fa-pause");
            }
        }

        function updatePlayButtonIcon() {
            playButton.classList.remove("fa-play", "fa-pause");
            playButton.classList.add(paused ? "fa-play" : "fa-pause");
        }

        play.addEventListener("click", togglePlayButton);
        back.addEventListener("click", backwardTime);
        forward.addEventListener("click", forwarTime);

        volumeBar.value = videoPlayer.volume * 100;

        addQualityOption("Auto", "auto");

        function addQualityOption(text, value){
            const item = document.createElement("div");
            item.className = "quality-item";
            item.textContent = text;

            item.onclick = function(){

                qualityBtn.textContent = text;
                qualityMenu.classList.add("hidden");

                if(value === "auto"){
                    player.updateSettings({
                        streaming:{
                            abr:{
                                autoSwitchBitrate:{
                                    video:true
                                }
                            }
                        }
                    });
                }else{
                    player.updateSettings({
                        streaming:{
                            abr:{
                                autoSwitchBitrate:{
                                    video:false
                                }
                            }
                        }
                    });

                    player.setQualityFor("video", parseInt(value));
                }
            };

            qualityMenu.appendChild(item);
        }
        qualityBtn.onclick = function(){
        qualityMenu.classList.toggle("hidden");
        };

        document.addEventListener("click", function(e){
            if(!e.target.closest("#qualityDropdown")){
                qualityMenu.classList.add("hidden");
            }
        });
        player.on(dashjs.MediaPlayer.events.STREAM_INITIALIZED, function() {
            const bitrates = player.getBitrateInfoListFor("video") || [];
            console.log("Available bitrates:", bitrates);

            qualityMenu.innerHTML = "";
            addQualityOption("Auto", "auto");

            bitrates
                .slice()
                .sort((a, b) => b.height - a.height)
                .forEach((bitrate) => {
                    addQualityOption(bitrate.height + "p", bitrate.qualityIndex);
                });

            qualityBtn.textContent = "Auto";

            const videoTime = player.duration();
            console.log("Video duration:", videoTime);
            progressBar.max = videoTime;
            progressBar.value = 0;
            progressBar.step = 0.1;

            const currentTime = formatTime(player.time());
            const totalTime = formatTime(player.duration());
            timeDisplay.textContent = `${currentTime} / ${totalTime}`;

            updatePlayButtonIcon();
            updateCenterIcon();
        });

        player.on(dashjs.MediaPlayer.events.PLAYBACK_TIME_UPDATED, function() {{
            if (player.duration()) {{
                progressBar.value = player.time();
                const currentTime = formatTime(player.time());
                const totalTime = formatTime(player.duration());
                timeDisplay.textContent = `${currentTime} / ${totalTime}`;
            }}
        }});

        player.on(dashjs.MediaPlayer.events.PLAYBACK_PLAYING, function () {
            paused = false;
            isBuffering = false;
            updatePlayButtonIcon();
            updateCenterIcon();
        });

        player.on(dashjs.MediaPlayer.events.PLAYBACK_PAUSED, function () {
            paused = true;
            isBuffering = false;
            updatePlayButtonIcon();
            updateCenterIcon();
        });

        player.on(dashjs.MediaPlayer.events.BUFFER_EMPTY, function () {
            if (!paused) {
                isBuffering = true;
                updateCenterIcon();
            }
        });

        player.on(dashjs.MediaPlayer.events.BUFFER_LOADED, function () {
            isBuffering = false;
            updateCenterIcon();
        });

        player.on(dashjs.MediaPlayer.events.BUFFER_LEVEL_UPDATED, function() {
            renderProgress();
        });

        videoPlayer.addEventListener("waiting", function () {
            if (!paused) {
                isBuffering = true;
                updateCenterIcon();
            }
        });

        videoPlayer.addEventListener("stalled", function () {
            if (!paused) {
                isBuffering = true;
                updateCenterIcon();
            }
        });

        videoPlayer.addEventListener("playing", function () {
            paused = false;
            isBuffering = false;
            updatePlayButtonIcon();
            updateCenterIcon();
        });

        videoPlayer.addEventListener("canplay", function () {
            if (!paused) {
                isBuffering = false;
                updateCenterIcon();
            }
        });

        function getFsElement() {
            return document.fullscreenElement || document.webkitFullscreenElement || document.msFullscreenElement;
        }

        function isFsEnabled() {
            return !!(document.fullscreenEnabled || document.webkitFullscreenEnabled || document.msFullscreenEnabled);
        }

        function requestFs(el) {
            if (el.requestFullscreen) return el.requestFullscreen();
            if (el.webkitRequestFullscreen) return el.webkitRequestFullscreen();
            if (el.msRequestFullscreen) return el.msRequestFullscreen();
            return Promise.reject(new Error("Fullscreen API not available"));
        }

        function exitFs() {
            if (document.exitFullscreen) return document.exitFullscreen();
            if (document.webkitExitFullscreen) return document.webkitExitFullscreen();
            if (document.msExitFullscreen) return document.msExitFullscreen();
            return Promise.reject(new Error("Exit fullscreen API not available"));
        }

        function syncFsIcon() {
            const on = !!getFsElement();
            fullscreenButton.classList.toggle("fa-compress", on);
            fullscreenButton.classList.toggle("fa-expand", !on);
        }

        document.addEventListener("fullscreenchange", syncFsIcon);
        document.addEventListener("webkitfullscreenchange", syncFsIcon);
        document.addEventListener("MSFullscreenChange", syncFsIcon);
        syncFsIcon();

        async function toggleFullscreen() {
            try {
                if (!isFsEnabled()) {
                    console.warn("Fullscreen is not supported in this browser/context");
                    return;
                }

                const container = document.getElementById("videoContainer");
                if (!getFsElement()) {
                    await requestFs(container);
                } else {
                    await exitFs();
                }
            } catch (e) {
                console.warn("Fullscreen failed:", e);
            } finally {
                syncFsIcon();
            }
        }

        playButton.addEventListener("click", function () {{
            togglePlayButton();
        }});

        volumeBar.addEventListener("input", function () {{
            videoPlayer.volume = volumeBar.value / 100;
            if (videoPlayer.volume === 0) {
                player.setMute(true);
                volumeBtn.classList.remove("fa-volume-up");
                volumeBtn.classList.add("fa-volume-off");
            } else {
                player.setMute(false);
                volumeBtn.classList.remove("fa-volume-off");
                volumeBtn.classList.add("fa-volume-up");
            }
        }});

        progressBar.addEventListener("input", function () {{
            renderProgress()
            safeSeek(progressBar.value);
        }});

        fullscreenButton.addEventListener("click", function () {{
            toggleFullscreen();
        }});

        videoPlayer.addEventListener("pointerdown", e => {

            if (e.pointerType === "mouse") {
                togglePlayButton()
            }

            if (e.pointerType === "touch") {
                resetTimer()
            }

            if (e.pointerType === "pen") {
                resetTimer()
            }

        });

        videoPlayer.addEventListener("dblclick", function () {{
            toggleFullscreen();
        }});

        volumeBtn.addEventListener("click", function () {
            if (player.isMuted() || videoPlayer.volume === 0) {
                player.setMute(false);
                if (videoPlayer.volume === 0) {
                    videoPlayer.volume = 1;
                    volumeBar.value = 100;
                }
                volumeBtn.classList.remove("fa-volume-off");
                volumeBtn.classList.add("fa-volume-up");
            } else {
                player.setMute(true);
                volumeBtn.classList.remove("fa-volume-up");
                volumeBtn.classList.add("fa-volume-off");
            }
        });

        function togglePlayButton() {
            if (paused) {
                paused = false;
                isBuffering = false;
                player.play();
            } else {
                paused = true;
                isBuffering = false;
                player.pause();
            }

            updatePlayButtonIcon();
            updateCenterIcon();
        }

        function renderProgress() {
            var duration = player.duration();
            if (!duration || duration <= 0) return;

            var timePlayed = player.time();
            var timeBuffed = player.getBufferLength("video");
            var timePercent = (progressBar.value / duration) * 100;
            var bufferedPercent = ((timePlayed + timeBuffed) / duration) * 100;

            if (timePercent < 5) {
                timePercent += 0.15;
            }

            if (bufferedPercent > 100) bufferedPercent = 100;
            if (timePercent > 100) timePercent = 100;
            if (bufferedPercent < timePercent) bufferedPercent = timePercent;

            progressBar.style.background = `
                linear-gradient(to right,
                rgb(0, 150, 255) 0%,
                rgb(0, 150, 255) ${timePercent}%,
                white ${timePercent}%,
                white ${bufferedPercent}%,
                gray ${bufferedPercent}%,
                gray 100%
                )
            `;
        }

        document.addEventListener("mousemove", resetTimer);
        document.addEventListener("mousedown", resetTimer);
        document.addEventListener("keydown", keydown);

        let inactiveTimer = null;
        const inactiveTime = 2000;

        function resetTimer() {
            showControls();
            clearTimeout(inactiveTimer);
            inactiveTimer = setTimeout(hideControls, inactiveTime);
        }

        function showControls() {
            controls.classList.remove("hidden");
            videoPlayer.classList.remove("hidden");
            back.classList.remove("hidden");
            play.classList.remove("hidden");
            forward.classList.remove("hidden");
        }

        function hideControls() {
            controls.classList.add("hidden");
            videoPlayer.classList.add("hidden");
            back.classList.add("hidden");
            play.classList.add("hidden");
            forward.classList.add("hidden");
        }

        function backwardTime() {
            safeSeek(player.time() - 5);
        }

        function forwarTime() {
            safeSeek(player.time() + 5);
        }

        function keydown(e) {
            resetTimer();
            switch (e.key) {
                case "ArrowLeft":
                    backwardTime();
                    break;
                case "ArrowRight":
                    forwarTime();
                    break;
                case " ":
                    e.preventDefault();
                    togglePlayButton();
                    break;
            }
        }

        function safeSeek(t) {
            t = Number(t) || 0;
            if (t <= 0) t = 0.07;

            const dur = player.duration();
            if (dur && t >= dur) t = Math.max(dur - 0.07, 0.07);

            const wasPaused = paused;

            if (!wasPaused) {
                isBuffering = true;
                updateCenterIcon();
            }

            player.seek(t);

            if (!wasPaused) {
                setTimeout(function () {
                    player.play();
                }, 0);
            }
        }

        updatePlayButtonIcon();
        updateCenterIcon();
        resetTimer();
    }})();

    function formatTime(seconds) {
        seconds = Math.floor(seconds);
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        const s = seconds % 60;
        const mm = String(m).padStart(2, "0");
        const ss = String(s).padStart(2, "0");
        if (h > 0) {
            return `${h}:${mm}:${ss}`;
        }
        return `${mm}:${ss}`;
    }