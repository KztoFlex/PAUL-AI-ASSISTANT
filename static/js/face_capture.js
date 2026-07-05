let video, canvas, stream, capturedImageData = null;

async function initializeCamera() {
    try {
        video = document.getElementById('video');
        canvas = document.getElementById('canvas');
        
        // Request camera access
        stream = await navigator.mediaDevices.getUserMedia({
            video: { 
                facingMode: 'user',
                width: { ideal: 400 },
                height: { ideal: 300 }
            },
            audio: false
        });
        
        video.srcObject = stream;
        
        video.onloadedmetadata = function() {
            document.getElementById('status').textContent = 'Camera ready - Click "Capture Face" to take a photo';
        };
        
    } catch (error) {
        showMessage('Error accessing camera: ' + error.message, 'error');
        console.error('Camera error:', error);
        document.getElementById('status').textContent = 'Camera access denied';
        document.getElementById('captureBtn').disabled = true;
    }
}

function captureFace() {
    try {
        const ctx = canvas.getContext('2d');
        
        // Calculate dimensions to maintain aspect ratio
        const videoWidth = video.videoWidth;
        const videoHeight = video.videoHeight;
        const canvasWidth = canvas.width;
        const canvasHeight = canvas.height;
        
        const scale = Math.min(canvasWidth / videoWidth, canvasHeight / videoHeight);
        const x = (canvasWidth - videoWidth * scale) / 2;
        const y = (canvasHeight - videoHeight * scale) / 2;
        
        ctx.fillStyle = '#000';
        ctx.fillRect(0, 0, canvasWidth, canvasHeight);
        ctx.drawImage(video, x, y, videoWidth * scale, videoHeight * scale);
        
        // Get image data as base64
        capturedImageData = canvas.toDataURL('image/jpeg', 0.9);
        
        // Verify face is detected
        verifyFaceInImage(capturedImageData);
        
    } catch (error) {
        showMessage('Error capturing face: ' + error.message, 'error');
    }
}

async function verifyFaceInImage(imageData) {
    try {
        const response = await fetch('/verify_face', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ image_data: imageData })
        });
        
        const result = await response.json();
        
        if (result.success) {
            showMessage('Face detected successfully!', 'success');
            // Show canvas, hide video
            document.getElementById('videoSection').style.display = 'none';
            document.getElementById('canvasSection').style.display = 'block';
        } else {
            showMessage('No face detected. Please try again.', 'error');
        }
    } catch (error) {
        showMessage('Error verifying face: ' + error.message, 'error');
    }
}

function retakePhoto() {
    capturedImageData = null;
    document.getElementById('videoSection').style.display = 'block';
    document.getElementById('canvasSection').style.display = 'none';
    showMessage('', 'info');
}

function confirmFace() {
    if (!capturedImageData) {
        showMessage('No face captured. Please try again.', 'error');
        return;
    }
    
    // Send captured face data back to parent window
    window.opener.postMessage({
        type: 'FACE_CAPTURED',
        faceData: capturedImageData
    }, window.location.origin);
    
    window.close();
}

function cancelCapture() {
    window.close();
}

function showMessage(text, type) {
    const msgDiv = document.getElementById('message');
    msgDiv.textContent = text;
    msgDiv.className = `message ${type}`;
    if (text) {
        msgDiv.classList.add('show');
    } else {
        msgDiv.classList.remove('show');
    }
}

// Initialize camera when page loads
window.addEventListener('load', initializeCamera);

// Cleanup on page unload
window.addEventListener('beforeunload', function() {
    if (stream) {
        stream.getTracks().forEach(track => track.stop());
    }
});
