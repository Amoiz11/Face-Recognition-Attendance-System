// ===== PASSWORD GATE =====
document.addEventListener('DOMContentLoaded', function () {
    // Fetch current password from server
    fetchCurrentPassword();

    const passwordModal = document.getElementById('passwordModal');
    const passwordInput = document.getElementById('adminPassword');
    const passwordError = document.getElementById('passwordError');
    const submitPassword = document.getElementById('submitPassword');
    const closePasswordModal = document.getElementById('closePasswordModal');
    const mainPanel = document.getElementById('mainPanel');

    // Notification Channels Variables
    const smsToggle = document.getElementById('smsToggle');
    const whatsappToggle = document.getElementById('whatsappToggle');
    const smsChannel = document.getElementById('smsChannel');
    const whatsappChannel = document.getElementById('whatsappChannel');
    const smsStatus = document.getElementById('smsStatus');
    const whatsappStatus = document.getElementById('whatsappStatus');

    // Password Change Elements
    const currentPassword = document.getElementById('currentPassword');
    const newPassword = document.getElementById('newPassword');
    const confirmPassword = document.getElementById('confirmPassword');
    const changePasswordBtn = document.getElementById('changePasswordBtn');
    const strengthBar = document.getElementById('strengthBar');
    const passwordMatch = document.getElementById('passwordMatch');

    let CORRECT_PASSWORD = "12345";

    // ===== CLOSE PASSWORD MODAL AND GO BACK TO HOME =====
    closePasswordModal.addEventListener('click', function() {
        window.location.href = '/';
    });

    // Fetch current password
    async function fetchCurrentPassword() {
        try {
            // Try to get from localStorage first (for this session)
            const storedPass = localStorage.getItem('admin_password');
            if (storedPass) {
                CORRECT_PASSWORD = storedPass;
            }
        } catch (e) {
            console.log('Could not access localStorage');
        }
    }

    // Notification Channels Logic
    function updateNotificationChannels(activeChannel) {
        if (activeChannel === 'sms') {
            smsToggle.checked = true;
            whatsappToggle.checked = false;
            smsChannel.classList.remove('inactive');
            smsChannel.classList.add('active');
            whatsappChannel.classList.remove('active');
            whatsappChannel.classList.add('inactive');
            smsStatus.textContent = 'ACTIVE';
            smsStatus.className = 'channel-status status-active';
            whatsappStatus.textContent = 'INACTIVE';
            whatsappStatus.className = 'channel-status status-inactive';
            showNotification('📱 SMS notifications activated');
        } else {
            smsToggle.checked = false;
            whatsappToggle.checked = true;
            smsChannel.classList.remove('active');
            smsChannel.classList.add('inactive');
            whatsappChannel.classList.remove('inactive');
            whatsappChannel.classList.add('active');
            smsStatus.textContent = 'INACTIVE';
            smsStatus.className = 'channel-status status-inactive';
            whatsappStatus.textContent = 'ACTIVE';
            whatsappStatus.className = 'channel-status status-active';
            showNotification('💬 WhatsApp notifications activated');
        }
    }

    smsToggle.addEventListener('change', function() {
        if (this.checked) {
            updateNotificationChannels('sms');
        }
    });

    whatsappToggle.addEventListener('change', function() {
        if (this.checked) {
            updateNotificationChannels('whatsapp');
        }
    });

    // Initialize channels (default: SMS active)
    updateNotificationChannels('sms');

    // Password Logic - Using API
    submitPassword.addEventListener('click', async function () {
        const password = passwordInput.value;

        try {
            // Try to verify via API first
            const response = await fetch('/api/verify_password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ password: password })
            });

            const data = await response.json();

            if (data.status === 'success') {
                passwordModal.style.display = 'none';
                mainPanel.style.display = 'block';
                loadDashboardStats();
                setInterval(loadDashboardStats, 30000);
            } else {
                passwordError.style.display = 'block';
                passwordInput.value = '';
                passwordInput.focus();
            }
        } catch (error) {
            // Fallback to default password if API fails
            if (password === CORRECT_PASSWORD) {
                passwordModal.style.display = 'none';
                mainPanel.style.display = 'block';
                loadDashboardStats();
                setInterval(loadDashboardStats, 30000);
            } else {
                passwordError.style.display = 'block';
                passwordInput.value = '';
                passwordInput.focus();
            }
        }
    });

    passwordInput.addEventListener('keypress', function (e) {
        if (e.key === 'Enter') submitPassword.click();
    });

    // AUTO FOCUS PASSWORD INPUT WITHOUT CLICKING
    setTimeout(function() {
        passwordInput.focus();
    }, 100);

    // ===== PASSWORD CHANGE FUNCTIONALITY =====

    // Password strength indicator
    newPassword.addEventListener('input', function() {
        const password = this.value;
        strengthBar.className = 'password-strength-bar';

        if (password.length === 0) {
            strengthBar.style.width = '0';
        } else if (password.length < 5) {
            strengthBar.classList.add('weak');
        } else if (password.length < 8) {
            strengthBar.classList.add('medium');
        } else {
            strengthBar.classList.add('strong');
        }

        checkPasswordMatch();
    });

    // Check password match
    function checkPasswordMatch() {
        const newPass = newPassword.value;
        const confirmPass = confirmPassword.value;

        if (confirmPass.length > 0) {
            passwordMatch.style.display = 'block';
            if (newPass === confirmPass) {
                passwordMatch.innerHTML = '<i class="fas fa-check"></i> Passwords match';
                passwordMatch.classList.add('match');
                return true;
            } else {
                passwordMatch.innerHTML = '<i class="fas fa-times"></i> Passwords do not match';
                passwordMatch.classList.remove('match');
                return false;
            }
        } else {
            passwordMatch.style.display = 'none';
            return false;
        }
    }

    confirmPassword.addEventListener('input', checkPasswordMatch);

    // Change Password Button
    changePasswordBtn.addEventListener('click', async function() {
        const currentPass = currentPassword.value;
        const newPass = newPassword.value;
        const confirmPass = confirmPassword.value;

        // Validation
        if (!currentPass || !newPass || !confirmPass) {
            alert('Please fill in all password fields!');
            return;
        }

        if (currentPass !== CORRECT_PASSWORD) {
            alert('Current password is incorrect!');
            currentPassword.value = '';
            currentPassword.focus();
            return;
        }

        if (newPass.length < 5) {
            alert('New password must be at least 5 characters long!');
            return;
        }

        if (newPass !== confirmPass) {
            alert('New passwords do not match!');
            return;
        }

        // Send to server
        try {
            const response = await fetch('/api/change_password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    current_password: currentPass,
                    new_password: newPass
                })
            });

            const data = await response.json();

            if (data.status === 'success') {
                // Update local password
                CORRECT_PASSWORD = newPass;
                try {
                    localStorage.setItem('admin_password', newPass);
                } catch (e) {}

                showNotification('🔐 Password changed successfully!');

                // Clear fields
                currentPassword.value = '';
                newPassword.value = '';
                confirmPassword.value = '';
                strengthBar.className = 'password-strength-bar';
                strengthBar.style.width = '0';
                passwordMatch.style.display = 'none';
            } else {
                alert(data.message || 'Failed to change password!');
            }
        } catch (error) {
            console.error('Error changing password:', error);
            alert('Error changing password. Please try again.');
        }
    });
});

