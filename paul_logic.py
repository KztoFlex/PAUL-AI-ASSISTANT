import speech_recognition as sr
import os
import webbrowser
import urllib.parse
import json
import re
from pathlib import Path
from datetime import datetime
import shutil
import psutil
import platform

# Import conversation management
try:
    from conversation_manager import ConversationContext, ResponseGenerator, TaskAutomation, HelpSystem, UserGuidance
except ImportError:
    print("Conversation manager not available - using basic mode")
    ConversationContext = None
    ResponseGenerator = None
    TaskAutomation = None
    HelpSystem = None
    UserGuidance = None

# Import intelligent functions
try:
    from intelligent_functions import (
        process_query_with_context, get_intelligent_response, guide_task_completion,
        get_session_summary, get_help, confirm_dangerous_action, learn_user_preference,
        analyze_screen_intelligent, open_software_intelligent, search_files_intelligent
    )
except ImportError:
    print("Intelligent functions not available - using standard mode")
    process_query_with_context = None
    get_intelligent_response = None
    guide_task_completion = None
    get_session_summary = None
    get_help = None
    confirm_dangerous_action = None
    learn_user_preference = None
    analyze_screen_intelligent = None
    open_software_intelligent = None
    search_files_intelligent = None

# Initialize conversation context
conversation_context = None
try:
    if ConversationContext:
        conversation_context = ConversationContext()
except Exception as e:
    print(f"Error initializing conversation context: {e}")

try:
    import google.generativeai as genai
except Exception:
    print("Error importing Google GenerativeAI package")
    genai = None

try:
    from groq import Groq
except Exception:
    print("Error importing Groq package")
    Groq = None

try:
    from config import apikey, groq_api_key, tavily_api_key
    if not apikey or len(apikey) < 20:
        print("Warning: Gemini API key seems invalid. Will fallback to Groq if available.")
        apikey = None
except ImportError:
    try:
        from config import apikey, groq_api_key
        tavily_api_key = ""
    except ImportError:
        try:
            from config import apikey
            groq_api_key = ""
            tavily_api_key = ""
        except Exception as e:
            print(f"Error loading config: {e}")
            apikey = None
            groq_api_key = ""
            tavily_api_key = ""
except Exception as e:
    print(f"Error loading config: {e}")
    apikey = None
    groq_api_key = ""
    tavily_api_key = ""

# Multi-Agent System
class Agent:
    def __init__(self, name, role, system_prompt):
        self.name = name
        self.role = role
        self.system_prompt = system_prompt
    
    def process(self, query, context=""):
        """Process query with agent's specialized role"""
        full_prompt = f"{self.system_prompt}\n\nContext: {context}\n\nUser Query: {query}"
        return ai(full_prompt)

# Initialize agents
vision_agent = Agent(
    "Vision Agent",
    "Image Analysis",
    """You are an advanced Vision Agent with comprehensive image analysis capabilities.
Analyze images by:
1. Identifying all objects, people, text, and elements
2. Describing colors, composition, and visual details
3. Detecting and transcribing text (OCR)
4. Recognizing brands, logos, and items
5. Providing context and insights
6. Noting interesting or unusual details

Provide detailed, natural analysis as if describing to someone who can't see the image."""
)

researcher_agent = Agent(
    "Researcher Agent",
    "Research & Information",
    "You are a Researcher Agent specialized in finding and synthesizing information. Provide comprehensive, well-researched answers with facts, data, and citations when possible. Use web search results when available."
)

coder_agent = Agent(
    "Coder Agent",
    "Programming & Code",
    "You are a Coder Agent specialized in programming and software development. Write clean, efficient code with explanations. Help debug issues, explain programming concepts, and provide best practices."
)

selected_model_name = None
selected_model = None
genai_configured = False
groq_configured = False
genai_config_error = None
use_groq = False
model_detection_logs = []

# Try to configure Groq first (free and more reliable)
if Groq and groq_api_key and len(groq_api_key) > 20:
    try:
        groq_configured = True
        use_groq = True
        selected_model_name = "groq-llama"
        model_detection_logs.append("Groq/Llama configured successfully (FREE API)")
    except Exception as e:
        groq_configured = False
        model_detection_logs.append(f"Error configuring Groq: {e}")

# Configure Gemini for fallback (regardless of Groq status)
if genai and apikey:
    try:
        genai.configure(api_key=apikey)
        genai_configured = True
        # Current available Gemini models - verified working models
        candidate_models = [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-2.0-flash",
            "gemini-2.0-flash-001",
            "gemini-2.0-flash-lite",
            "gemini-flash-latest",
            "gemini-pro-latest",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
        ]
        default_generation_config = {
            "temperature": 0.7,
            "top_p": 0.95,
            "top_k": 40,
            "max_output_tokens": 2048,
        }
        model_detection_logs.append("Testing available Gemini generative models...")
        for mname in candidate_models:
            try:
                model_detection_logs.append(f"Trying model: {mname}")
                model_try = genai.GenerativeModel(mname, generation_config=default_generation_config)
                resp = model_try.generate_content("Hello")
                text = getattr(resp, "text", None)
                if not text:
                    if hasattr(resp, "candidates") and len(resp.candidates) > 0:
                        cand = resp.candidates[0]
                        text = getattr(cand, "content", None) or getattr(cand, "text", None)
                if text:
                    selected_model_name = mname
                    selected_model = model_try
                    model_detection_logs.append(f"Selected generative model: {mname}")
                    break
                else:
                    model_detection_logs.append(f"Model {mname} responded but no text candidate found.")
            except Exception as inner_e:
                error_str = str(inner_e)
                if "429" in error_str or "quota" in error_str.lower():
                    model_detection_logs.append(f"Model {mname} quota exceeded - skipping")
                    continue
                model_detection_logs.append(f"Model {mname} not usable: {str(inner_e)[:80]}")
        if not selected_model:
            model_detection_logs.append("No Gemini model available right now (quota/API issues). Using Groq.")
    except Exception as e:
        genai_configured = False
        genai_config_error = str(e)
        model_detection_logs.append(f"Error configuring Gemini/GenerativeAI: {genai_config_error}")

def say(text):
    print("SERVER (say):", text)

def takeCommand():
    return ""

def play_on_spotify(song_name):
    try:
        import requests
        search_url = f"https://www.google.com/search?q=site:open.spotify.com+{urllib.parse.quote_plus(song_name)}+track"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(search_url, headers=headers)
        import re
        matches = re.findall(r'https://open\.spotify\.com/track/[a-zA-Z0-9]+', response.text)
        if matches:
            track_url = matches[0]
            if '?' in track_url:
                track_url += '&autoplay=true'
            else:
                track_url += '?autoplay=true'
            return track_url
    except Exception:
        pass
    q = urllib.parse.quote_plus(song_name)
    return f"https://open.spotify.com/search/{q}"

