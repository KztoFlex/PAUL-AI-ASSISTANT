from flask import Blueprint, render_template, request, redirect, session, url_for, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sys
import os

# Add parent directory to path to import database
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import database
try:
    import face_recognition_utils
except ImportError:
    face_recognition_utils = None

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        face_data = request.form.get('face_data', '')
        
        # Validation
        if not username or not email or not password or not confirm_password:
            return render_template('register.html', error='Please fill in all fields')
        
        if len(username) < 3:
            return render_template('register.html', error='Username must be at least 3 characters')
        
        if len(password) < 8:
            return render_template('register.html', error='Password must be at least 8 characters')
        
        if '@' not in email or '.' not in email:
            return render_template('register.html', error='Please enter a valid email address')
        
        if password != confirm_password:
            return render_template('register.html', error='Passwords do not match')
        
        # Check if user already exists
        if database.user_exists(username):
            return render_template('register.html', error='Username already exists')
        
        if database.email_exists(email):
            return render_template('register.html', error='Email already registered')
        
        # Check if face already registered for this email
        if face_data:
            face_encoding = face_recognition_utils.capture_face_from_canvas(face_data)
            if face_encoding:
                # Check if this face matches any existing user
                users = database.get_all_users()
                for user in users:
                    if user[4]:  # user[4] is face_data
                        match, similarity = face_recognition_utils.compare_faces(user[4], face_encoding, threshold=0.4)
                        if match:
                            return render_template('register.html', error='This face is already registered to another account')
        
        # Hash password and add user
        password_hash = generate_password_hash(password)
        if database.add_user(username, email, password_hash):
            # If face data provided, store it
            if face_data:
                face_encoding = face_recognition_utils.capture_face_from_canvas(face_data)
                if face_encoding:
                    database.update_user_face(username, face_encoding)
                    message = 'Account created with face recognition enabled'
                else:
                    message = 'Account created but face registration failed'
            else:
                message = 'Account created successfully'
            
            # Auto-login after registration
            session['authenticated'] = True
            session['username'] = username
            return redirect(url_for('home'))
        else:
            return render_template('register.html', error='Registration failed. Please try again')
    
    return render_template('register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Handle JSON POST (face login from login.html)
        if request.is_json:
            data = request.get_json()
            face_data = data.get('face_data', '')
            email = data.get('email', '')
            
            if face_data:
                # Face login with email verification
                if email:
                    user = verify_face_login_by_email(face_data, email)
                    if user:
                        session['authenticated'] = True
                        session['username'] = user['username']
                        return jsonify({'success': True, 'message': 'Login successful', 'username': user['username']})
                    else:
                        return jsonify({'success': False, 'message': 'Face does not match this email account'}), 401
                else:
                    return jsonify({'success': False, 'message': 'Email is required for face login'}), 400
        
        # Handle form POST (traditional password login from register.html or password login)
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        face_data = request.form.get('face_data', '')
        
        # If face login from registration form
        if face_data and not username:
            # Face-only login
            user = verify_face_login(face_data)
            if user:
                session['authenticated'] = True
                session['username'] = user['username']
                return redirect(url_for('home'))
            else:
                return render_template('login.html', error='Face not recognized. Please try again or use password login')
        
        # Traditional username/password login
        if not username or not password:
            return render_template('login.html', error='Please enter both username and password')
        
        # Get user from database
        user = database.get_user(username)
        
        if user is None:
            return render_template('login.html', error='Invalid username or password')
        
        # Check password
        if not check_password_hash(user['password'], password):
            return render_template('login.html', error='Invalid username or password')
        
        # Login successful
        session['authenticated'] = True
        session['username'] = username
        return redirect(url_for('home'))
    
    return render_template('login.html')

def verify_face_login(face_data):
    """
    Verify face login by comparing with stored face data
    Returns user if match found, None otherwise
    """
    try:
        captured_encoding = face_recognition_utils.capture_face_from_canvas(face_data)
        if not captured_encoding:
            return None
        
        # Search through all users with face data
        users = database.get_all_users()
        for user in users:
            if user[4]:  # user[4] is face_data column
                match, similarity = face_recognition_utils.compare_faces(user[4], captured_encoding, threshold=0.4)
                if match:
                    return {'username': user[1], 'id': user[0]}
        
        return None
    except Exception as e:
        print(f"Error verifying face login: {e}")
        return None

def verify_face_login_by_email(face_data, email):
    """
    Verify face login by comparing with stored face data for specific email
    Returns user if match found, None otherwise
    """
    try:
        captured_encoding = face_recognition_utils.capture_face_from_canvas(face_data)
        if not captured_encoding:
            return None
        
        # Get user by email
        users = database.get_all_users()
        for user in users:
            # user format: (id, username, email, password, face_data, has_face_login, created_at)
            if user[2] == email and user[4]:  # user[2] is email, user[4] is face_data
                match, similarity = face_recognition_utils.compare_faces(user[4], captured_encoding, threshold=0.4)
                if match:
                    return {'username': user[1], 'id': user[0]}
        
        return None
    except Exception as e:
        print(f"Error verifying face login by email: {e}")
        return None

@auth_bp.route('/logout')
def logout():
    session.pop('authenticated', None)
    session.pop('username', None)
    return redirect(url_for('auth.login'))

@auth_bp.route('/check_email', methods=['POST'])
def check_email():
    data = request.get_json()
    email = data.get('email', '').strip()
    exists = database.email_exists(email)
    return jsonify({'exists': exists})

@auth_bp.route('/register_face', methods=['GET', 'POST'])
def register_face():
    if not session.get('authenticated'):
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        if request.is_json:
            data = request.get_json()
            face_data = data.get('face_data', '')
            username = session.get('username')
            
            if face_data and username:
                face_encoding = face_recognition_utils.capture_face_from_canvas(face_data)
                if face_encoding:
                    # Check for duplicate face
                    users = database.get_all_users()
                    for user in users:
                        if user[1] != username and user[4]:  # Skip current user
                            match, similarity = face_recognition_utils.compare_faces(user[4], face_encoding, threshold=0.4)
                            if match:
                                return jsonify({'success': False, 'message': 'This face is already registered to another account'})
                    
                    if database.update_user_face(username, face_encoding):
                        return jsonify({'success': True, 'message': 'Face registered successfully'})
                    else:
                        return jsonify({'success': False, 'message': 'Failed to register face'})
                else:
                    return jsonify({'success': False, 'message': 'No face detected'})
            return jsonify({'success': False, 'message': 'Invalid data'})
    
    return render_template('register_face.html')
