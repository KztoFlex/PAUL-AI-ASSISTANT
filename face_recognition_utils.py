try:
    import cv2
except ImportError:
    cv2 = None
import numpy as np
import base64
import json
import io
from PIL import Image

def capture_face_from_canvas(canvas_image_data):
    """
    Convert canvas image data (base64) to face encoding
    Returns: face_encoding as JSON string or None if no face detected
    """
    try:
        # Decode base64 image data
        if canvas_image_data.startswith('data:image/jpeg;base64,'):
            canvas_image_data = canvas_image_data.replace('data:image/jpeg;base64,', '')
        elif canvas_image_data.startswith('data:image/png;base64,'):
            canvas_image_data = canvas_image_data.replace('data:image/png;base64,', '')
        
        img_data = base64.b64decode(canvas_image_data)
        img = Image.open(io.BytesIO(img_data))
        
        # Convert to numpy array
        frame = np.array(img)
        
        # Handle different image formats (RGB, RGBA, BGR)
        if len(frame.shape) == 3:
            if frame.shape[2] == 4:  # RGBA
                frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)
            elif frame.shape[2] == 3:  # RGB
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        
        # Detect faces
        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Improve image contrast for better detection
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
        
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=3,
            minSize=(30, 30),
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        
        if len(faces) == 0:
            return None
        
        if len(faces) > 1:
            # Multiple faces detected, use the largest one
            face = max(faces, key=lambda f: f[2] * f[3])
        else:
            face = faces[0]
        
        x, y, w, h = face
        
        # Extract face region
        face_region = frame[y:y+h, x:x+w]
        
        # Create a simple face encoding (feature vector)
        face_encoding = extract_face_features(face_region)
        
        # Convert to JSON string for storage
        return json.dumps(face_encoding.tolist())
    
    except Exception as e:
        print(f"Error processing face: {e}")
        return None

def extract_face_features(face_region):
    """
    Extract features from face region using histogram and moments
    Returns a numpy array of features
    """
    try:
        # Resize face to standard size
        face_resized = cv2.resize(face_region, (128, 128))
        
        # Convert to grayscale if needed
        if len(face_resized.shape) == 3:
            face_gray = cv2.cvtColor(face_resized, cv2.COLOR_BGR2GRAY)
        else:
            face_gray = face_resized
        
        # Calculate histogram features
        hist = cv2.calcHist([face_gray], [0], None, [256], [0, 256])
        hist = cv2.normalize(hist, hist).flatten()
        
        # Calculate moments (spatial features)
        moments = cv2.moments(face_gray)
        moment_features = np.array([
            moments['m00'],
            moments['m10'],
            moments['m01'],
            moments['m20'],
            moments['m11'],
            moments['m02'],
            moments['m30'],
            moments['m21'],
            moments['m12'],
            moments['m03']
        ])
        
        # Normalize moment features
        if moment_features.max() > 0:
            moment_features = moment_features / moment_features.max()
        
        # Combine features
        combined_features = np.concatenate([hist[:64], moment_features])
        
        return combined_features
    except Exception as e:
        print(f"Error extracting features: {e}")
        return np.zeros(74)

def compare_faces(stored_face_encoding, captured_face_encoding, threshold=0.6):
    """
    Compare two face encodings
    Returns: True if faces match, False otherwise
    """
    try:
        if isinstance(stored_face_encoding, str):
            stored_features = np.array(json.loads(stored_face_encoding))
        else:
            stored_features = stored_face_encoding
        
        if isinstance(captured_face_encoding, str):
            captured_features = np.array(json.loads(captured_face_encoding))
        else:
            captured_features = captured_face_encoding
        
        # Calculate Euclidean distance
        distance = np.linalg.norm(stored_features - captured_features)
        
        # Normalize distance to 0-1 range (approximate)
        similarity = 1 / (1 + distance)
        
        return similarity >= threshold, similarity
    
    except Exception as e:
        print(f"Error comparing faces: {e}")
        return False, 0.0

def face_detected_in_image(canvas_image_data):
    """Check if a face is detected in the image"""
    try:
        if canvas_image_data.startswith('data:image/jpeg;base64,'):
            canvas_image_data = canvas_image_data.replace('data:image/jpeg;base64,', '')
        elif canvas_image_data.startswith('data:image/png;base64,'):
            canvas_image_data = canvas_image_data.replace('data:image/png;base64,', '')
        
        img_data = base64.b64decode(canvas_image_data)
        img = Image.open(io.BytesIO(img_data))
        frame = np.array(img)
        
        # Handle different image formats (RGB, RGBA, BGR)
        if len(frame.shape) == 3:
            if frame.shape[2] == 4:  # RGBA
                frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)
            elif frame.shape[2] == 3:  # RGB
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        
        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Improve image contrast for better detection
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
        
        # Load cascade classifier
        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        # Detect faces with relaxed parameters for canvas captures
        # scaleFactor: detect faces at different scales
        # minNeighbors: lower value = more sensitive detection but more false positives
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=3,
            minSize=(30, 30),
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        
        return len(faces) > 0
    
    except Exception as e:
        print(f"Error detecting face: {e}")
        return False
