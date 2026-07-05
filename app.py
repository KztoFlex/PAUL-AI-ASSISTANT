from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import urllib.parse
from datetime import datetime
import re
import paul_logic as paul
import os
import secrets
from werkzeug.utils import secure_filename
from advanced_paul.auth import auth_bp
try:
    import face_recognition_utils
except ImportError:
    face_recognition_utils = None

# Import intelligent features
try:
    from intelligent_functions import (
        process_query_with_context, get_intelligent_response, get_session_summary, 
        get_help, confirm_dangerous_action
    )
except ImportError:
    process_query_with_context = None
    get_intelligent_response = None
    get_session_summary = None
    get_help = None
    confirm_dangerous_action = None

# Import multi-command processing
try:
    from command_parser import CommandParser, BatchCommandProcessor
except ImportError:
    CommandParser = None
    BatchCommandProcessor = None

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt'}
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app = Flask(__name__)
app.secret_key = os.environ.get('PAUL_SECRET') or secrets.token_urlsafe(24)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.register_blueprint(auth_bp)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def _process_single_command(query):
    """
    Process a single command and return (success, message, response_dict)
    
    This function contains all the command processing logic.
    Returns a tuple of (success: bool, message: str, response: dict)
    """
    response = {
        "action": "say",
        "message": "Sorry, I didn't understand that.",
        "url": None
    }
    
    query_lower = query.lower()
    
    try:
        # Handle math expressions
        if "+" in query or "-" in query or "*" in query or "/" in query:
            result = paul.evaluate_math(query)
            if result is not None:
                return True, f"The result is {result}", {"action": "say", "message": f"The result is {result}"}

        # AI keywords detection
        ai_keywords = [
            "using ai", "with ai", "ask ai",
            "using artificial intelligence", "with artificial intelligence",
            "using chatgpt", "with chatgpt", "ask chatgpt",
            "using gemini", "with gemini", "ask gemini",
            "ai tell me", "ai answer", "ai explain",
            "ai help", "ai assist", "ai please",
            "artificial intelligence tell me", "artificial intelligence answer", "artificial intelligence explain",
            "artificial intelligence help", "artificial intelligence assist", "artificial intelligence please"
        ]

        if any(keyword in query_lower for keyword in ai_keywords):
            ai_resp = paul.ai(query)
            answer = ai_resp['choices'][0]['text'].strip()
            return True, answer, {"action": "ai_response", "message": answer}

        if "play" in query_lower and "on spotify" in query_lower:
            song_name = query_lower.split("play",1)[1].split("on spotify")[0].strip()
            if song_name:
                url = paul.play_on_spotify(song_name)
                if "track" in url:
                    return True, f"Starting playback of '{song_name}' on Spotify...", {"action": "open_url", "url": url, "message": f"Starting playback of '{song_name}' on Spotify..."}
                else:
                    return True, f"Searching for '{song_name}' on Spotify. Click on a song to play it.", {"action": "open_url", "url": url, "message": f"Searching for '{song_name}' on Spotify. Click on a song to play it."}
            else:
                return False, "Please specify the song name.", {"action": "say", "message": "Please specify the song name."}

        elif "play" in query_lower and "on youtube" in query_lower:
            song_name = query_lower.split("play",1)[1].split("on youtube")[0].strip()
            if song_name:
                url = paul.play_on_youtube(song_name)
                if "watch?v=" in url:
                    return True, f"Starting playback of '{song_name}' on YouTube...", {"action": "open_url", "url": url, "message": f"Starting playback of '{song_name}' on YouTube..."}
                else:
                    return True, f"Searching for '{song_name}' on YouTube. Click on a video to play it.", {"action": "open_url", "url": url, "message": f"Searching for '{song_name}' on YouTube. Click on a video to play it."}

        elif "the time" in query_lower:
            strTime = datetime.now().strftime("%H:%M:%S")
            return True, f"The time is {strTime}", {"action": "say", "message": f"Sir, the time is {strTime}"}

        elif "the date" in query_lower:
            strDate = datetime.now().strftime("%d-%m-%Y")
            return True, f"The date is {strDate}", {"action": "say", "message": f"Sir, the date is {strDate}"}

        # Website/URL opening commands
        elif query_lower.startswith("open "):
            m = re.search(r"open\s+(.*?)\s+and\s+search\s+(.*)", query_lower)
            m2 = re.search(r"open\s+(.*)", query_lower)

            if m:
                site_name = m.group(1).strip()
                search_q = m.group(2).strip()
                info = paul.get_site_info(site_name)

                if info["url"] == "NOT_FOUND":
                    url = f"https://www.google.com/search?q={urllib.parse.quote_plus(site_name + ' ' + search_q)}"
                    return True, f"Sorry, I couldn't find {site_name}. Searching web...", {"action": "open_url", "url": url, "message": f"Sorry, I couldn't find {site_name}. Searching web..."}
                elif info.get("search"):
                    url = info["search"].format(urllib.parse.quote_plus(search_q))
                    return True, f"Searching {search_q} on {info['name']}", {"action": "open_url", "url": url, "message": f"Searching {search_q} on {info['name']}"}
                else:
                    url = f"https://www.google.com/search?q={urllib.parse.quote_plus(search_q + ' site:' + info['url'])}"
                    return True, f"Opening {info['name']} and searching on Google.", {"action": "open_url", "url": url, "message": f"Opening {info['name']} and searching on Google."}

            elif m2:
                site_name = m2.group(1).strip()
                info = paul.get_site_info(site_name)
                if info["url"] == "NOT_FOUND":
                    url = f"https://www.google.com/search?q={urllib.parse.quote_plus(site_name)}"
                    return True, f"Sorry, I couldn't find {site_name}. Searching web...", {"action": "open_url", "url": url, "message": f"Sorry, I couldn't find {site_name}. Searching web..."}
                else:
                    return True, f"Opening {info['name']}", {"action": "open_url", "url": info["url"], "message": f"Opening {info['name']}"}

        elif "run" in query_lower:
            software_name = query_lower.split("run", 1)[1].strip()
            if software_name:
                success, message = paul.open_software(software_name)
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify which application to run.", {"action": "say", "message": "Please specify which application to run."}

        elif "create folder" in query_lower or "make folder" in query_lower:
            folder_match = re.search(r"(?:create|make) folder (?:named |called )?(.*?)(?:in|at|on)? ([a-zA-Z]:\\.*)", query_lower)
            if not folder_match:
                folder_match = re.search(r"(?:create|make) folder (.*)", query_lower)
            
            if folder_match:
                if len(folder_match.groups()) == 2:
                    folder_name = folder_match.group(1).strip()
                    location = folder_match.group(2).strip()
                else:
                    folder_name = folder_match.group(1).strip()
                    location = os.path.expanduser("~\\Desktop")
                
                success, message = paul.create_folder(folder_name, location)
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify folder name and location.", {"action": "say", "message": "Please specify folder name and location."}

        elif "delete folder" in query_lower or "remove folder" in query_lower:
            folder_match = re.search(r"(?:delete|remove) folder (.*)", query_lower)
            if folder_match:
                folder_path = folder_match.group(1).strip()
                success, message = paul.delete_folder(folder_path)
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify folder path to delete.", {"action": "say", "message": "Please specify folder path to delete."}

        # FILE OPERATIONS
        elif "copy file" in query_lower:
            match = re.search(r"copy file (.*?) to (.*)", query_lower)
            if match:
                success, message = paul.copy_file(match.group(1).strip(), match.group(2).strip())
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify source and destination.", {"action": "say", "message": "Please specify source and destination."}

        elif "move file" in query_lower:
            match = re.search(r"move file (.*?) to (.*)", query_lower)
            if match:
                success, message = paul.move_file(match.group(1).strip(), match.group(2).strip())
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify source and destination.", {"action": "say", "message": "Please specify source and destination."}

        elif "rename file" in query_lower:
            match = re.search(r"rename file (.*?) to (.*)", query_lower)
            if match:
                success, message = paul.rename_file(match.group(1).strip(), match.group(2).strip())
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify file and new name.", {"action": "say", "message": "Please specify file and new name."}

        elif "search file" in query_lower or "find file" in query_lower:
            match = re.search(r"(?:search|find) file (.*)", query_lower)
            if match:
                success, message = paul.search_files(match.group(1).strip())
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify filename to search.", {"action": "say", "message": "Please specify filename to search."}

        elif "open file" in query_lower:
            match = re.search(r"open file (.*)", query_lower)
            if match:
                success, message = paul.open_file(match.group(1).strip())
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify file path.", {"action": "say", "message": "Please specify file path."}

        elif "empty recycle bin" in query_lower or "clear recycle bin" in query_lower:
            success, message = paul.empty_recycle_bin()
            return success, message, {"action": "say", "message": message}

        # SYSTEM INFORMATION
        elif "battery" in query_lower and ("status" in query_lower or "level" in query_lower):
            success, message = paul.get_battery_status()
            return success, message, {"action": "say", "message": message}

        elif "disk space" in query_lower or "storage" in query_lower:
            success, message = paul.get_disk_space()
            return success, message, {"action": "say", "message": message}

        elif "ram" in query_lower or "memory usage" in query_lower:
            success, message = paul.get_ram_usage()
            return success, message, {"action": "say", "message": message}

        elif "system info" in query_lower or "system information" in query_lower:
            success, message = paul.get_system_info()
            return success, message, {"action": "say", "message": message}

        # QUICK ACTIONS
        elif "take screenshot" in query_lower or "screenshot" in query_lower:
            success, message = paul.take_screenshot()
            return success, message, {"action": "say", "message": message}

        elif "volume" in query_lower:
            if "mute" in query_lower:
                success, message = paul.adjust_volume("mute")
            elif "unmute" in query_lower:
                success, message = paul.adjust_volume("unmute")
            elif "up" in query_lower or "increase" in query_lower:
                success, message = paul.adjust_volume("up")
            elif "down" in query_lower or "decrease" in query_lower:
                success, message = paul.adjust_volume("down")
            elif "max" in query_lower or "maximum" in query_lower:
                success, message = paul.adjust_volume("max")
            else:
                success, message = False, "Please specify volume action (mute, unmute, up, down, max)"
            return success, message, {"action": "say", "message": message}

        elif "lock computer" in query_lower or "lock pc" in query_lower:
            success, message = paul.lock_computer()
            return success, message, {"action": "say", "message": message}

        elif "shutdown" in query_lower:
            if "cancel" in query_lower:
                success, message = paul.shutdown_computer("cancel")
            else:
                success, message = paul.shutdown_computer("shutdown")
            return success, message, {"action": "say", "message": message}

        elif "restart" in query_lower:
            success, message = paul.shutdown_computer("restart")
            return success, message, {"action": "say", "message": message}

        # MULTI-AGENT FEATURES
        elif "analyze image" in query_lower or "describe image" in query_lower:
            match = re.search(r"(?:analyze|describe) image (.*)", query_lower)
            if match:
                success, message = paul.analyze_image(match.group(1).strip())
                return success, message, {"action": "say", "message": message}
            else:
                return False, "Please specify image path.", {"action": "say", "message": "Please specify image path."}

        elif "research" in query_lower and "using ai" in query_lower:
            match = re.search(r"research (.*?) using ai", query_lower)
            if match:
                success, message = paul.research_query(match.group(1).strip())
                return success, message, {"action": "ai_response", "message": message}
            else:
                return False, "Please specify research topic.", {"action": "say", "message": "Please specify research topic."}

        elif "code" in query_lower and ("help" in query_lower or "write" in query_lower or "debug" in query_lower):
            success, message = paul.code_assistance(query)
            return success, message, {"action": "ai_response", "message": message}

        # VISUAL CONTEXT AWARENESS
        elif "analyze screen" in query_lower or "what's on screen" in query_lower or "describe screen" in query_lower:
            success, message = paul.analyze_screen()
            return success, message, {"action": "ai_response", "message": message}

        elif "what is" in query_lower and "on screen" in query_lower:
            success, message = paul.visual_question_answering(query)
            return success, message, {"action": "ai_response", "message": message}

        else:
            # Default to AI response for unrecognized commands
            ai_resp = paul.ai(query)
            answer = ai_resp['choices'][0]['text'].strip()
            return True, answer, {"action": "say", "message": answer}
            
    except Exception as e:
        print(f"Error processing command: {e}")
        return False, f"An error occurred: {e}", {"action": "say", "message": f"An error occurred: {e}"}