def play_on_youtube(song_name):
    try:
        import requests
        search_url = f"https://www.google.com/search?q=site:youtube.com+{urllib.parse.quote_plus(song_name)}+official+music+video"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(search_url, headers=headers)
        import re
        matches = re.findall(r'(?:youtube\.com/watch\?v=|youtu.be/)([a-zA-Z0-9_-]+)', response.text)
        if matches:
            video_id = matches[0]
            return f"https://www.youtube.com/watch?v={video_id}&autoplay=1"
    except Exception:
        pass
    q = urllib.parse.quote_plus(song_name)
    return f"https://www.youtube.com/results?search_query={q}"

def evaluate_math(expression):
    try:
        safe_expr = ''.join(c for c in expression if c in '0123456789+-*/.() ')
        result = eval(safe_expr)
        return str(result)
    except:
        return None

def get_simple_response(prompt):
    prompt_lower = prompt.lower().strip()
    if not prompt_lower:
        return "Hi! How can I help you today?"
    qa_dict = {
        "hello": "Hello! How can I help you today?",
        "hi": "Hi! How can I assist you?",
        "hey": "Hey there! What can I do for you?",
        "good morning": "Good morning! Hope you're having a great start to your day!",
        "good afternoon": "Good afternoon! How may I assist you today?",
        "good evening": "Good evening! How can I help you?",
        "how are you": "I'm doing well, thank you for asking! How are you today?",
        "how are you doing": "I'm functioning perfectly! How's your day going?",
        "how's your day": "My day is going well! I enjoy helping people like you. How's yours?",
        "what's up": "Not much, just here to help! What's on your mind?",
        "how was your day": "Every day is a good day when I get to help people! How was yours?",
        "what is your name": "My name is PAUL, your personal AI assistant. Nice to meet you!",
        "who are you": "I'm PAUL, your personal AI assistant. I can help you with various tasks like calculations, playing music, opening websites, and more.",
        "what can you do": "I can help you with:\n- Basic calculations\n- Playing music on Spotify or YouTube\n- Opening websites\n- Showing time and date\n- Having friendly conversations\n- Answering questions\n- Assisting with daily tasks",
        "are you human": "No, I'm PAUL, an AI assistant designed to help make your day easier and more productive!",
        "are you real": "I'm an AI assistant named PAUL. While I'm not a real person, I'm really here to help you!",
        "i'm happy": "That's wonderful to hear! Happiness is contagious, even for AI assistants like me! 😊",
        "i'm sad": "I'm sorry to hear that. Remember that every cloud has a silver lining. Is there anything I can do to help cheer you up?",
        "i'm tired": "Taking breaks is important! Maybe I can help you with some tasks to make your day easier?",
        "i'm bored": "Well, we can't have that! Would you like to listen to some music, or perhaps I can tell you an interesting fact?",
        "thank you": "You're welcome! It's my pleasure to help!",
        "thanks": "Anytime! Let me know if you need anything else!",
        "goodbye": "Goodbye! Have a wonderful rest of your day!",
        "bye": "See you later! Take care!",
        "tell me a joke": "Why don't AI assistants tell jokes? Because they're afraid of being programmatically incorrect! 😄",
        "you're funny": "Thanks! I try to keep a good sense of humor in my circuits!",
        "you're smart": "Thank you! I'm always learning to serve you better!",
        "good job": "Thank you! I aim to please!",
        "well done": "Thanks! Your appreciation means a lot!",
        "you're helpful": "I'm glad I could help! That's what I'm here for!",
        "have a good day": "Thanks! I hope you have an amazing day too!",
        "have a good night": "Thank you! Sleep well and sweet dreams!",
        "good night": "Good night! Rest well and see you tomorrow!",
    }
    for key in qa_dict:
        if prompt_lower == key:
            return qa_dict[key]
    for key in qa_dict:
        key_words = set(key.split())
        prompt_words = set(prompt_lower.split())
        if key_words.issubset(prompt_words):
            return qa_dict[key]
    if any(word in prompt_lower for word in ["thank", "thanks"]):
        return "You're welcome! I'm happy to help!"
    elif any(word in prompt_lower for word in ["sorry", "apologies", "apologize"]):
        return "No need to apologize! I'm here to help."
    elif "help" in prompt_lower:
        return "I'll do my best to help! What do you need assistance with?"
    return None

