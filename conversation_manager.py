"""
Conversation Manager for PAUL
Handles conversation memory, context, and user guidance
"""

from datetime import datetime, timedelta
import json
from typing import Dict, List, Optional, Tuple

class ConversationContext:
    """Manages conversation history and context"""
    
    def __init__(self, max_history: int = 50):
        self.history: List[Dict] = []
        self.max_history = max_history
        self.session_start = datetime.now()
        self.user_preferences = {}
        self.current_task = None
        self.previous_commands = []
        self.error_count = 0
        self.success_count = 0
        
    def add_message(self, role: str, content: str, action: str = None, success: bool = True):
        """Add a message to conversation history"""
        message = {
            "timestamp": datetime.now().isoformat(),
            "role": role,  # "user" or "assistant"
            "content": content,
            "action": action,
            "success": success
        }
        self.history.append(message)
        
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history:]
        
        if success:
            self.success_count += 1
        else:
            self.error_count += 1
    
    def get_context(self, last_n: int = 10) -> str:
        """Get recent conversation context for AI understanding"""
        recent = self.history[-last_n:] if self.history else []
        context = "Recent conversation:\n"
        for msg in recent:
            context += f"- {msg['role']}: {msg['content']}\n"
        return context
    
    def set_current_task(self, task: str, description: str = ""):
        """Track what the user is currently doing"""
        self.current_task = {
            "name": task,
            "description": description,
            "started_at": datetime.now(),
            "steps_completed": 0
        }
    
    def update_task_progress(self, steps_completed: int):
        """Update progress on current task"""
        if self.current_task:
            self.current_task["steps_completed"] = steps_completed
    
    def clear_task(self):
        """Clear current task when done"""
        self.current_task = None
    
    def add_to_command_history(self, command: str):
        """Track recent commands for pattern recognition"""
        self.previous_commands.append({
            "command": command,
            "timestamp": datetime.now()
        })
        
        # Keep last 20 commands
        if len(self.previous_commands) > 20:
            self.previous_commands = self.previous_commands[-20:]
    
    def get_session_duration(self) -> str:
        """Get how long the session has been running"""
        duration = datetime.now() - self.session_start
        minutes = duration.total_seconds() / 60
        if minutes < 1:
            return "just started"
        elif minutes < 60:
            return f"{int(minutes)} minutes"
        else:
            hours = int(minutes / 60)
            mins = int(minutes % 60)
            return f"{hours} hour{'s' if hours > 1 else ''} and {mins} minutes"
    
    def is_repeated_command(self, command: str, within_minutes: int = 5) -> bool:
        """Check if user repeated a similar command recently"""
        now = datetime.now()
        recent_time = now - timedelta(minutes=within_minutes)
        
        for cmd in self.previous_commands:
            if cmd["timestamp"] > recent_time:
                # Simple similarity check
                if command.lower() in cmd["command"].lower() or cmd["command"].lower() in command.lower():
                    return True
        return False
    
    def get_session_summary(self) -> Dict:
        """Get a summary of the session"""
        return {
            "duration": self.get_session_duration(),
            "messages": len(self.history),
            "successful_actions": self.success_count,
            "failed_actions": self.error_count,
            "current_task": self.current_task,
            "total_commands": len(self.previous_commands)
        }


