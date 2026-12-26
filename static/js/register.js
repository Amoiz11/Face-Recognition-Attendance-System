document.addEventListener('DOMContentLoaded', function() {
    const passwordModal = document.getElementById('passwordModal');
    const adminPassword = document.getElementById('adminPassword');
    const passwordError = document.getElementById('passwordError');
    const submitPassword = document.getElementById('submitPassword');
    const closePasswordModal = document.getElementById('closePasswordModal');
    const startBtn = document.getElementById('startBtn');
    const retryBtn = document.getElementById('retryBtn');
    const captureBtn = document.getElementById('captureBtn');
    const formSection = document.getElementById('formSection');
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');
    const statusText = document.getElementById('statusText');
    const notification = document.getElementById('notification');
    const notificationName = document.getElementById('notificationName');
    const submitBtn = document.getElementById('submitBtn');
    const capturedImage = document.getElementById('capturedImage');
    const previewContainer = document.getElementById('previewContainer');

    // NEW ELEMENTS
    const duplicateError = document.getElementById('duplicateError');
    const duplicateMessage = document.getElementById('duplicateMessage');
    const parentPhone = document.getElementById('parentPhone');
    const phoneError = document.getElementById('phoneError');

    let stream = null;
    let capturedFaceData = null;

    // ===== CLOSE PASSWORD MODAL AND GO BACK TO HOME =====
    closePasswordModal.addEventListener('click', function() {
        window.location.href = '/';
    });

    // Password verification - Using API
    submitPassword.addEventListener('click', async function() {
        const password = adminPassword.value;

        try {
            const response = await fetch('/api/verify_password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ password: password })
            });

            const data = await response.json();

            if (data.status === 'success') {
                passwordModal.style.display = 'none';
                statusText.textContent = "Click 'Start Camera' to begin";
                startBtn.disabled = false;
                captureBtn.style.display = 'none';
                retryBtn.style.display = 'none';
            } else {
                passwordError.style.display = 'block';
                adminPassword.value = '';
                adminPassword.focus();
            }
        } catch (error) {
            console.error('Password verification error:', error);
            // Fallback to default password if API fails
            if (password === '12345') {
                passwordModal.style.display = 'none';
                statusText.textContent = "Click 'Start Camera' to begin";
                startBtn.disabled = false;
                captureBtn.style.display = 'none';
                retryBtn.style.display = 'none';
            } else {
                passwordError.style.display = 'block';
                adminPassword.value = '';
                adminPassword.focus();
            }
        }
    });

    adminPassword.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') submitPassword.click();
    });

    // AUTO FOCUS PASSWORD INPUT WITHOUT CLICKING
    setTimeout(function() {
        adminPassword.focus();
    }, 100);

    // Start camera - MIRROR FIXED! (SAME)
    startBtn.addEventListener('click', async function() {
        try {
            statusText.textContent = "Starting camera...";
            startBtn.disabled = true;
            startBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Starting...';

            const constraints = {
                video: {
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                    facingMode: 'user'
                }
            };

            try {
                stream = await navigator.mediaDevices.getUserMedia(constraints);
            } catch (err) {
                console.log("Trying fallback camera settings...");
                stream = await navigator.mediaDevices.getUserMedia({
                    video: true
                });
            }

            video.srcObject = stream;

            await new Promise(resolve => {
                if (video.readyState >= 2) {
                    resolve();
                } else {
                    video.onloadeddata = resolve;
                }
            });

            statusText.textContent = "Camera ready! Click 'Capture Face' when ready.";
            startBtn.style.display = 'none';
            retryBtn.style.display = 'flex';
            captureBtn.style.display = 'flex';

        } catch (err) {
            console.error("Camera error:", err);
            statusText.textContent = "Error: Could not access camera. Please check permissions.";
            startBtn.disabled = false;
            startBtn.innerHTML = '<i class="fas fa-play"></i> Start Camera';
            alert("Camera access denied or not found! Please allow camera access.");
        }
    });

    // Manual capture - MIRROR FIXED! (SAME)
    captureBtn.addEventListener('click', function() {
        if (!stream) {
            alert("Camera not started!");
            return;
        }

        try {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;

            const ctx = canvas.getContext('2d');

            // FLIP THE IMAGE TO FIX MIRROR EFFECT!
            ctx.save();
            ctx.scale(-1, 1);
            ctx.drawImage(video, -canvas.width, 0, canvas.width, canvas.height);
            ctx.restore();

            capturedFaceData = canvas.toDataURL('image/jpeg', 0.9);

            capturedImage.src = capturedFaceData;
            previewContainer.style.display = 'block';

            statusText.innerHTML = '<span style="color:#2ecc71;"><i class="fas fa-check-circle"></i> Face captured successfully!</span>';
            captureBtn.disabled = true;
            captureBtn.innerHTML = '<i class="fas fa-check"></i> Captured';

            formSection.classList.add('active');
            setTimeout(() => {
                formSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }, 300);

            console.log("Face captured successfully!");

        } catch (err) {
            console.error("Capture error:", err);
            alert("Error capturing image: " + err.message);
        }
    });

    // Retry button (SAME)
    retryBtn.addEventListener('click', function() {
        resetCamera();
    });

    function resetCamera() {
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
            stream = null;
        }

        video.srcObject = null;

        startBtn.style.display = 'flex';
        retryBtn.style.display = 'none';
        captureBtn.style.display = 'none';
        captureBtn.disabled = false;
        captureBtn.innerHTML = '<i class="fas fa-camera"></i> Capture Face';
        previewContainer.style.display = 'none';
        formSection.classList.remove('active');
        duplicateError.style.display = 'none'; // NEW: Hide duplicate error

        statusText.textContent = "Click 'Start Camera' to begin";
        startBtn.disabled = false;
        startBtn.innerHTML = '<i class="fas fa-play"></i> Start Camera';

        capturedFaceData = null;
    }

    // Phone number validation (NEW)
    parentPhone.addEventListener('input', function(e) {
        const phone = e.target.value;
        const phoneRegex = /^0?3[0-9]{2}[0-9]{7}$/;

        if (phone.length > 0) {
            if (!phoneRegex.test(phone)) {
                phoneError.style.display = 'block';
                e.target.style.borderColor = '#e74c3c';
            } else {
                phoneError.style.display = 'none';
                e.target.style.borderColor = '#2ecc71';
            }
        } else {
            phoneError.style.display = 'none';
            e.target.style.borderColor = '#ddd';
        }
    });

    // Form submission with AJAX (UPDATED)
    submitBtn.addEventListener('click', function() {
        const name = document.getElementById('studentName').value;
        const roll = document.getElementById('studentRoll').value;
        const section = document.getElementById('studentSection').value;
        const semester = document.getElementById('studentSemester').value;
        const parentPhoneValue = document.getElementById('parentPhone').value; // NEW

        if (!name || !roll || !section || !semester || !parentPhoneValue) { // UPDATED
            alert("Please fill in all fields!");
            return;
        }

        if (!capturedFaceData) {
            alert("Please capture a face image first!");
            return;
        }

        // Validate phone number
        const phoneRegex = /^0?3[0-9]{2}[0-9]{7}$/;
        if (!phoneRegex.test(parentPhoneValue)) {
            alert("Invalid phone number! Use format: 03001234567");
            document.getElementById('parentPhone').focus();
            return;
        }

        // SEND TO BACKEND (UPDATED)
        fetch('/save_student', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                name: name,
                roll: roll,
                section: section,
                semester: semester,
                parent_phone: parentPhoneValue, // NEW FIELD
                photo: capturedFaceData
            })
        })
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                console.log("Saved to backend!");
                notificationName.textContent = name;
                notification.style.display = 'flex';

                // Reset form
                document.getElementById('studentName').value = '';
                document.getElementById('studentRoll').value = '';
                document.getElementById('studentSection').value = '';
                document.getElementById('studentSemester').value = '';
                document.getElementById('parentPhone').value = ''; // NEW

                // Reset camera
                resetCamera();

                // Hide notification
                setTimeout(() => {
                    notification.classList.add('hidden');
                    setTimeout(() => {
                        notification.style.display = 'none';
                        notification.classList.remove('hidden');
                    }, 500);
                }, 3000);
            } else {
                // Handle duplicate errors (NEW)
                if (data.status === 'error') {
                    if (data.message.includes("already registered") || data.message.includes("Face already")) {
                        duplicateMessage.textContent = data.message;
                        duplicateError.style.display = 'flex';

                        // Scroll to error
                        setTimeout(() => {
                            duplicateError.scrollIntoView({ behavior: 'smooth', block: 'start' });
                        }, 100);
                    } else {
                        alert(data.message);
                    }
                } else {
                    alert("Save failed!");
                }
            }
        })
        .catch(err => {
            console.error("Save error:", err);
            alert("Error saving data!");
        });
    });

    // Make sure buttons are hidden initially (SAME)
    retryBtn.style.display = 'none';
    captureBtn.style.display = 'none';

    // NEW: Hide duplicate error on phone input
    parentPhone.addEventListener('focus', function() {
        duplicateError.style.display = 'none';
    });
});