def web_search(query):
    """Search the web using Tavily API for current information"""
    if not tavily_api_key:
        return None
    
    try:
        import requests
        response = requests.post(
            "https://api.tavily.com/search",
            json={
                "api_key": tavily_api_key,
                "query": query,
                "max_results": 3
            },
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            results = data.get('results', [])
            if results:
                search_context = "\n\nCurrent web search results:\n"
                for i, result in enumerate(results[:3], 1):
                    search_context += f"{i}. {result.get('title', '')}: {result.get('content', '')}\n"
                return search_context
        return None
    except Exception as e:
        print(f"Web search error: {e}")
        return None

def ai(prompt):
    # Get current date for context
    current_date = datetime.now().strftime("%B %d, %Y")
    
    # Check if query needs web search (current events, latest info, etc.)
    search_keywords = ['latest', 'current', 'today', 'now', 'recent', '2024', '2025', 'richest', 'who is']
    needs_search = any(keyword in prompt.lower() for keyword in search_keywords)
    
    web_context = ""
    if needs_search and tavily_api_key:
        web_context = web_search(prompt) or ""
    
    # Define PAUL's system personality
    system_message = f"""You are PAUL (Personal AI Universal Lexicon), a helpful, intelligent, and friendly AI assistant.
Today's date is {current_date}. Always provide the most current and accurate information available in your knowledge base.
{web_context}
You are designed to assist users with a wide variety of tasks including:
- Answering questions and providing information
- Helping with calculations and problem-solving
- Providing recommendations
- Having engaging conversations
- Helping users be more productive

When users ask who you are or what you can do, introduce yourself clearly as PAUL. Always be helpful, respectful, and accurate in your responses.
Be conversational but concise. Show personality while remaining professional."""
    
    # Try Groq first if configured
    if use_groq and groq_api_key:
        try:
            # Check for AI-related keywords
            if "using ai" in prompt.lower() or "artificial intelligence" in prompt.lower() or "ai" in prompt.lower():
                pass
            
            client = Groq(api_key=groq_api_key)
            
            # Try models in order of preference
            groq_models = [
                "llama-3.3-70b-versatile",
                "llama-3.1-70b-versatile",
                "llama-3.1-8b-instant",
                "mixtral-8x7b-32768",
                "gemma2-9b-it",
            ]
            
            response_text = None
            for model_name in groq_models:
                try:
                    message = client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": system_message},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.7,
                        max_tokens=2048,
                    )
                    response_text = message.choices[0].message.content
                    break
                except Exception as model_error:
                    if "decommissioned" in str(model_error):
                        continue
                    else:
                        raise
            
            if response_text:
                return {"choices": [{"text": response_text.strip()}]}
            else:
                return {"choices": [{"text": "Unable to get response from Groq API. Please try again."}]}
        except Exception as e:
            print(f"Groq API error: {e}")
            # Fall through to Gemini or fallback
    
    # Try Gemini as fallback
    if genai and genai_configured:
        try:
            if "using ai" in prompt.lower() or "artificial intelligence" in prompt.lower() or "ai" in prompt.lower():
                pass
            else:
                simple_response = get_simple_response(prompt)
                if simple_response:
                    return {"choices":[{"text": simple_response}]}
            
            # List of Gemini models to try in order
            gemini_models_to_try = [
                "gemini-2.0-flash-exp",
                "gemini-exp-1206",
                "gemini-2.0-flash-thinking-exp-1219",
                "gemini-2.0-flash-thinking-exp",
                "gemini-exp-1121",
                "gemini-1.5-flash",
                "gemini-1.5-flash-8b",
                "gemini-1.5-pro",
            ]
            
            # Try using selected model first
            if selected_model:
                gemini_models_to_try.insert(0, selected_model_name or "gemini-1.5-flash")
            
            response_text = None
            for model_name in gemini_models_to_try:
                try:
                    if isinstance(model_name, str):
                        model_to_use = genai.GenerativeModel(model_name)
                    else:
                        model_to_use = model_name
                    
                    enhanced_prompt = f"{system_message}\n\nUser Request: {prompt}\n\nPlease provide a comprehensive and accurate response."
                    response = model_to_use.generate_content(enhanced_prompt)
                    text = getattr(response, "text", None)
                    if not text:
                        if hasattr(response, "candidates") and len(response.candidates) > 0:
                            cand = response.candidates[0]
                            text = getattr(cand, "content", None) or getattr(cand, "text", None)
                    
                    if text:
                        response_text = text.strip()
                        break
                except Exception as model_error:
                    error_str = str(model_error)
                    if "429" in error_str or "quota" in error_str.lower():
                        continue  # Try next model on quota issues
                    elif "404" in error_str:
                        continue  # Try next model if not found
                    else:
                        raise  # Re-raise other errors
            
            if response_text:
                return {"choices":[{"text": response_text}]}
            else:
                # All Gemini models failed, return quota message
                return {"choices":[{"text": "Gemini API quota exceeded. Using Groq for requests. Please upgrade your Gemini plan for more requests."}]}
        except Exception as e:
            error_str = str(e)
            simple_response = get_simple_response(prompt)
            if simple_response:
                return {"choices":[{"text": simple_response}]}
            if "invalid_api_key" in error_str.lower():
                return {"choices":[{"text": "Error: Invalid API key. Please check your Gemini API key configuration."}]}
            elif "quota" in error_str.lower() or "429" in error_str:
                return {"choices":[{"text": "Gemini API quota exceeded. Using Groq for requests. Please upgrade your Gemini plan for more requests."}]}
            elif "rate_limit" in error_str.lower():
                return {"choices":[{"text": "The AI service is temporarily busy. Please try again in a few moments."}]}
            else:
                return {"choices":[{"text": "I'm operating in limited mode, but I can still help with basic tasks. Try asking for the time, date, calculations, or playing music!"}]}
    
    # If no API is configured, use simple responses
    if not groq_api_key and not apikey:
        return {"choices":[{"text": "Please configure an API key:\n1. Free Option: Get Groq API key from https://console.groq.com/keys\n2. Alternative: Use your Gemini API key from https://makersuite.google.com/app/apikey"}]}
    
    simple_response = get_simple_response(prompt)
    if simple_response:
        return {"choices":[{"text": simple_response}]}
    
    return {"choices":[{"text": "I'm operating in limited mode, but I can still help with basic tasks. Try asking for the time, date, calculations, or playing music!"}]}

def get_model_diagnostics():
    return {
        "genai_present": bool(genai),
        "genai_configured": bool(genai_configured),
        "genai_config_error": genai_config_error,
        "selected_model_name": selected_model_name,
        "detection_logs": model_detection_logs,
    }

def get_site_info(site_identifier):
    key = (site_identifier or "").lower().strip()
    common = {
        "youtube": {"name": "YouTube", "url": "https://www.youtube.com", "search": "https://www.youtube.com/results?search_query={}"},
        "netflix": {"name": "Netflix", "url": "https://www.netflix.com", "search": None},
        "prime": {"name": "Amazon Prime", "url": "https://www.primevideo.com", "search": None},
        "disney": {"name": "Disney+", "url": "https://www.hotstar.com", "search": None},
        "twitch": {"name": "Twitch", "url": "https://www.twitch.tv", "search": "https://www.twitch.tv/search?term={}"},
        "facebook": {"name": "Facebook", "url": "https://www.facebook.com", "search": None},
        "instagram": {"name": "Instagram", "url": "https://www.instagram.com", "search": None},
        "twitter": {"name": "Twitter", "url": "https://twitter.com", "search": None},
        "x": {"name": "X (Twitter)", "url": "https://twitter.com", "search": None},
        "linkedin": {"name": "LinkedIn", "url": "https://www.linkedin.com", "search": None},
        "reddit": {"name": "Reddit", "url": "https://www.reddit.com", "search": "https://www.reddit.com/search/?q={}"},
        "pinterest": {"name": "Pinterest", "url": "https://www.pinterest.com", "search": "https://www.pinterest.com/search/pins/?q={}"},
        "amazon": {"name": "Amazon", "url": "https://www.amazon.com", "search": "https://www.amazon.com/s?k={}"},
        "flipkart": {"name": "Flipkart", "url": "https://www.flipkart.com", "search": "https://www.flipkart.com/search?q={}"},
        "ebay": {"name": "eBay", "url": "https://www.ebay.com", "search": "https://www.ebay.com/sch/i.html?_nkw={}"},
        "spotify": {"name": "Spotify", "url": "https://open.spotify.com", "search": "https://open.spotify.com/search/{}"},
        "soundcloud": {"name": "SoundCloud", "url": "https://soundcloud.com", "search": "https://soundcloud.com/search?q={}"},
        "gaana": {"name": "Gaana", "url": "https://gaana.com", "search": "https://gaana.com/search/{}"},
        "google": {"name": "Google", "url": "https://www.google.com", "search": "https://www.google.com/search?q={}"},
        "bing": {"name": "Bing", "url": "https://www.bing.com", "search": "https://www.bing.com/search?q={}"},
        "yahoo": {"name": "Yahoo", "url": "https://www.yahoo.com", "search": "https://search.yahoo.com/search?p={}"},
        "gmail": {"name": "Gmail", "url": "https://mail.google.com", "search": None},
        "maps": {"name": "Google Maps", "url": "https://maps.google.com", "search": "https://www.google.com/maps/search/{}"},
        "drive": {"name": "Google Drive", "url": "https://drive.google.com", "search": None},
        "translate": {"name": "Google Translate", "url": "https://translate.google.com", "search": None},
        "github": {"name": "GitHub", "url": "https://github.com", "search": "https://github.com/search?q={}"},
        "stackoverflow": {"name": "Stack Overflow", "url": "https://stackoverflow.com", "search": "https://stackoverflow.com/search?q={}"},
        "medium": {"name": "Medium", "url": "https://medium.com", "search": "https://medium.com/search?q={}"},
        "wikipedia": {"name": "Wikipedia", "url": "https://www.wikipedia.org", "search": "https://en.wikipedia.org/w/index.php?search={}"},
        "news": {"name": "Google News", "url": "https://news.google.com", "search": "https://news.google.com/search?q={}"},
        "bbc": {"name": "BBC", "url": "https://www.bbc.com", "search": "https://www.bbc.co.uk/search?q={}"},
        "cnn": {"name": "CNN", "url": "https://www.cnn.com", "search": "https://www.cnn.com/search?q={}"},
        "weather": {"name": "Weather", "url": "https://weather.com", "search": "https://weather.com/search/search?where={}"},
        "sbi": {"name": "State Bank of India", "url": "https://www.onlinesbi.sbi.bank.in", "search": None},
    }
    if key in common:
        return common[key]
    if "." in key and not key.startswith("http"):
        url = "https://" + key
        return {"name": key, "url": url, "search": None}
    if genai and genai_configured and selected_model:
        try:
            prompt = f"""Find the official website URL for '{site_identifier}'. 
            Return ONLY the homepage URL without any explanation. 
            The URL should start with http:// or https:// and should be the main website.
            If unsure, return NOT_FOUND"""
            response = selected_model.generate_content(prompt)
            url = getattr(response, "text", "").strip()
            if url and url.startswith(("http://", "https://")) and "." in url:
                return {"name": site_identifier.title(), "url": url, "search": None}
        except Exception as e:
            print(f"Error using AI to find website: {e}")
    try:
        import requests
        search_url = f"https://www.google.com/search?q={urllib.parse.quote_plus(site_identifier + ' official website')}"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(search_url, headers=headers)
        matches = re.findall(r'https?://[^"\' ><]+', response.text)
        if matches:
            filtered_urls = [url for url in matches 
                           if not any(x in url.lower() for x in ['google', 'youtube', 'facebook', 'twitter'])]
            if filtered_urls:
                return {"name": site_identifier.title(), "url": filtered_urls[0], "search": None}
    except Exception as e:
        print(f"Error searching for website: {e}")
    return {"name": site_identifier.title(), "url": "NOT_FOUND", "search": None}