@app.route("/")
def home():
    if not session.get('authenticated'):
        return redirect(url_for('auth.login'))
    return render_template("index.html")

@app.route("/test_voice")
def test_voice():
    """Test page for voice recognition"""
    return render_template("test_voice.html")

@app.route("/process_command", methods=["POST"])
def process_command():
    if not session.get('authenticated'):
        return jsonify({"action": "say", "message": "Please login first."}), 401
    
    # Handle file uploads
    files = request.files.getlist('files')
    file_paths = []
    
    if files and files[0].filename:
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                file_paths.append(filepath)
    
    # Get query from form data or JSON
    if request.is_json:
        data = request.json
        query = data.get("query", "")
        agent_type = data.get("agent_type", "auto")
    else:
        query = request.form.get("query", "")
        agent_type = request.form.get("agent_type", "auto")
    
    if not query:
        return jsonify({"action": "say", "message": "No command provided."})
    
    try:
        # Handle file analysis
        if file_paths:
            success, message = paul.analyze_files(file_paths, query)
            response = {"action": "ai_response", "message": message}
            # Clean up uploaded files
            for fp in file_paths:
                try:
                    os.remove(fp)
                except:
                    pass
            return jsonify(response)
        
        # Force agent selection if specified
        if agent_type == "vision":
            success, message = paul.analyze_screen()
            response = {"action": "ai_response", "message": message}
            return jsonify(response)
        
        elif agent_type == "researcher":
            success, message = paul.research_query(query)
            response = {"action": "ai_response", "message": message}
            return jsonify(response)
        
        elif agent_type == "coder":
            success, message = paul.code_assistance(query)
            response = {"action": "ai_response", "message": message}
            return jsonify(response)
        
        elif agent_type == "general":
            ai_resp = paul.ai(query)
            answer = ai_resp['choices'][0]['text'].strip()
            response = {"action": "ai_response", "message": answer}
            return jsonify(response)
        
        # Auto mode - check for multiple commands
        if CommandParser:
            # Check if this is multiple commands
            is_multi = CommandParser.detect_multiple_commands(query)
            
            if is_multi:
                # Use batch processor
                def single_command_wrapper(cmd):
                    """Wrapper to convert _process_single_command to (success, message) format"""
                    success, message, response_dict = _process_single_command(cmd)
                    return success, message
                
                processor = BatchCommandProcessor(single_command_wrapper)
                all_success, results = processor.process_batch(query)
                
                # Format response for batch commands
                batch_response = BatchCommandProcessor.format_batch_results_json(results)
                return jsonify(batch_response)
        
        # Single command processing
        success, message, response = _process_single_command(query)
        return jsonify(response)

    except Exception as e:
        print(f"Error in process_command: {e}")
        return jsonify({"action": "say", "message": f"An error occurred: {e}"})

