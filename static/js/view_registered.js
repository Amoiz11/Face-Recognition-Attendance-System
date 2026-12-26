// ===== PASSWORD GATE =====
let DEFAULT_PASSWORD = "12345";

if (!sessionStorage.getItem("view_authenticated")) {
    document.getElementById("passwordModal").style.display = "flex";
}

// ===== CLOSE PASSWORD MODAL AND GO BACK TO HOME =====
document.getElementById("closePasswordModal").addEventListener("click", function() {
    window.location.href = "/";
});

document.getElementById("submitPassword").onclick = async function () {
    const val = document.getElementById("adminPassword").value;

    try {
        // Try to verify via API first
        const response = await fetch('/api/verify_password', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ password: val })
        });

        const data = await response.json();

        if (data.status === 'success') {
            sessionStorage.setItem("view_authenticated", "true");
            document.getElementById("passwordModal").style.display = "none";
        } else {
            document.getElementById("passwordError").style.display = "block";
            document.getElementById("adminPassword").value = "";
            document.getElementById("adminPassword").focus();
        }
    } catch (error) {
        // Fallback to default password if API fails
        if (val === DEFAULT_PASSWORD) {
            sessionStorage.setItem("view_authenticated", "true");
            document.getElementById("passwordModal").style.display = "none";
        } else {
            document.getElementById("passwordError").style.display = "block";
            document.getElementById("adminPassword").value = "";
            document.getElementById("adminPassword").focus();
        }
    }
};

document.getElementById("adminPassword").addEventListener("keypress", function (e) {
    if (e.key === "Enter") document.getElementById("submitPassword").click();
});

// AUTO FOCUS PASSWORD INPUT WITHOUT CLICKING
setTimeout(function() {
    document.getElementById("adminPassword").focus();
}, 100);

// ===== UPDATE STUDENT CARD IN DOM - COMPLETELY FIXED =====
function updateStudentCard(originalRoll, studentData) {
    console.log("Updating card for original roll:", originalRoll, "with new data:", studentData);

    // Find the card by original roll
    let card = document.getElementById('card-' + originalRoll);

    if (!card) {
        console.error("Card not found for roll:", originalRoll);
        return;
    }

    // Get all elements that need updating
    const img = card.querySelector('.student-img');
    const nameEl = card.querySelector('.student-name');
    const rollDisplayEl = card.querySelector('[id^="roll-display-"]');
    const sectionDisplayEl = card.querySelector('[id^="section-display-"]');
    const menuItems = card.querySelectorAll('.menu-item');

    // Update photo with cache-busting timestamp
    if (img) {
        const newSrc = `/static/faces/${studentData.roll}.jpg?t=${Date.now()}`;
        console.log("Updating image src to:", newSrc);
        img.src = newSrc;
        img.id = 'img-' + studentData.roll;
    }

    // Update name
    if (nameEl) {
        nameEl.textContent = studentData.name;
        nameEl.id = 'name-' + studentData.roll;
    }

    // Update roll display text
    if (rollDisplayEl) {
        rollDisplayEl.textContent = 'Roll: ' + studentData.roll;
        rollDisplayEl.id = 'roll-display-' + studentData.roll;
    }

    // Update section display text
    if (sectionDisplayEl) {
        sectionDisplayEl.textContent = 'Section: ' + studentData.section;
        sectionDisplayEl.id = 'section-display-' + studentData.roll;
    }

    // If roll changed, update card ID and data attribute, and menu handlers
    if (originalRoll !== studentData.roll) {
        console.log("Roll changed from", originalRoll, "to", studentData.roll);

        // Update card attributes
        card.setAttribute('data-roll', studentData.roll);
        card.id = 'card-' + studentData.roll;

        // Update menu item onclick handlers
        if (menuItems.length >= 2) {
            menuItems[0].setAttribute('onclick', `editStudent('${studentData.roll}')`);
            menuItems[1].setAttribute('onclick', `deleteStudent('${studentData.roll}', '${studentData.name}')`);
        }
    }

    console.log("Card updated successfully!");
}