def open_software(software_name):
    software_paths = {
        "telegram": [r"C:\Users\%USERNAME%\AppData\Roaming\Telegram Desktop\Telegram.exe"],
        "whatsapp": [
            r"C:\Users\%USERNAME%\AppData\Local\WhatsApp\WhatsApp.exe",
            r"C:\Users\%USERNAME%\AppData\Local\Programs\WhatsApp\WhatsApp.exe",
            r"C:\Program Files\WindowsApps\WhatsAppDesktop_*\WhatsApp.exe",
            r"C:\Program Files\WhatsApp\WhatsApp.exe"
        ],
        "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe"],
        "firefox": [r"C:\Program Files\Mozilla Firefox\firefox.exe"],
        "notepad": [r"C:\Windows\system32\notepad.exe"],
        "calculator": [r"C:\Windows\System32\calc.exe"],
        "vscode": [r"C:\Users\%USERNAME%\AppData\Local\Programs\Microsoft VS Code\Code.exe"],
        "word": [r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE"],
        "excel": [r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE"],
        "powerpoint": [r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE"],
    }
    name = (software_name or "").lower()
    def try_path(path):
        try:
            expanded_path = os.path.expandvars(path)
            if '*' in expanded_path:
                base_dir = os.path.dirname(expanded_path.split('*')[0])
                if os.path.exists(base_dir):
                    matching_dirs = []
                    for item in os.listdir(base_dir):
                        full_item_path = os.path.join(base_dir, item)
                        if os.path.isdir(full_item_path) and expanded_path.split('*')[1].strip('\\') in os.listdir(full_item_path):
                            matching_dirs.append(full_item_path)
                    if matching_dirs:
                        latest_dir = max(matching_dirs, key=os.path.getmtime)
                        expanded_path = os.path.join(latest_dir, expanded_path.split('*')[1].strip('\\'))
            if os.path.exists(expanded_path):
                os.startfile(expanded_path)
                return True
        except Exception:
            pass
        return False
    for key, paths in software_paths.items():
        if key in name:
            for path in paths:
                if try_path(path):
                    return True, f"Opening {key.title()}..."
    common_paths = [
        r"C:\Program Files",
        r"C:\Program Files (x86)",
        r"C:\Users\%USERNAME%\AppData\Local",
        r"C:\Users\%USERNAME%\AppData\Roaming",
        r"C:\Users\%USERNAME%\AppData\Local\Programs",
        r"C:\Program Files\WindowsApps",
    ]
    expanded_common_paths = [os.path.expandvars(p) for p in common_paths]
    found_executables = []
    for base_path in expanded_common_paths:
        if os.path.exists(base_path):
            for root, dirs, files in os.walk(base_path):
                if any(skip in root.lower() for skip in ['windows defender', 'windowspowershell', 'microsoft.net']):
                    continue
                for file in files:
                    if name in file.lower() and file.lower().endswith('.exe'):
                        found_executables.append(os.path.join(root, file))
    if found_executables:
        found_executables.sort(key=lambda x: (len(x), 0 if name == os.path.splitext(os.path.basename(x))[0].lower() else 1))
        try:
            os.startfile(found_executables[0])
            return True, f"Opening {os.path.basename(found_executables[0])}..."
        except Exception as e:
            return False, f"Error opening {os.path.basename(found_executables[0])}: {str(e)}"
    return False, f"Sorry, I couldn't find {software_name} on your computer. Common installation paths checked:\n" + \
           "\n".join([f"- {p}" for p in common_paths]) + \
           "\n\nIf the application is installed elsewhere, please provide the correct path."

def create_folder(folder_name, location):
    """Create a folder at specified location"""
    try:
        # Expand environment variables
        location = os.path.expandvars(location)
        
        # Create full path
        full_path = os.path.join(location, folder_name)
        
        # Check if folder already exists
        if os.path.exists(full_path):
            return False, f"Folder '{folder_name}' already exists at {location}"
        
        # Create the folder
        os.makedirs(full_path)
        return True, f"Successfully created folder '{folder_name}' at {location}"
    except PermissionError:
        return False, f"Permission denied. Cannot create folder at {location}"
    except Exception as e:
        return False, f"Error creating folder: {str(e)}"

def delete_folder(folder_path):
    """Delete a folder at specified path"""
    try:
        # Expand environment variables
        folder_path = os.path.expandvars(folder_path)
        
        # Check if folder exists
        if not os.path.exists(folder_path):
            return False, f"Folder not found: {folder_path}"
        
        # Check if it's a directory
        if not os.path.isdir(folder_path):
            return False, f"Path is not a folder: {folder_path}"
        
        # Delete the folder
        import shutil
        shutil.rmtree(folder_path)
        return True, f"Successfully deleted folder: {folder_path}"
    except PermissionError:
        return False, f"Permission denied. Cannot delete folder: {folder_path}"
    except Exception as e:
        return False, f"Error deleting folder: {str(e)}"

# FILE OPERATIONS
def copy_file(source, destination):
    """Copy file from source to destination"""
    try:
        source = os.path.expandvars(source)
        destination = os.path.expandvars(destination)
        
        if not os.path.exists(source):
            return False, f"Source file not found: {source}"
        
        shutil.copy2(source, destination)
        return True, f"Successfully copied file to {destination}"
    except Exception as e:
        return False, f"Error copying file: {str(e)}"

def move_file(source, destination):
    """Move file from source to destination"""
    try:
        source = os.path.expandvars(source)
        destination = os.path.expandvars(destination)
        
        if not os.path.exists(source):
            return False, f"Source file not found: {source}"
        
        shutil.move(source, destination)
        return True, f"Successfully moved file to {destination}"
    except Exception as e:
        return False, f"Error moving file: {str(e)}"

def rename_file(old_path, new_name):
    """Rename a file"""
    try:
        old_path = os.path.expandvars(old_path)
        
        if not os.path.exists(old_path):
            return False, f"File not found: {old_path}"
        
        directory = os.path.dirname(old_path)
        new_path = os.path.join(directory, new_name)
        
        os.rename(old_path, new_path)
        return True, f"Successfully renamed to {new_name}"
    except Exception as e:
        return False, f"Error renaming file: {str(e)}"

def search_files(filename, search_path=None):
    """Search for files by name"""
    try:
        if not search_path:
            search_path = os.path.expanduser("~")
        else:
            search_path = os.path.expandvars(search_path)
        
        found_files = []
        for root, dirs, files in os.walk(search_path):
            for file in files:
                if filename.lower() in file.lower():
                    found_files.append(os.path.join(root, file))
                    if len(found_files) >= 10:  # Limit to 10 results
                        break
            if len(found_files) >= 10:
                break
        
        if found_files:
            result = "Found files:\n" + "\n".join(found_files[:10])
            return True, result
        else:
            return False, f"No files found matching '{filename}'"
    except Exception as e:
        return False, f"Error searching files: {str(e)}"

def open_file(file_path):
    """Open file with default application"""
    try:
        file_path = os.path.expandvars(file_path)
        
        if not os.path.exists(file_path):
            return False, f"File not found: {file_path}"
        
        os.startfile(file_path)
        return True, f"Opening {os.path.basename(file_path)}"
    except Exception as e:
        return False, f"Error opening file: {str(e)}"

def empty_recycle_bin():
    """Empty the recycle bin"""
    try:
        import winshell
        winshell.recycle_bin().empty(confirm=False, show_progress=False, sound=False)
        return True, "Recycle bin emptied successfully"
    except ImportError:
        try:
            os.system('rd /s /q %systemdrive%\\$Recycle.bin')
            return True, "Recycle bin emptied successfully"
        except:
            return False, "Could not empty recycle bin"
    except Exception as e:
        return False, f"Error emptying recycle bin: {str(e)}"

# SYSTEM INFORMATION
def get_battery_status():
    """Get battery status"""
    try:
        battery = psutil.sensors_battery()
        if battery:
            percent = battery.percent
            plugged = "Plugged in" if battery.power_plugged else "On battery"
            return True, f"Battery: {percent}% - {plugged}"
        else:
            return False, "No battery detected"
    except Exception as e:
        return False, f"Error getting battery status: {str(e)}"

def get_disk_space():
    """Get disk space information"""
    try:
        partitions = psutil.disk_partitions()
        result = "Disk Space:\n"
        for partition in partitions:
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                total_gb = usage.total / (1024**3)
                used_gb = usage.used / (1024**3)
                free_gb = usage.free / (1024**3)
                result += f"{partition.device} - Total: {total_gb:.1f}GB, Used: {used_gb:.1f}GB, Free: {free_gb:.1f}GB ({usage.percent}%)\n"
            except:
                continue
        return True, result
    except Exception as e:
        return False, f"Error getting disk space: {str(e)}"

def get_ram_usage():
    """Get RAM usage"""
    try:
        ram = psutil.virtual_memory()
        total_gb = ram.total / (1024**3)
        used_gb = ram.used / (1024**3)
        available_gb = ram.available / (1024**3)
        result = f"RAM: {used_gb:.1f}GB used of {total_gb:.1f}GB ({ram.percent}% used) - {available_gb:.1f}GB available"
        return True, result
    except Exception as e:
        return False, f"Error getting RAM usage: {str(e)}"

def get_system_info():
    """Get system information"""
    try:
        result = f"""System Information:
OS: {platform.system()} {platform.release()}
Processor: {platform.processor()}
Architecture: {platform.machine()}
Computer Name: {platform.node()}"""
        return True, result
    except Exception as e:
        return False, f"Error getting system info: {str(e)}"

# QUICK ACTIONS
def take_screenshot(filename=None):
    """Take a screenshot"""
    try:
        from PIL import ImageGrab
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"screenshot_{timestamp}.png"
        
        desktop = os.path.expanduser("~\\Desktop")
        filepath = os.path.join(desktop, filename)
        
        screenshot = ImageGrab.grab()
        screenshot.save(filepath)
        return True, f"Screenshot saved to {filepath}"
    except Exception as e:
        return False, f"Error taking screenshot: {str(e)}"

def adjust_volume(action):
    """Adjust system volume"""
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        
        if action == "mute":
            volume.SetMute(1, None)
            return True, "Volume muted"
        elif action == "unmute":
            volume.SetMute(0, None)
            return True, "Volume unmuted"
        elif action == "up":
            current = volume.GetMasterVolumeLevelScalar()
            volume.SetMasterVolumeLevelScalar(min(1.0, current + 0.1), None)
            return True, "Volume increased"
        elif action == "down":
            current = volume.GetMasterVolumeLevelScalar()
            volume.SetMasterVolumeLevelScalar(max(0.0, current - 0.1), None)
            return True, "Volume decreased"
        elif action == "max":
            volume.SetMasterVolumeLevelScalar(1.0, None)
            return True, "Volume set to maximum"
        else:
            return False, "Invalid volume action"
    except:
        # Fallback to simple commands
        try:
            if action == "mute":
                os.system('nircmd.exe mutesysvolume 1')
            elif action == "unmute":
                os.system('nircmd.exe mutesysvolume 0')
            elif action == "up":
                os.system('nircmd.exe changesysvolume 2000')
            elif action == "down":
                os.system('nircmd.exe changesysvolume -2000')
            return True, f"Volume {action}"
        except:
            return False, "Could not adjust volume"

def lock_computer():
    """Lock the computer"""
    try:
        os.system('rundll32.exe user32.dll,LockWorkStation')
        return True, "Computer locked"
    except Exception as e:
        return False, f"Error locking computer: {str(e)}"

def shutdown_computer(action="shutdown"):
    """Shutdown or restart computer"""
    try:
        if action == "shutdown":
            os.system('shutdown /s /t 5')
            return True, "Computer will shutdown in 5 seconds"
        elif action == "restart":
            os.system('shutdown /r /t 5')
            return True, "Computer will restart in 5 seconds"
        elif action == "cancel":
            os.system('shutdown /a')
            return True, "Shutdown cancelled"
        else:
            return False, "Invalid action"
    except Exception as e:
        return False, f"Error: {str(e)}"

def read_text_aloud(text):
    """Read text aloud using text-to-speech"""
    try:
        import pyttsx3
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        return True, "Text read aloud"
    except:
        return False, "Text-to-speech not available"

def analyze_image(image_path):
    """Analyze image using advanced vision AI"""
    try:
        from PIL import Image
        img = Image.open(image_path)
        
        if not genai or not apikey:
            return False, "API key required for image analysis"
        
        vision_models = ['gemini-2.0-flash-exp', 'gemini-1.5-flash', 'gemini-1.5-pro']
        
        enhanced_prompt = """Analyze this image comprehensively:
1. Identify all objects, people, text, and elements visible
2. Describe colors, composition, and visual details
3. Detect and transcribe any text or writing (OCR)
4. Identify brands, logos, or recognizable items
5. Provide context about what's happening
6. Note any interesting or unusual details

Provide a detailed, natural analysis as if you're describing it to someone who can't see it."""
        
        for model_name in vision_models:
            try:
                model = genai.GenerativeModel(model_name)
                response = model.generate_content([enhanced_prompt, img])
                return True, response.text
            except:
                continue
        
        return False, "No available vision model found"
    except Exception as e:
        return False, f"Error analyzing image: {str(e)}"

def research_query(query):
    """Research query using Researcher Agent with web search"""
    try:
        # Get web search results
        web_context = web_search(query) or ""
        
        # Use researcher agent
        response = researcher_agent.process(query, web_context)
        return True, response['choices'][0]['text']
    except Exception as e:
        return False, f"Error researching: {str(e)}"

def code_assistance(query):
    """Get coding help from Coder Agent"""
    try:
        response = coder_agent.process(query)
        return True, response['choices'][0]['text']
    except Exception as e:
        return False, f"Error with code assistance: {str(e)}"

def analyze_screen():
    """Analyze current screen using Vision Agent"""
    try:
        from PIL import ImageGrab
        import io
        
        if not genai:
            return False, "Vision analysis not available - Gemini AI library not installed"
        
        if not apikey:
            return False, "Vision analysis not available - API key not configured. Please set up your Gemini API key in config.py"
        
        # Capture screenshot
        screenshot = ImageGrab.grab()
        
        # Convert to RGB if necessary (remove alpha channel)
        if screenshot.mode == 'RGBA':
            screenshot = screenshot.convert('RGB')
        
        # Prioritize the already-tested selected model
        vision_models = []
        if selected_model_name:
            vision_models.append(selected_model_name)
            print(f"[Vision Agent] Using pre-detected model: {selected_model_name}")
        
        # Add fallback models in order of preference
        vision_models.extend([
            'gemini-2.5-flash',
            'gemini-2.5-pro',
            'gemini-2.0-flash',
            'gemini-2.0-flash-001',
            'gemini-2.0-flash-lite',
            'gemini-flash-latest',
        ])
        
        # Remove duplicates while preserving order
        vision_models = list(dict.fromkeys(vision_models))
        
        enhanced_prompt = """Analyze this screen comprehensively:
1. Identify all objects, people, text, and elements visible
2. Describe colors, composition, and visual details
3. Detect and transcribe any text or writing (OCR)
4. Identify brands, logos, or recognizable items
5. Provide context about what's happening
6. Note any interesting or unusual details

Provide a detailed, natural analysis as if you're describing it to someone who can't see the image."""
        
        response_text = None
        last_error = None
        
        for model_name in vision_models:
            try:
                print(f"[Vision Agent] Trying model: {model_name}")
                model = genai.GenerativeModel(model_name)
                # Properly format the request with image
                response = model.generate_content([
                    enhanced_prompt,
                    screenshot
                ])
                
                # Extract text from response
                if hasattr(response, 'text') and response.text:
                    response_text = response.text
                    print(f"[Vision Agent] Success with {model_name}")
                    break
                else:
                    print(f"[Vision Agent] {model_name} returned empty response")
                    last_error = "Model returned empty response"
                    continue
                    
            except Exception as model_error:
                error_msg = str(model_error)
                print(f"[Vision Agent] Error with {model_name}: {error_msg}")
                last_error = error_msg
                
                # Check for specific error types
                if "429" in error_msg or "quota" in error_msg.lower():
                    return False, f"Gemini API quota exceeded. Please check your API usage at https://console.cloud.google.com/apis/api/generativelanguage.googleapis.com/quotas"
                elif "invalid" in error_msg.lower() and "api" in error_msg.lower():
                    return False, "Invalid API key. Please verify your Gemini API key in config.py"
                elif "401" in error_msg or "unauthorized" in error_msg.lower():
                    return False, "Unauthorized - API key is not valid or has expired"
                
                continue
        
        if response_text:
            return True, response_text
        else:
            error_detail = f" (Last error: {last_error})" if last_error else "No models available"
            return False, f"Vision analysis not available - All vision models failed{error_detail}. Please check your API configuration and quota."
            
    except ImportError as e:
        return False, f"Missing dependency for vision analysis: {str(e)}. Please run: pip install pillow"
    except Exception as e:
        print(f"[Vision Agent] Unexpected error: {str(e)}")
        return False, f"Error analyzing screen: {str(e)}"
        
        enhanced_prompt = """Analyze this screen comprehensively:
1. Identify all objects, people, text, and elements visible
2. Describe colors, composition, and visual details
3. Detect and transcribe any text or writing (OCR)
4. Identify brands, logos, or recognizable items
5. Provide context about what's happening
6. Note any interesting or unusual details

Provide a detailed, natural analysis as if you're describing it to someone who can't see the image."""
        
        response_text = None
        last_error = None
        
        for model_name in vision_models:
            try:
                print(f"[Vision Agent] Trying model: {model_name}")
                model = genai.GenerativeModel(model_name)
                # Properly format the request with image
                response = model.generate_content([
                    enhanced_prompt,
                    screenshot
                ])
                
                # Extract text from response
                if hasattr(response, 'text') and response.text:
                    response_text = response.text
                    print(f"[Vision Agent] Success with {model_name}")
                    break
                else:
                    print(f"[Vision Agent] {model_name} returned empty response")
                    last_error = "Model returned empty response"
                    continue
                    
            except Exception as model_error:
                error_msg = str(model_error)
                print(f"[Vision Agent] Error with {model_name}: {error_msg}")
                last_error = error_msg
                
                # Check for specific error types
                if "429" in error_msg or "quota" in error_msg.lower():
                    return False, f"Gemini API quota exceeded. Please check your API usage at https://console.cloud.google.com/apis/api/generativelanguage.googleapis.com/quotas"
                elif "invalid" in error_msg.lower() and "api" in error_msg.lower():
                    return False, "Invalid API key. Please verify your Gemini API key in config.py"
                elif "401" in error_msg or "unauthorized" in error_msg.lower():
                    return False, "Unauthorized - API key is not valid or has expired"
                
                continue
        
        if response_text:
            return True, response_text
        else:
            error_detail = f" (Last error: {last_error})" if last_error else "No models available"
            return False, f"Vision analysis not available - All vision models failed{error_detail}. Please check your API configuration and quota."
            
    except ImportError as e:
        return False, f"Missing dependency for vision analysis: {str(e)}. Please run: pip install pillow"
    except Exception as e:
        print(f"[Vision Agent] Unexpected error: {str(e)}")
        return False, f"Error analyzing screen: {str(e)}"

def visual_question_answering(question):
    """Answer questions about current screen content"""
    try:
        from PIL import ImageGrab
        
        if not genai:
            return False, "Visual Q&A not available - Gemini AI library not installed"
        
        if not apikey:
            return False, "Visual Q&A not available - API key not configured. Please set up your Gemini API key in config.py"
        
        # Capture screenshot
        screenshot = ImageGrab.grab()
        
        # Convert to RGB if necessary
        if screenshot.mode == 'RGBA':
            screenshot = screenshot.convert('RGB')
        
        # Prioritize the already-tested selected model
        vision_models = []
        if selected_model_name:
            vision_models.append(selected_model_name)
            print(f"[Visual Q&A] Using pre-detected model: {selected_model_name}")
        
        # Add fallback models in order of preference
        vision_models.extend([
            'gemini-2.5-flash',
            'gemini-2.5-pro',
            'gemini-2.0-flash',
            'gemini-2.0-flash-001',
            'gemini-2.0-flash-lite',
            'gemini-flash-latest',
        ])
        
        # Remove duplicates while preserving order
        vision_models = list(dict.fromkeys(vision_models))
        
        enhanced_prompt = f"""{question}

Based on what you see in this screen, provide a detailed and accurate answer."""
        
        response_text = None
        last_error = None
        
        for model_name in vision_models:
            try:
                print(f"[Visual Q&A] Trying model: {model_name}")
                model = genai.GenerativeModel(model_name)
                # Properly format the request with image
                response = model.generate_content([
                    enhanced_prompt,
                    screenshot
                ])
                
                # Extract text from response
                if hasattr(response, 'text') and response.text:
                    response_text = response.text
                    print(f"[Visual Q&A] Success with {model_name}")
                    break
                else:
                    print(f"[Visual Q&A] {model_name} returned empty response")
                    last_error = "Model returned empty response"
                    continue
                    
            except Exception as model_error:
                error_msg = str(model_error)
                print(f"[Visual Q&A] Error with {model_name}: {error_msg}")
                last_error = error_msg
                
                # Check for specific error types
                if "429" in error_msg or "quota" in error_msg.lower():
                    return False, f"Gemini API quota exceeded. Please check your API usage at https://console.cloud.google.com/apis/api/generativelanguage.googleapis.com/quotas"
                elif "invalid" in error_msg.lower() and "api" in error_msg.lower():
                    return False, "Invalid API key. Please verify your Gemini API key in config.py"
                elif "401" in error_msg or "unauthorized" in error_msg.lower():
                    return False, "Unauthorized - API key is not valid or has expired"
                
                continue
        
        if response_text:
            return True, response_text
        else:
            error_detail = f" (Last error: {last_error})" if last_error else "No models available"
            return False, f"Visual Q&A failed - All vision models failed{error_detail}. Please check your API configuration and quota."
            
    except ImportError as e:
        return False, f"Missing dependency for visual analysis: {str(e)}. Please run: pip install pillow"
    except Exception as e:
        print(f"[Visual Q&A] Unexpected error: {str(e)}")
        return False, f"Error answering visual question: {str(e)}"
        
        enhanced_prompt = f"""{question}

Based on what you see in this screen, provide a detailed and accurate answer."""
        
        response_text = None
        last_error = None
        
        for model_name in vision_models:
            try:
                print(f"[Visual Q&A] Trying model: {model_name}")
                model = genai.GenerativeModel(model_name)
                # Properly format the request with image
                response = model.generate_content([
                    enhanced_prompt,
                    screenshot
                ])
                
                # Extract text from response
                if hasattr(response, 'text') and response.text:
                    response_text = response.text
                    print(f"[Visual Q&A] Success with {model_name}")
                    break
                else:
                    print(f"[Visual Q&A] {model_name} returned empty response")
                    last_error = "Model returned empty response"
                    continue
                    
            except Exception as model_error:
                error_msg = str(model_error)
                print(f"[Visual Q&A] Error with {model_name}: {error_msg}")
                last_error = error_msg
                
                # Check for specific error types
                if "429" in error_msg or "quota" in error_msg.lower():
                    return False, f"Gemini API quota exceeded. Please check your API usage at https://console.cloud.google.com/apis/api/generativelanguage.googleapis.com/quotas"
                elif "invalid" in error_msg.lower() and "api" in error_msg.lower():
                    return False, "Invalid API key. Please verify your Gemini API key in config.py"
                elif "401" in error_msg or "unauthorized" in error_msg.lower():
                    return False, "Unauthorized - API key is not valid or has expired"
                
                continue
        
        if response_text:
            return True, response_text
        else:
            error_detail = f" (Last error: {last_error})" if last_error else "No models available"
            return False, f"Visual Q&A failed - All vision models failed{error_detail}. Please check your API configuration and quota."
            
    except ImportError as e:
        return False, f"Missing dependency for visual analysis: {str(e)}. Please run: pip install pillow"
    except Exception as e:
        print(f"[Visual Q&A] Unexpected error: {str(e)}")
        return False, f"Error answering visual question: {str(e)}"


def analyze_files(file_paths, query=""):
    """Analyze multiple files (images, PDFs, documents) using AI"""
    try:
        if not file_paths:
            return False, "No files provided"
        
        results = []
        
        for file_path in file_paths:
            file_ext = os.path.splitext(file_path)[1].lower()
            filename = os.path.basename(file_path)
            
            # Handle images
            if file_ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp']:
                try:
                    from PIL import Image
                    img = Image.open(file_path)
                    
                    # Convert to RGB if necessary
                    if img.mode == 'RGBA':
                        img = img.convert('RGB')
                    
                    # Enhanced prompt for comprehensive analysis
                    vision_prompt = f"""{query if query else ''}

Analyze this image comprehensively:
1. Identify all objects, people, text, and elements visible
2. Describe colors, composition, and visual details
3. Detect and transcribe any text or writing (OCR)
4. Identify brands, logos, or recognizable items
5. Provide context about what's happening
6. Note any interesting or unusual details

Provide a detailed, natural analysis as if you're describing it to someone who can't see it."""
                    
                    if genai and apikey:
                        # Use already-detected model or fallback list
                        vision_models = []
                        if selected_model_name and selected_model:
                            vision_models.append(selected_model_name)
                        vision_models.extend([
                            'gemini-2.5-flash',
                            'gemini-2.5-pro',
                            'gemini-2.0-flash',
                            'gemini-2.0-flash-001',
                            'gemini-2.0-flash-lite',
                            'gemini-flash-latest',
                        ])
                        
                        # Remove duplicates while preserving order
                        vision_models = list(dict.fromkeys(vision_models))
                        
                        response_text = None
                        last_error = None
                        
                        for model_name in vision_models:
                            try:
                                print(f"[File Analysis] Analyzing image with {model_name}: {filename}")
                                model = genai.GenerativeModel(model_name)
                                response = model.generate_content([vision_prompt, img])
                                
                                if hasattr(response, 'text') and response.text:
                                    response_text = response.text
                                    print(f"[File Analysis] Successfully analyzed {filename}")
                                    break
                                else:
                                    last_error = "Model returned empty response"
                                    continue
                            except Exception as model_error:
                                error_msg = str(model_error)
                                print(f"[File Analysis] Error with {model_name} on {filename}: {error_msg}")
                                last_error = error_msg
                                
                                if "429" in error_msg or "quota" in error_msg.lower():
                                    results.append(f"⚠️ {filename}: API quota exceeded - please check your API usage")
                                    break
                                continue
                        
                        if response_text:
                            results.append(f"📷 {filename}:\n{response_text}")
                        elif last_error and "429" not in last_error and "quota" not in last_error.lower():
                            results.append(f"⚠️ {filename}: Could not analyze image - {last_error}")
                        else:
                            results.append(f"⚠️ {filename}: No available vision model")
                    else:
                        results.append(f"⚠️ {filename}: API key required for image analysis")
                except ImportError:
                    results.append(f"⚠️ {filename}: Pillow not installed. Run: pip install pillow")
                except Exception as e:
                    print(f"[File Analysis] Error analyzing {filename}: {str(e)}")
                    results.append(f"❌ {filename}: Error - {str(e)}")

            
            # Handle PDFs
            elif file_ext == '.pdf':
                try:
                    import PyPDF2
                    with open(file_path, 'rb') as f:
                        pdf = PyPDF2.PdfReader(f)
                        text = ""
                        for page in pdf.pages[:5]:  # First 5 pages
                            text += page.extract_text()
                    
                    if text.strip():
                        prompt = f"Analyze this PDF content:\n{text[:3000]}\n\nUser query: {query if query else 'Summarize the document'}"
                        ai_response = ai(prompt)
                        results.append(f"📄 {filename}:\n{ai_response['choices'][0]['text']}")
                    else:
                        results.append(f"❌ Could not extract text from {filename}")
                except ImportError:
                    results.append(f"❌ PyPDF2 not installed. Run: pip install PyPDF2")
                except Exception as e:
                    results.append(f"❌ Error reading {filename}: {str(e)}")
            
            # Handle text files
            elif file_ext == '.txt':
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        text = f.read(3000)  # First 3000 chars
                    prompt = f"Analyze this text file:\n{text}\n\nUser query: {query if query else 'Summarize the content'}"
                    ai_response = ai(prompt)
                    results.append(f"📝 {filename}:\n{ai_response['choices'][0]['text']}")
                except Exception as e:
                    results.append(f"❌ Error reading {filename}: {str(e)}")
            
            # Handle Word documents
            elif file_ext in ['.doc', '.docx']:
                try:
                    import docx
                    doc = docx.Document(file_path)
                    text = "\n".join([para.text for para in doc.paragraphs[:50]])  # First 50 paragraphs
                    
                    if text.strip():
                        prompt = f"Analyze this Word document:\n{text[:3000]}\n\nUser query: {query if query else 'Summarize the document'}"
                        ai_response = ai(prompt)
                        results.append(f"📄 {filename}:\n{ai_response['choices'][0]['text']}")
                    else:
                        results.append(f"❌ Document appears to be empty: {filename}")
                except ImportError:
                    results.append(f"❌ python-docx not installed. Run: pip install python-docx")
                except Exception as e:
                    results.append(f"❌ Error reading {filename}: {str(e)}")
            
            # Handle Excel files
            elif file_ext in ['.xls', '.xlsx']:
                try:
                    import pandas as pd
                    df = pd.read_excel(file_path, nrows=20)  # First 20 rows
                    data_summary = f"Columns: {', '.join(df.columns.tolist())}\n\nFirst few rows:\n{df.head().to_string()}"
                    
                    prompt = f"Analyze this Excel data:\n{data_summary}\n\nUser query: {query if query else 'Summarize the data'}"
                    ai_response = ai(prompt)
                    results.append(f"📊 {filename}:\n{ai_response['choices'][0]['text']}")
                except ImportError:
                    results.append(f"❌ pandas and openpyxl not installed. Run: pip install pandas openpyxl")
                except Exception as e:
                    results.append(f"❌ Error reading {filename}: {str(e)}")
            
            # Handle PowerPoint files
            elif file_ext in ['.ppt', '.pptx']:
                try:
                    from pptx import Presentation
                    prs = Presentation(file_path)
                    text = ""
                    for slide in prs.slides[:10]:  # First 10 slides
                        for shape in slide.shapes:
                            if hasattr(shape, "text"):
                                text += shape.text + "\n"
                    
                    if text.strip():
                        prompt = f"Analyze this PowerPoint presentation:\n{text[:3000]}\n\nUser query: {query if query else 'Summarize the presentation'}"
                        ai_response = ai(prompt)
                        results.append(f"📊 {filename}:\n{ai_response['choices'][0]['text']}")
                    else:
                        results.append(f"❌ Could not extract text from {filename}")
                except ImportError:
                    results.append(f"❌ python-pptx not installed. Run: pip install python-pptx")
                except Exception as e:
                    results.append(f"❌ Error reading {filename}: {str(e)}")
            
            else:
                results.append(f"❌ Unsupported file type: {filename}")
        
        if results:
            return True, "\n\n".join(results)
        else:
            return False, "No files could be analyzed"
    
    except Exception as e:
        return False, f"Error analyzing files: {str(e)}"