@app.route("/face_capture")
def face_capture():
    """Serve the face capture interface"""
    return render_template("face_capture.html")

@app.route("/verify_face", methods=["POST"])
def verify_face():
    """Verify if a face is detected in the image"""
    try:
        data = request.json
        image_data = data.get('image_data', '')
        
        if not image_data:
            return jsonify({"success": False, "message": "No image data provided"})
        
        # Check if face is detected
        has_face = face_recognition_utils.face_detected_in_image(image_data)
        
        if has_face:
            return jsonify({"success": True, "message": "Face detected successfully"})
        else:
            return jsonify({"success": False, "message": "No face detected in the image"})
    
    except Exception as e:
        print(f"Error verifying face: {e}")
        return jsonify({"success": False, "message": f"Error: {str(e)}"})

# ========== INTELLIGENT ASSISTANT ENDPOINTS ==========

@app.route("/help", methods=["GET", "POST"])
def help_endpoint():
    """Get help on various topics"""
    if not session.get('authenticated'):
        return jsonify({"error": "Not authenticated"}), 401
    
    topic = request.args.get("topic") or request.json.get("topic") if request.is_json else None
    
    if get_help:
        help_text = get_help(topic)
        return jsonify({"action": "say", "message": help_text})
    
    return jsonify({"error": "Help system not available"})


