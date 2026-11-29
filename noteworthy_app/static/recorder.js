
    const startRecord = document.getElementById("start-recording");
    const stopRecord = document.getElementById("stop-recording");
    const recordMessage = document.getElementById("record-message");
    const partsList = document.getElementById("record-list");
    const timeDisplay = document.getElementById("timer");

    const SPLIT_THRESHOLD = Math.floor(10.8 * 1024 * 1024);

    let displayStream = null;
    let audioStream = null;
    let mediaRecorder = null;
    let isRecording = false;
    let partNumber = 0;

    let startTime = 0;
    let elapsedTime = 0;
    let interval = null;

    startRecord.addEventListener("click", async () => {
      try {
        displayStream = await navigator.mediaDevices.getDisplayMedia({
          video: true,
          audio: true
        });

        const audioTracks = displayStream.getAudioTracks();
        if (audioTracks.length === 0) {
          displayStream.getTracks().forEach((t) => t.stop());
          recordMessage.textContent = "No audio track received. Please enable tab audio when picking a tab to record.";
          return;
        }

        displayStream.getVideoTracks().forEach((t) => t.stop());

        audioStream = new MediaStream(audioTracks);
        partsList.innerHTML = "";
        partNumber = 0;
        isRecording = true;

        audioTracks[0].onended = () => endRecording();

        startRecord.disabled = true;
        stopRecord.disabled = false;
        startNewSegment();

        if (interval) return;
        startTime = Date.now() - elapsedTime;
        interval = setInterval(updateDisplay, 1000);

      } catch (err) {
        recordMessage.textContent = `Capture failed: ${err.message}`;
      }
    });

    stopRecord.addEventListener("click", endRecording);

    function endRecording() {
      if (!isRecording) return;
      isRecording = false;

      if (mediaRecorder && mediaRecorder.state !== "inactive") {
        mediaRecorder.stop();
      }
      if (audioStream) {
        audioStream.getTracks().forEach((t) => t.stop());
      }

      startRecord.disabled = false;
      stopRecord.disabled = true;
      recordMessage.textContent = " ";
      timeDisplay.textContent = " ";
      clearInterval(interval);
      interval = null;
      elapsedTime = 0;
    }

    function startNewSegment() {
      if (!isRecording) return;

      partNumber++;
      const currentPart = partNumber;
      const chunks = [];
      let currentBytes = 0;
      let rotating = false;

      mediaRecorder = new MediaRecorder(audioStream);

      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunks.push(event.data);
          currentBytes += event.data.size;

          const currentMB = (currentBytes / (1024 * 1024)).toFixed(2);
          recordMessage.textContent = `Recording... Part ${currentPart}: (${currentMB} MB / 11.00 MB)`;

          if (currentBytes >= SPLIT_THRESHOLD && !rotating && mediaRecorder.state === "recording") {
            rotating = true;
            mediaRecorder.stop();
          }
        }
      };

      mediaRecorder.onstop = () => {
        const mimeType = mediaRecorder.mimeType || "audio/webm";
        const ext = mimeType.includes("mp4") ? "mp4" : mimeType.includes("ogg") ? "ogg" : "webm";
        const segmentBlob = new Blob(chunks, { type: mimeType });

        if (segmentBlob.size > 0) {
          renderRecording(segmentBlob, currentPart, ext);
        }

        if (isRecording) {
          startNewSegment();
        }
      };

      mediaRecorder.start(1000);
    }

    function renderRecording(blob, index, ext) {
      const url = URL.createObjectURL(blob);
      const sizeMB = (blob.size / (1024 * 1024)).toFixed(2);

      const li = document.createElement("li");
      const label = document.createElement("label");
      label.textContent = `Part ${index}: `;

      const audio = document.createElement("audio");
      audio.controls = true;
      audio.src = url;

      const link = document.createElement("a");
      link.href = url;
      link.download = `audio-part-${index}.${ext}`;
      link.textContent = " Download";

      li.append(label, audio, link);
      partsList.appendChild(li);
    }

    function formatTime(ms) {
      const totalSeconds = Math.floor(ms / 1000);
      const hours = String(Math.floor(totalSeconds / 3600)).padStart(2, '0');
      const minutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, '0');
      const seconds = String(totalSeconds % 60).padStart(2, '0');
      return `${hours}:${minutes}:${seconds}`;
    }

    function updateDisplay() {
      elapsedTime = Date.now() - startTime;
      timeDisplay.textContent = formatTime(elapsedTime);
    }