class ResponseGenerator:
    """Generates natural, helpful responses for users"""
    
    @staticmethod
    def format_success(task: str, result: str = "", suggestion: str = "") -> Tuple[str, str]:
        """Generate friendly success message"""
        friendly_messages = {
            "execute": "Great! I've completed that for you.",
            "open": "Perfect! I've opened that for you.",
            "find": "Got it! I found what you're looking for.",
            "analyze": "I've analyzed that. Here's what I found:",
            "create": "Done! I've created that successfully.",
            "delete": "Removed it for you.",
            "search": "Here's what I found:",
        }
        
        base_message = friendly_messages.get(task, "Done!")
        if result:
            message = f"{base_message} {result}"
        else:
            message = base_message
        
        if suggestion:
            message += f" {suggestion}"
        
        return message, "success"
    
    @staticmethod
    def format_error(error: str, recovery: str = "") -> Tuple[str, str]:
        """Generate helpful error message with recovery options"""
        
        error_mappings = {
            "file not found": "I couldn't find that file. Would you like me to search for it?",
            "permission denied": "I don't have permission to access that. You might need to check the permissions.",
            "quota exceeded": "I've reached my API limits. Let's try again in a moment.",
            "connection error": "I'm having trouble connecting. Let me check your internet connection.",
            "invalid input": "That didn't quite work. Could you give me a bit more detail?",
            "timeout": "That's taking longer than usual. Would you like me to try something simpler?",
        }
        
        # Find matching error pattern
        message = None
        for pattern, response in error_mappings.items():
            if pattern in error.lower():
                message = response
                break
        
        if not message:
            message = f"I ran into an issue: {error[:50]}..."
        
        if recovery:
            message += f" {recovery}"
        
        return message, "error"
    
    @staticmethod
    def guide_user(task: str, step: int = 1, total_steps: int = 1) -> Tuple[str, str]:
        """Generate guided instructions for multi-step tasks"""
        
        progress = f"Step {step} of {total_steps}."
        
        guidance = {
            "file_management": {
                1: "I'll help you manage your files. What would you like to do - copy, move, or delete?",
                2: "Which file should I work with?",
                3: "Where should I put it?",
            },
            "document_analysis": {
                1: "I can help you understand documents. Do you want me to analyze a file or take a screenshot?",
                2: "I'm analyzing that for you...",
                3: "Here's what I found.",
            },
            "system_check": {
                1: "Let me check your system status for you.",
                2: "I'm gathering system information...",
                3: "Here's the current status of your system.",
            },
        }
        
        if task in guidance and step in guidance[task]:
            message = f"{progress} {guidance[task][step]}"
        else:
            message = f"{progress} Working on that..."
        
        return message, "guide"
    
    @staticmethod
    def suggest_help(task: str) -> str:
        """Suggest related features or help"""
        
        suggestions = {
            "file": "Did you know? I can also search for files, create folders, and analyze documents.",
            "system": "I can monitor your system, show you disk space, battery status, and more.",
            "web": "I can open websites, search the web, and even play videos for you.",
            "vision": "I can see your screen and tell you what's on it - useful for troubleshooting!",
            "code": "I can help with programming tasks, explain code, and debug issues.",
        }
        
        for keyword, suggestion in suggestions.items():
            if keyword in task.lower():
                return suggestion
        
        return "Need help? Just ask me anything!"


class TaskAutomation:
    """Handles multi-step task automation and workflows"""
    
    TASK_TEMPLATES = {
        "organize_desktop": {
            "description": "Organize all items on your desktop",
            "steps": [
                "Scan desktop for files",
                "Create organized folders",
                "Move files to appropriate folders",
                "Create shortcuts for frequently used items",
            ],
            "estimated_time": "5 minutes",
            "difficulty": "Easy"
        },
        "system_cleanup": {
            "description": "Clean up your system",
            "steps": [
                "Check disk space",
                "Empty recycle bin",
                "Find large files",
                "Suggest cleanup options",
            ],
            "estimated_time": "10 minutes",
            "difficulty": "Medium"
        },
        "file_backup": {
            "description": "Back up important documents",
            "steps": [
                "Identify important documents",
                "Create backup folder",
                "Copy documents to backup",
                "Verify backup completion",
            ],
            "estimated_time": "15 minutes",
            "difficulty": "Easy"
        },
        "research_task": {
            "description": "Research a topic and summarize findings",
            "steps": [
                "Clarify research topic",
                "Search for information",
                "Analyze results",
                "Provide summary",
            ],
            "estimated_time": "10 minutes",
            "difficulty": "Medium"
        },
        "document_review": {
            "description": "Review and analyze documents",
            "steps": [
                "Load document",
                "Extract key information",
                "Check for errors",
                "Provide analysis",
            ],
            "estimated_time": "5 minutes",
            "difficulty": "Easy"
        },
    }
    
    @staticmethod
    def is_multi_step_task(query: str) -> Optional[str]:
        """Detect if query matches a known multi-step task"""
        query_lower = query.lower()
        
        for task_name, task_info in TaskAutomation.TASK_TEMPLATES.items():
            if task_name.replace("_", " ") in query_lower or task_info["description"].lower() in query_lower:
                return task_name
        
        return None
    
    @staticmethod
    def get_task_template(task_name: str) -> Optional[Dict]:
        """Get template for a specific task"""
        return TaskAutomation.TASK_TEMPLATES.get(task_name)
    
    @staticmethod
    def generate_workflow(task_name: str) -> List[str]:
        """Generate step-by-step workflow"""
        template = TaskAutomation.get_task_template(task_name)
        if template:
            return template["steps"]
        return []