// ===== 3 DOTS MENU TOGGLE =====
function toggleMenu(btn) {
    // Close all other menus first
    document.querySelectorAll('.menu-dropdown').forEach(menu => {
        if (menu !== btn.nextElementSibling) {
            menu.classList.remove('show');
        }
    });

    // Toggle current menu
    const dropdown = btn.nextElementSibling;
    dropdown.classList.toggle('show');
}

// Close menu when clicking outside
document.addEventListener('click', function(e) {
    if (!e.target.closest('.menu-container')) {
        document.querySelectorAll('.menu-dropdown').forEach(menu => {
            menu.classList.remove('show');
        });
    }
});

// ===== EDIT STUDENT =====
let currentEditRoll = null;
let editStream = null;
let newPhotoData = null;

async function editStudent(roll) {
    currentEditRoll = roll;

    // Close menu
    document.querySelectorAll('.menu-dropdown').forEach(menu => {
        menu.classList.remove('show');
    });

    // Fetch student data
    try {
        const response = await fetch(`/api/get_student/${roll}`);
        const data = await response.json();

        if (data.status === 'success') {
            const student = data.student;

            // Fill form with student data
            document.getElementById('editName').value = student.name;
            document.getElementById('editRoll').value = student.roll;
            document.getElementById('editSection').value = student.section;
            document.getElementById('editSemester').value = student.semester;
            document.getElementById('editParentPhone').value = student.parent_phone || '';

            // Show current photo
            const currentPhoto = document.getElementById('currentPhoto');
            currentPhoto.src = `/static/faces/${student.roll}.jpg?t=${Date.now()}`;
            currentPhoto.style.display = 'block';
            document.getElementById('editVideo').style.display = 'none';

            // Reset camera
            newPhotoData = null;
            if (editStream) {
                editStream.getTracks().forEach(track => track.stop());
                editStream = null;
            }
            document.getElementById('editStartBtn').style.display = 'inline-flex';
            document.getElementById('editCaptureBtn').style.display = 'none';

            // Show modal
            document.getElementById('editModal').classList.add('show');
        } else {
            showNotification('❌ Student not found!');
        }
    } catch (error) {
        console.error('Error fetching student:', error);
        showNotification('❌ Error loading student data!');
    }
}

// Edit Camera Functions
document.getElementById('editStartBtn').addEventListener('click', async function() {
    try {
        editStream = await navigator.mediaDevices.getUserMedia({ 
            video: { width: { ideal: 640 }, height: { ideal: 480 } } 
        });

        const video = document.getElementById('editVideo');
        video.srcObject = editStream;

        document.getElementById('currentPhoto').style.display = 'none';
        video.style.display = 'block';

        document.getElementById('editStartBtn').style.display = 'none';
        document.getElementById('editCaptureBtn').style.display = 'inline-flex';
    } catch (err) {
        alert('Could not access camera!');
    }
});

document.getElementById('editCaptureBtn').addEventListener('click', function() {
    const video = document.getElementById('editVideo');
    const canvas = document.getElementById('editCanvas');
    const ctx = canvas.getContext('2d');

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    // Flip horizontally
    ctx.save();
    ctx.scale(-1, 1);
    ctx.drawImage(video, -canvas.width, 0, canvas.width, canvas.height);
    ctx.restore();

    newPhotoData = canvas.toDataURL('image/jpeg', 0.9);

    // Show captured photo
    const currentPhoto = document.getElementById('currentPhoto');
    currentPhoto.src = newPhotoData;
    currentPhoto.style.display = 'block';
    video.style.display = 'none';

    // Stop camera
    if (editStream) {
        editStream.getTracks().forEach(track => track.stop());
        editStream = null;
    }

    document.getElementById('editStartBtn').style.display = 'inline-flex';
    document.getElementById('editCaptureBtn').style.display = 'none';
});

// Close edit modal button
document.getElementById('closeEditModalBtn').addEventListener('click', closeEditModal);

