document.addEventListener('DOMContentLoaded', function() {
    const startBtn = document.getElementById('startBtn');
    const retryBtn = document.getElementById('retryBtn');
    const captureBtn = document.getElementById('captureBtn');
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');
    const statusText = document.getElementById('statusText');
    const successBox = document.getElementById('successBox');
    const alreadyMarkedBox = document.getElementById('alreadyMarkedBox');
    const errorBox = document.getElementById('errorBox');
    const studentName = document.getElementById('studentName');
    const studentRoll = document.getElementById('studentRoll');
    const dateStamp = document.getElementById('dateStamp');
    const timeStamp = document.getElementById('timeStamp');
    const alreadyStudentName = document.getElementById('alreadyStudentName');
    const alreadyStudentRoll = document.getElementById('alreadyStudentRoll');
    const alreadyTime = document.getElementById('alreadyTime');
    const remainingTime = document.getElementById('remainingTime');
    const errorTitle = document.getElementById('errorTitle');
    const errorMessage = document.getElementById('errorMessage');

    let stream = null;
    let capturedFaceData = null;

    // Start camera - MIRROR FIXED!
    startBtn.addEventListener('click', async function() {
        try {
            statusText.textContent = "Starting camera...";
            startBtn.disabled = true;
            startBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Starting...';

            // Get camera stream - NO MIRROR EFFECT
            stream = await navigator.mediaDevices.getUserMedia({ 
                video: { 
                    width: { ideal: 640 },
                    height: { ideal: 480 },
                    facingMode: 'user'
                } 
            });

            video.srcObject = stream;
            await new Promise(resolve => video.onloadeddata = resolve);

            statusText.textContent = "Camera ready! Show your face and click 'Scan Face'.";
            startBtn.style.display = 'none';
            retryBtn.style.display = 'flex';
            captureBtn.style.display = 'flex';

        } catch (err) {
            statusText.textContent = "Error: Could not access camera. Please check permissions.";
            startBtn.disabled = false;
            startBtn.innerHTML = '<i class="fas fa-play"></i> Start Camera';
            alert("Camera access denied or not found! Please allow camera access.");
        }
    });

    // Scan face and recognize automatically - MIRROR FIXED!
    captureBtn.addEventListener('click', async function() {
        if (!stream) {
            alert("Camera not started!");
            return;
        }

        try {
            statusText.textContent = "Scanning face and recognizing...";
            captureBtn.disabled = true;
            captureBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';

            // Capture photo
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            const ctx = canvas.getContext('2d');

            // FLIP THE IMAGE TO FIX MIRROR EFFECT!
            ctx.save();
            ctx.scale(-1, 1); // Flip horizontally
            ctx.drawImage(video, -canvas.width, 0, canvas.width, canvas.height);
            ctx.restore();

            // Get flipped image data
            capturedFaceData = canvas.toDataURL('image/jpeg', 0.9);

            // Send to backend for face recognition
            const res = await fetch('/recognize_and_mark', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    photo: capturedFaceData
                })
            });

            const result = await res.json();

            // Hide all boxes first
            successBox.style.display = 'none';
            alreadyMarkedBox.style.display = 'none';
            errorBox.style.display = 'none';

            if (result.status === 'success') {
                successBox.style.display = 'block';
                studentName.textContent = result.name;
                studentRoll.textContent = result.roll;
                dateStamp.textContent = result.date;
                timeStamp.textContent = result.time;
                statusText.innerHTML = '<span style="color:#2ecc71;"><i class="fas fa-check-circle"></i> Welcome ' + result.name + '! Attendance marked!</span>';

                // Auto stop camera after success
                setTimeout(() => {
                    resetCamera();
                }, 4000);

            } else if (result.status === 'already') {
                // 12 HOUR CHECK - Show already marked message
                alreadyMarkedBox.style.display = 'block';
                alreadyStudentName.textContent = result.name;
                alreadyStudentRoll.textContent = result.roll;
                alreadyTime.textContent = result.time;

                // Show remaining time
                const hours = result.remaining_hours || 0;
                const minutes = result.remaining_minutes || 0;
                remainingTime.textContent = `${hours}h ${minutes}m`;

                statusText.innerHTML = '<span style="color:#f39c12;"><i class="fas fa-clock"></i> Attendance already marked for ' + result.name + '</span>';

                // Auto stop camera
                setTimeout(() => {
                    resetCamera();
                }, 5000);

            } else if (result.status === 'not_recognized') {
                errorBox.style.display = 'block';
                errorTitle.textContent = "Face Not Recognized";
                errorMessage.textContent = result.message || "Your face is not registered in the system.";
                statusText.innerHTML = '<span style="color:#e74c3c;"><i class="fas fa-exclamation-triangle"></i> Face not recognized!</span>';

            } else {
                errorBox.style.display = 'block';
                errorTitle.textContent = "Error";
                errorMessage.textContent = result.message || "Something went wrong.";
                statusText.innerHTML = '<span style="color:#e74c3c;"><i class="fas fa-exclamation-triangle"></i> Error occurred!</span>';
            }

            captureBtn.disabled = false;
            captureBtn.innerHTML = '<i class="fas fa-camera"></i> Scan Face';

        } catch (err) {
            console.error("Recognition error:", err);
            errorBox.style.display = 'block';
            errorTitle.textContent = "Error";
            errorMessage.textContent = "Could not process image.";
            statusText.innerHTML = '<span style="color:#e74c3c;"><i class="fas fa-exclamation-triangle"></i> Error occurred!</span>';
            captureBtn.disabled = false;
            captureBtn.innerHTML = '<i class="fas fa-camera"></i> Scan Face';
        }
    });

    // Retry button
    retryBtn.addEventListener('click', function() {
        resetCamera();
    });

    function resetCamera() {
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
            stream = null;
        }
        video.srcObject = null;
        capturedFaceData = null;
        startBtn.style.display = 'flex';
        retryBtn.style.display = 'none';
        captureBtn.style.display = 'none';
        captureBtn.disabled = false;
        captureBtn.innerHTML = '<i class="fas fa-camera"></i> Scan Face';
        successBox.style.display = 'none';
        alreadyMarkedBox.style.display = 'none';
        errorBox.style.display = 'none';
        statusText.textContent = "Click 'Start Camera' to begin face recognition";
        startBtn.disabled = false;
        startBtn.innerHTML = '<i class="fas fa-play"></i> Start Camera';
    }

    // Make sure buttons are hidden initially
    retryBtn.style.display = 'none';
    captureBtn.style.display = 'none';
});