@app.route("/session_summary", methods=["GET"])
def session_summary():
    """Get session summary and statistics"""
    if not session.get('authenticated'):
        return jsonify({"error": "Not authenticated"}), 401
    
    if get_session_summary:
        summary = get_session_summary()
        return jsonify({"action": "say", "message": summary})
    
    return jsonify({"error": "Session tracking not available"})


@app.route("/confirm_action", methods=["POST"])
def confirm_action():
    """Confirm a potentially dangerous action"""
    if not session.get('authenticated'):
        return jsonify({"error": "Not authenticated"}), 401
    
    data = request.json or {}
    command = data.get("command", "")
    description = data.get("description", "")
    user_confirmation = data.get("confirmed", False)
    
    if not command:
        return jsonify({"error": "No command specified"})
    
    if confirm_dangerous_action:
        confirmation_info = confirm_dangerous_action(command, description)
        
        if confirmation_info["requires_confirmation"]:
            if not user_confirmation:
                # Need confirmation
                return jsonify({
                    "action": "confirm",
                    "message": confirmation_info["message"],
                    "command": command
                })
        
        # Confirmed or not dangerous - proceed
        return jsonify({
            "action": "proceed",
            "message": f"Proceeding with: {command}"
        })
    
    return jsonify({"action": "proceed"})