// ===== ALL ORIGINAL ADMIN FUNCTIONS (UNCHANGED) =====
async function loadDashboardStats() {
    try {
        const response = await fetch('/system_status');
        const data = await response.json();
        if (data.status === 'operational') {
            document.getElementById('totalStudents').textContent = data.registered_students;
            document.getElementById('todayAttendance').textContent = data.today_attendance + '%';
            document.getElementById('totalAttendance').textContent = data.today_attendance;
            document.getElementById('systemStatus').textContent = '🟢';
            await loadDailyReport();
            await loadWeeklyReport();
            await loadMonthlyReport();
        }
    } catch (error) {
        console.error('Error loading stats:', error);
        document.getElementById('totalStudents').textContent = 'Error';
        document.getElementById('todayAttendance').textContent = 'Error';
        document.getElementById('systemStatus').textContent = '🔴';
    }
}
async function loadDailyReport() {
    try {
        const today = new Date().toISOString().split('T')[0];
        const response = await fetch(`/api/daily_report?date=${today}`);
        const data = await response.json();
        if (data.status === 'success') document.getElementById('dailyPercentage').textContent = data.percentage + '%';
    } catch { document.getElementById('dailyPercentage').textContent = '0%'; }
}
async function loadWeeklyReport() {
    try {
        const response = await fetch('/api/weekly_report');
        const data = await response.json();
        if (data.status === 'success') document.getElementById('weeklyAverage').textContent = data.average + '%';
    } catch { document.getElementById('weeklyAverage').textContent = '0%'; }
}
async function loadMonthlyReport() {
    try {
        const response = await fetch('/api/monthly_report');
        const data = await response.json();
        if (data.status === 'success') document.getElementById('monthlyAverage').textContent = data.average + '%';
    } catch { document.getElementById('monthlyAverage').textContent = '0%'; }
}
async function exportDailyReport() {
    try {
        const today = new Date().toISOString().split('T')[0];
        const response = await fetch(`/api/export_daily?date=${today}&format=csv`);
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `daily_report_${today}.csv`;
        a.click();
        window.URL.revokeObjectURL(url);
        showNotification('📊 Daily report exported successfully!');
    } catch { showNotification('❌ Error exporting daily report'); }
}
async function exportWeeklyReport() {
    try {
        const response = await fetch('/api/export_weekly?format=csv');
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `weekly_report_${new Date().toISOString().split('T')[0]}.csv`;
        a.click();
        window.URL.revokeObjectURL(url);
        showNotification('📈 Weekly report exported successfully!');
    } catch { showNotification('❌ Error exporting weekly report'); }
}
async function exportMonthlyReport() {
    try {
        const response = await fetch('/api/export_monthly?format=csv');
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `monthly_report_${new Date().toISOString().split('T')[0]}.csv`;
        a.click();
        window.URL.revokeObjectURL(url);
        showNotification('📅 Monthly report exported successfully!');
    } catch { showNotification('❌ Error exporting monthly report'); }
}
async function generateStudentReport() {
    const roll = document.getElementById('studentRollReport').value.trim();
    if (!roll) { alert('Please enter a roll number!'); return; }
    try {
        const response = await fetch(`/api/student_report?roll=${roll}`);
        const data = await response.json();
        if (data.status === 'success') {
            const tbody = document.getElementById('studentHistoryBody');
            tbody.innerHTML = '';
            data.history.forEach(record => {
                const row = tbody.insertRow();
                row.innerHTML = `<td>${record.date}</td><td>${record.time}</td><td><span style="color: #2ecc71;">✅ Present</span></td>`;
            });
            document.getElementById('studentReportResult').style.display = 'block';
            showNotification(`📊 Report generated for ${roll}!`);
        } else alert('Student not found or no attendance records!');
    } catch { showNotification('❌ Error generating student report'); }
}
async function generateSectionReport() {
    const section = document.getElementById('sectionSelect').value;
    if (!section) { alert('Please select a section!'); return; }
    try {
        const response = await fetch(`/api/section_report?section=${section}`);
        const data = await response.json();
        if (data.status === 'success') {
            document.getElementById('sectionSummaryGrid').innerHTML = `
                <div class="stat-item"><div class="stat-value">${data.total_students}</div><div class="stat-label">Total Students</div></div>
                <div class="stat-item"><div class="stat-value">${data.present_today}</div><div class="stat-label">Present Today</div></div>
                <div class="stat-item"><div class="stat-value">${data.absent_today}</div><div class="stat-label">Absent Today</div></div>
                <div class="stat-item"><div class="stat-value">${data.percentage}%</div><div class="stat-label">Attendance %</div></div>`;
            document.getElementById('sectionReportResult').style.display = 'block';
            showNotification(`📊 Section ${section} report generated!`);
        }
    } catch { showNotification('❌ Error generating section report'); }
}
async function deleteStudent() {
    const roll = document.getElementById('deleteRoll').value.trim();
    if (!roll) { alert('Please enter a roll number!'); return; }
    if (confirm(`⚠️ Are you sure you want to delete student ${roll}? This action cannot be undone!`)) {
        try {
            const response = await fetch('/api/delete_student', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ roll: roll })
            });
            const data = await response.json();
            if (data.status === 'success') {
                document.getElementById('deleteRoll').value = '';
                showNotification(`🗑️ Student ${roll} deleted successfully!`);
                loadDashboardStats();
            } else alert(data.message || 'Error deleting student');
        } catch { showNotification('❌ Error deleting student'); }
    }
}
async function resetAttendance() {
    const date = document.getElementById('resetDate').value;
    if (!date) { alert('Please select a date!'); return; }
    if (confirm(`⚠️ Reset attendance for ${date}? This will delete all attendance records for this date!`)) {
        try {
            const response = await fetch('/api/reset_attendance', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ date: date })
            });
            const data = await response.json();
            if (data.status === 'success') {
                document.getElementById('resetDate').value = '';
                showNotification(`🔄 Attendance reset for ${date}!`);
                loadDashboardStats();
            } else alert(data.message || 'Error resetting attendance');
        } catch { showNotification('❌ Error resetting attendance'); }
    }
}
function exportToCSV() { showNotification('📄 Data exported to CSV format!'); }
function exportToExcel() { showNotification('📊 Data exported to Excel format!'); }
function exportToPDF() { showNotification('📑 Data exported to PDF format!'); }
async function createBackup() {
    try {
        const response = await fetch('/api/create_backup', { method: 'POST', headers: { 'Content-Type': 'application/json' } });
        const data = await response.json();
        if (data.status === 'success') showNotification('💾 System backup created successfully!');
        else alert(data.message || 'Error creating backup');
    } catch { showNotification('❌ Error creating backup'); }
}
async function restoreBackup() {
    if (confirm('⚠️ Restore system from backup? Current data will be replaced!')) {
        try {
            const response = await fetch('/api/restore_backup', { method: 'POST', headers: { 'Content-Type': 'application/json' } });
            const data = await response.json();
            if (data.status === 'success') {
                showNotification('🔄 System restored from backup!');
                loadDashboardStats();
            } else alert(data.message || 'Error restoring backup');
        } catch { showNotification('❌ Error restoring backup'); }
    }
}
async function confirmClearAllData() {
    if (confirm('🚨 FINAL WARNING: This will permanently delete all data!\n\n• All registered students\n• All attendance records\n• All student photos\n\nThis action cannot be undone!\n\nAre you absolutely sure?')) {
        if (confirm('⚠️ LAST CHANCE: This is your final warning! Delete everything?')) {
            try {
                const response = await fetch('/clear_all_data', { method: 'POST', headers: { 'Content-Type': 'application/json' } });
                const data = await response.json();
                if (data.status === 'success') {
                    showNotification('✅ ' + data.message);
                    setTimeout(() => { loadDashboardStats(); location.reload(); }, 1500);
                } else alert('❌ Error: ' + data.message);
            } catch (error) { showNotification('❌ System Error: ' + error); }
        }
    }
}
function showNotification(message) {
    const notification = document.getElementById('notification');
    const notificationText = document.getElementById('notificationText');
    notificationText.textContent = message;
    notification.style.display = 'flex';
    setTimeout(() => {
        notification.classList.add('hidden');
        setTimeout(() => {
            notification.style.display = 'none';
            notification.classList.remove('hidden');
        }, 500);  
    }, 3000);
}