class HelpSystem:
    """Provides contextual help and guidance"""
    
    HELP_TOPICS = {
        "getting_started": {
            "title": "Getting Started with PAUL",
            "description": "Basic information about how to use PAUL",
            "topics": [
                "PAUL is your voice-controlled desktop assistant",
                "Just tell me what you want to do - no need for technical jargon",
                "I can help with files, documents, web browsing, and analyzing what's on your screen",
                "Start with simple commands and I'll guide you from there",
            ]
        },
        "voice_commands": {
            "title": "Voice Commands",
            "description": "Common ways to talk to PAUL",
            "examples": [
                "Take a screenshot",
                "What's on my screen?",
                "Open Google Chrome",
                "Find my tax documents",
                "Analyze this PDF",
                "Search for how to use Excel",
                "What's my battery level?",
                "Open file manager",
                "Play music on Spotify",
            ]
        },
        "common_tasks": {
            "title": "Common Tasks",
            "description": "Things you can ask PAUL to do",
            "tasks": [
                "Manage files (copy, move, organize)",
                "Analyze documents and images",
                "Answer questions and research topics",
                "Check system status",
                "Open applications and websites",
                "Provide code assistance",
            ]
        },
        "troubleshooting": {
            "title": "Troubleshooting",
            "description": "Solutions to common problems",
            "issues": [
                "Not hearing responses? Check volume levels",
                "Commands not working? Try simpler phrasing",
                "Application not found? Use 'run' to launch it",
                "Can't analyze document? Ensure it's a supported format",
            ]
        },
    }
    
    @staticmethod
    def get_help_topic(topic: str) -> Optional[Dict]:
        """Get help information for a topic"""
        return HelpSystem.HELP_TOPICS.get(topic)
    
    @staticmethod
    def list_all_topics() -> List[str]:
        """List all available help topics"""
        return list(HelpSystem.HELP_TOPICS.keys())
    
    @staticmethod
    def get_contextual_help(query: str) -> Optional[str]:
        """Provide help based on user query"""
        query_lower = query.lower()
        
        help_triggers = {
            "help": "getting_started",
            "how": "voice_commands",
            "can you": "common_tasks",
            "what can": "common_tasks",
            "not working": "troubleshooting",
            "error": "troubleshooting",
        }
        
        for trigger, topic in help_triggers.items():
            if trigger in query_lower:
                info = HelpSystem.get_help_topic(topic)
                if info:
                    return info["description"]
        
        return None


class UserGuidance:
    """Provides step-by-step guidance for non-technical users"""
    
    GUIDED_WORKFLOWS = {
        "first_time_setup": {
            "title": "Setting Up PAUL",
            "description": "Get started with PAUL in 5 minutes",
            "steps": [
                {
                    "number": 1,
                    "action": "Test voice",
                    "instructions": "Say 'Hello PAUL' to test if I can hear you",
                    "confirmation": "Great! I can hear you clearly"
                },
                {
                    "number": 2,
                    "action": "Test vision",
                    "instructions": "Say 'Analyze screen' to see if I can see your desktop",
                    "confirmation": "Perfect! I can see your screen"
                },
                {
                    "number": 3,
                    "action": "Try file operations",
                    "instructions": "Say 'Find my documents' to search for files",
                    "confirmation": "Found your files successfully"
                },
            ]
        },
        "manage_files": {
            "title": "Organizing Your Files",
            "description": "Learn how to organize your files with PAUL",
            "steps": [
                {"number": 1, "action": "See Desktop", "instructions": "Say 'What's on my desktop?'"},
                {"number": 2, "action": "Create Folder", "instructions": "Say 'Create folder named Documents'"},
                {"number": 3, "action": "Move Files", "instructions": "Say 'Move all PDFs to Documents'"},
                {"number": 4, "action": "Check Progress", "instructions": "Say 'Show me the Documents folder'"},
            ]
        },
    }
    
    @staticmethod
    def start_guided_workflow(workflow_name: str) -> Dict:
        """Start a guided workflow"""
        return UserGuidance.GUIDED_WORKFLOWS.get(workflow_name, {})
    
    @staticmethod
    def get_step(workflow_name: str, step_number: int) -> Optional[Dict]:
        """Get a specific step in a workflow"""
        workflow = UserGuidance.GUIDED_WORKFLOWS.get(workflow_name)
        if workflow:
            for step in workflow.get("steps", []):
                if step["number"] == step_number:
                    return step
        return None