@app.route("/guide", methods=["POST"])
def guided_help():
    """Provide step-by-step guidance"""
    if not session.get('authenticated'):
        return jsonify({"error": "Not authenticated"}), 401
    
    data = request.json or {}
    task = data.get("task", "")
    step = data.get("step", 1)
    total_steps = data.get("total_steps", 1)
    
    if not task:
        return jsonify({"error": "No task specified"})
    
    if paul.guide_task_completion:
        message = paul.guide_task_completion(task, step, total_steps)
        return jsonify({
            "action": "guide",
            "message": message,
            "step": step,
            "total_steps": total_steps
        })
    
    return jsonify({"error": "Guidance system not available"})


@app.route("/query_with_context", methods=["POST"])
def query_with_context():
    """Process query with conversation context"""
    if not session.get('authenticated'):
        return jsonify({"error": "Not authenticated"}), 401
    
    data = request.json or {}
    query = data.get("query", "")
    
    if not query:
        return jsonify({"error": "No query provided"})
    
    if process_query_with_context:
        success, message = process_query_with_context(query)
        
        if success:
            return jsonify({
                "action": "ai_response",
                "message": message,
                "context_aware": True
            })
    
    # Fallback to normal processing
    return jsonify({
        "action": "process_normal",
        "message": "Processing with standard mode",
        "query": query
    })


@app.route("/get_preferences", methods=["GET"])
def get_preferences():
    """Get user preferences"""
    if not session.get('authenticated'):
        return jsonify({"error": "Not authenticated"}), 401
    
    # Get preferences from conversation context if available
    preferences = {
        "verbose": False,
        "friendly": True,
        "voice_enabled": True,
        "confirmation_required": True
    }
    
    return jsonify(preferences)


@app.route("/set_preference", methods=["POST"])
def set_preference():
    """Set user preference"""
    if not session.get('authenticated'):
        return jsonify({"error": "Not authenticated"}), 401
    
    data = request.json or {}
    preference = data.get("preference", "")
    value = data.get("value", False)
    
    # TODO: Store preference persistently
    
    return jsonify({
        "success": True,
        "message": f"Updated: {preference} = {value}"
    })


if __name__ == "__main__":
    import os
    if os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        import webbrowser
        webbrowser.open('http://127.0.0.1:5000')
    app.run(debug=True, use_reloader=True)