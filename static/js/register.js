let captureFaceWindow;

function toggleFaceCapture() {
    const isChecked = document.getElementById('enableFaceLogin').checked;
    const faceSection = document.getElementById('faceSection');
    faceSection.style.display = isChecked ? 'block' : 'none';
}

function openFaceCapture() {
    captureFaceWindow = window.open('/face_capture', 'faceCapture', 'width=600,height=700');
}

// Listen for messages from face capture window
window.addEventListener('message', function(event) {
    if (event.origin !== window.location.origin) return;
    
    if (event.data.type === 'FACE_CAPTURED') {
        document.getElementById('face_data').value = event.data.faceData;
        document.getElementById('capturedFaceText').textContent = '✓ Face captured successfully';
        document.getElementById('capturedFaceText').style.color = '#51cf66';
    }
});

document.getElementById('registerForm').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const username = document.getElementById('username').value.trim();
    const email = document.getElementById('email').value.trim();
    const password = document.getElementById('password').value;
    const confirmPassword = document.getElementById('confirm_password').value;
    const enableFace = document.getElementById('enableFaceLogin').checked;
    const faceData = document.getElementById('face_data').value;
    const errorMessage = document.getElementById('errorMessage');
    const successMessage = document.getElementById('successMessage');
    const loading = document.getElementById('loading');

    // Clear messages
    errorMessage.classList.remove('show');
    successMessage.classList.remove('show');

    // Validation
    if (!username || !email || !password || !confirmPassword) {
        errorMessage.textContent = 'Please fill in all fields.';
        errorMessage.classList.add('show');
        return;
    }

    if (username.length < 3) {
        errorMessage.textContent = 'Username must be at least 3 characters.';
        errorMessage.classList.add('show');
        return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        errorMessage.textContent = 'Please enter a valid email address.';
        errorMessage.classList.add('show');
        return;
    }

    if (password.length < 8) {
        errorMessage.textContent = 'Password must be at least 8 characters.';
        errorMessage.classList.add('show');
        return;
    }

    if (!/[A-Z]/.test(password)) {
        errorMessage.textContent = 'Password must contain at least one uppercase letter.';
        errorMessage.classList.add('show');
        return;
    }

    if (!/[a-z]/.test(password)) {
        errorMessage.textContent = 'Password must contain at least one lowercase letter.';
        errorMessage.classList.add('show');
        return;
    }

    if (!/[0-9]/.test(password)) {
        errorMessage.textContent = 'Password must contain at least one number.';
        errorMessage.classList.add('show');
        return;
    }

    if (password !== confirmPassword) {
        errorMessage.textContent = 'Passwords do not match.';
        errorMessage.classList.add('show');
        return;
    }
    
    if (enableFace && !faceData) {
        errorMessage.textContent = 'Please capture your face for face login.';
        errorMessage.classList.add('show');
        return;
    }

    loading.classList.add('show');
    this.submit();
});

// Remove error message when user starts typing
['username', 'email', 'password', 'confirm_password'].forEach(id => {
    document.getElementById(id).addEventListener('focus', function() {
        document.getElementById('errorMessage').classList.remove('show');
    });
});