// Save Edit - FIXED FOR REAL-TIME UPDATES
document.getElementById('saveEditBtn').addEventListener('click', async function() {
    const name = document.getElementById('editName').value.trim();
    const roll = document.getElementById('editRoll').value.trim().toUpperCase();
    const section = document.getElementById('editSection').value;
    const semester = document.getElementById('editSemester').value;
    const parentPhone = document.getElementById('editParentPhone').value.trim();

    if (!name || !roll || !section || !semester) {
        alert('Please fill in all required fields!');
        return;
    }

    // Store original roll before update
    const originalRoll = currentEditRoll;

    try {
        const response = await fetch('/api/update_student', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                original_roll: originalRoll,
                name: name,
                roll: roll,
                section: section,
                semester: semester,
                parent_phone: parentPhone,
                photo: newPhotoData
            })
        });

        const data = await response.json();

        if (data.status === 'success') {
            showNotification('✅ Student updated successfully!');

            // CLOSE MODAL FIRST
            closeEditModal();

            // UPDATE THE STUDENT CARD IN DOM WITHOUT RELOADING
            updateStudentCard(originalRoll, {
                name: name,
                roll: roll,
                section: section
            });

        } else {
            alert(data.message || 'Error updating student!');
        }
    } catch (error) {
        console.error('Error updating student:', error);
        showNotification('❌ Error updating student!');
    }
});

// Cancel Edit
document.getElementById('cancelEditBtn').addEventListener('click', closeEditModal);

function closeEditModal() {
    document.getElementById('editModal').classList.remove('show');

    // Stop camera if running
    if (editStream) {
        editStream.getTracks().forEach(track => track.stop());
        editStream = null;
    }

    newPhotoData = null;
    currentEditRoll = null;
}

// ===== DELETE STUDENT =====
async function deleteStudent(roll, name) {
    // Close menu
    document.querySelectorAll('.menu-dropdown').forEach(menu => {
        menu.classList.remove('show');
    });

    if (confirm(`⚠️ Are you sure you want to delete ${name} (${roll})?\n\nThis action cannot be undone!`)) {
        try {
            const response = await fetch('/api/delete_student', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ roll: roll })
            });

            const data = await response.json();

            if (data.status === 'success') {
                showNotification(`🗑️ ${name} deleted successfully!`);

                // Remove card from DOM
                const card = document.getElementById('card-' + roll);
                if (card) {
                    card.remove();
                }

                // Update total count
                const totalElement = document.getElementById('totalStudents');
                if (totalElement) {
                    const currentTotal = parseInt(totalElement.textContent);
                    totalElement.textContent = currentTotal - 1;
                }

                // Show no data message if no students left
                const remainingCards = document.querySelectorAll('.student-card');
                if (remainingCards.length === 0) {
                    document.getElementById('noData').style.display = 'block';
                }
            } else {
                alert(data.message || 'Error deleting student!');
            }
        } catch (error) {
            console.error('Error deleting student:', error);
            showNotification('❌ Error deleting student!');
        }
    }
}

// ===== CLEAR ALL DATA =====
function confirmClearData() {
    if (confirm('🚨 FINAL WARNING: This will permanently delete all data!\n\n• All registered students\n• All attendance records\n• All student photos\n\nThis action cannot be undone!\n\nAre you absolutely sure?')) {

        if (confirm('⚠️ LAST CHANCE: This is your final warning! Delete everything?')) {

            fetch('/clear_all_data', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    alert('✅ ' + data.message);
                    setTimeout(() => {
                        location.reload();
                    }, 1500);
                } else {
                    alert('❌ Error: ' + data.message);
                }
            })
            .catch(error => {
                alert('❌ System Error: ' + error);
            });
        }
    }
}

// ===== NOTIFICATION =====
function showNotification(message) {
    const notification = document.getElementById('notification');
    const notificationText = document.getElementById('notificationText');
    notificationText.textContent = message;
    notification.classList.add('show');

    setTimeout(() => {
        notification.classList.remove('show');
    }, 3000);
}
