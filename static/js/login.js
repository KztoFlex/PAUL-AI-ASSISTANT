let captureFaceWindow;
let verifiedEmail = null;

function switchTab(tab) {
    // Update tab buttons
    document.getElementById('passwordTab').classList.remove('active');
    document.getElementById('faceTab').classList.remove('active');
    
    // Update sections
    document.getElementById('passwordSection').classList.remove('active');
    document.getElementById('faceSection').classList.remove('active');
    
    if (tab === 'password') {
        document.getElementById('passwordTab').classList.add('active');
        document.getElementById('passwordSection').classList.add('active');
    } else {
        document.getElementById('faceTab').classList.add('active');
        document.getElementById('faceSection').classList.add('active');
    }
}

// Email validation
document.getElementById('faceEmail')?.addEventListener('input', function() {
    const email = this.value.trim();
    const emailError = document.getElementById('emailError');
    const faceLoginBtn = document.getElementById('faceLoginBtn');
    
    if (!email) {
        emailError.style.display = 'none';
        faceLoginBtn.disabled = true;
        faceLoginBtn.style.opacity = '0.5';
        faceLoginBtn.style.cursor = 'not-allowed';
        verifiedEmail = null;
        return;
    }
    
    if (!email.includes('@') || !email.includes('.')) {
        emailError.textContent = 'Please enter a valid email';
        emailError.style.display = 'block';
        faceLoginBtn.disabled = true;
        faceLoginBtn.style.opacity = '0.5';
        faceLoginBtn.style.cursor = 'not-allowed';
        verifiedEmail = null;
        return;
    }
    
    // Check if email exists
    fetch('/check_email', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({email: email})
    })
    .then(res => res.json())
    .then(data => {
        if (data.exists) {
            emailError.textContent = '✓ Email verified';
            emailError.style.color = '#51cf66';
            emailError.style.display = 'block';
            faceLoginBtn.disabled = false;
            faceLoginBtn.style.opacity = '1';
            faceLoginBtn.style.cursor = 'pointer';
            verifiedEmail = email;
        } else {
            emailError.textContent = 'Email not found';
            emailError.style.color = '#ff4444';
            emailError.style.display = 'block';
            faceLoginBtn.disabled = true;
            faceLoginBtn.style.opacity = '0.5';
            faceLoginBtn.style.cursor = 'not-allowed';
            verifiedEmail = null;
        }
    });
});

function openFaceCaptureLogin() {
    if (!verifiedEmail) {
        document.getElementById('emailError').textContent = 'Please enter and verify your email first';
        document.getElementById('emailError').style.color = '#ff4444';
        document.getElementById('emailError').style.display = 'block';
        return;
    }
    
    const faceStatus = document.getElementById('faceStatus');
    faceStatus.textContent = 'Opening face capture...';
    faceStatus.style.color = '#88ccff';
    
    captureFaceWindow = window.open('/face_capture', 'faceCapture', 'width=600,height=700');
}

// Listen for messages from face capture window
window.addEventListener('message', function(event) {
    if (event.origin !== window.location.origin) return;
    
    if (event.data.type === 'FACE_CAPTURED') {
        const faceData = event.data.faceData;
        const faceStatus = document.getElementById('faceStatus');
        const faceLoading = document.getElementById('faceLoading');
        
        faceStatus.textContent = 'Verifying your face...';
        faceStatus.style.color = '#88ccff';
        faceLoading.classList.add('show');
        
        // Send face data with email to server
        fetch('/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                face_data: faceData,
                email: verifiedEmail
            })
        })
        .then(response => response.json())
        .then(data => {
            faceLoading.classList.remove('show');
            
            if (data.success) {
                faceStatus.textContent = `✓ Welcome ${data.username}! Logging in...`;
                faceStatus.style.color = '#51cf66';
                setTimeout(() => {
                    window.location.href = '/';
                }, 1500);
            } else {
                faceStatus.textContent = data.message || 'Face not recognized. Please try again.';
                faceStatus.style.color = '#ff6b6b';
            }
        })
        .catch(error => {
            faceLoading.classList.remove('show');
            faceStatus.textContent = 'Error during verification. Please try again.';
            faceStatus.style.color = '#ff6b6b';
            console.error('Error:', error);
        });
    }
});

document.getElementById('loginForm').addEventListener('submit', function(e) {
    e.preventDefault();
    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value.trim();
    const errorMessage = document.getElementById('errorMessage');
    const loading = document.getElementById('loading');

    if (!username || !password) {
        errorMessage.textContent = 'Please enter both username and password.';
        errorMessage.classList.add('show');
        return;
    }

    if (username.length < 3) {
        errorMessage.textContent = 'Username must be at least 3 characters.';
        errorMessage.classList.add('show');
        return;
    }

    if (password.length < 8) {
        errorMessage.textContent = 'Password must be at least 8 characters.';
        errorMessage.classList.add('show');
        return;
    }

    errorMessage.classList.remove('show');
    loading.classList.add('show');
    this.submit();
});

// Remove error message when user starts typing
document.getElementById('username').addEventListener('focus', function() {
    document.getElementById('errorMessage').classList.remove('show');
});

document.getElementById('password').addEventListener('focus', function() {
    document.getElementById('errorMessage').classList.remove('show');
});
