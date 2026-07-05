# ========== IMPROVED CONVERSATION-AWARE FUNCTIONS ==========

# Global variables for system components
HelpSystem = None
TaskAutomation = None
ResponseGenerator = None
UserGuidance = None
conversation_context = None

def process_query_with_context(query: str):
    """Process user query with conversation context and intelligent routing"""
    global conversation_context
    
    if not conversation_context:
        return False, "Conversation context not available"
    
    # Track the command
    conversation_context.add_to_command_history(query)
    
    # Check for help requests
    help_response = HelpSystem.get_contextual_help(query) if HelpSystem else None
    if help_response and ("help" in query.lower() or "how" in query.lower()):
        message = help_response
        conversation_context.add_message("assistant", message, "help", True)
        return True, message
    
    # Check for multi-step tasks
    task_name = TaskAutomation.is_multi_step_task(query) if TaskAutomation else None
    if task_name:
        template = TaskAutomation.get_task_template(task_name) if TaskAutomation else None
        if template:
            message = f"Great! I'll help you with: {template['description']}. This should take about {template['estimated_time']}."
            if conversation_context:
                conversation_context.set_current_task(task_name, template['description'])
                conversation_context.add_message("user", query, task_name)
                conversation_context.add_message("assistant", message, task_name, True)
            return True, message
    
    # Detect repeated commands
    if conversation_context.is_repeated_command(query):
        message = "I noticed you just asked something similar. Did you want to try something different?"
        conversation_context.add_message("assistant", message, "hint", True)
        return True, message
    
    return False, "Query not a special case - use normal processing"


def get_intelligent_response(task: str, result: str = "", success: bool = True, error: str = ""):
    """Generate intelligent, context-aware responses"""
    global conversation_context
    
    if not ResponseGenerator:
        return result or "Task completed" if success else f"Error: {error}"
    
    # Generate appropriate response
    if success:
        message, response_type = ResponseGenerator.format_success(task, result)
    else:
        message, response_type = ResponseGenerator.format_error(error)
    
    # Add to conversation context
    if conversation_context:
        conversation_context.add_message("assistant", message, task, success)
    
    # Add helpful suggestion if available
    suggestion = ResponseGenerator.suggest_help(task) if ResponseGenerator else ""
    if suggestion:
        message += f"\n\n💡 {suggestion}"
    
    return message


def guide_task_completion(task: str, current_step: int = 1, total_steps: int = 1):
    """Provide guided instructions for completing a task"""
    global conversation_context
    
    if not ResponseGenerator:
        return f"Step {current_step} of {total_steps}"
    
    message, response_type = ResponseGenerator.guide_user(task, current_step, total_steps)
    
    if conversation_context:
        conversation_context.update_task_progress(current_step)
        conversation_context.add_message("assistant", message, f"{task}_guidance", True)
    
    return message


def get_session_summary():
    """Get a summary of the current session"""
    global conversation_context
    
    if not conversation_context:
        return "No session data available"
    
    summary = conversation_context.get_session_summary()
    
    summary_text = f"""
📊 SESSION SUMMARY
═════════════════════════════════════════════════════════
Duration: {summary['duration']}
Total Messages: {summary['messages']}
Successful Actions: {summary['successful_actions']}
Failed Actions: {summary['failed_actions']}
Total Commands: {summary['total_commands']}
Current Task: {summary['current_task']['name'] if summary['current_task'] else 'None'}
═════════════════════════════════════════════════════════
    """
    
    return summary_text


def get_help(topic: str = None):
    """Get help on various topics"""
    if not HelpSystem:
        return "Help system not available"
    
    if not topic:
        topics = HelpSystem.list_all_topics()
        return f"Available topics: {', '.join(topics)}\n\nAsk me 'help with [topic]' for more information."
    
    info = HelpSystem.get_help_topic(topic)
    if info:
        help_text = f"{info['title']}\n" + "="*50 + "\n"
        help_text += f"{info['description']}\n\n"
        
        if "topics" in info:
            help_text += "Topics:\n"
            for item in info["topics"]:
                help_text += f"• {item}\n"
        
        if "examples" in info:
            help_text += "Examples:\n"
            for item in info["examples"]:
                help_text += f"• {item}\n"
        
        if "tasks" in info:
            help_text += "Tasks:\n"
            for item in info["tasks"]:
                help_text += f"• {item}\n"
        
        return help_text
    
    return f"No help available for topic: {topic}"


def start_guided_workflow(workflow: str):
    """Start a guided workflow for non-technical users"""
    if not UserGuidance:
        return False, "Guided workflows not available"
    
    workflow_info = UserGuidance.start_guided_workflow(workflow)
    if workflow_info:
        message = f"Starting: {workflow_info['title']}\n"
        message += f"Description: {workflow_info['description']}\n"
        message += f"\nLet's begin with step 1..."
        return True, message
    
    return False, f"Workflow '{workflow}' not found"


def confirm_dangerous_action(action: str, details: str = "") -> dict:
    """Request confirmation before performing dangerous actions"""
    global conversation_context
    
    dangerous_actions = [
        "delete", "remove", "uninstall", "format",
        "shutdown", "restart", "clear", "empty"
    ]
    
    is_dangerous = any(action_keyword in action.lower() for action_keyword in dangerous_actions)
    
    if is_dangerous:
        confirmation_message = f"⚠️ CONFIRMATION REQUIRED\n"
        confirmation_message += f"Action: {action}\n"
        if details:
            confirmation_message += f"Details: {details}\n"
        confirmation_message += f"\nAre you sure you want to proceed? (Say 'yes' to confirm or 'no' to cancel)"
        
        return {
            "requires_confirmation": True,
            "message": confirmation_message,
            "action": action,
            "details": details
        }
    
    return {"requires_confirmation": False}


def learn_user_preference(preference: str, value):
    """Learn and remember user preferences"""
    global conversation_context
    
    if conversation_context:
        conversation_context.user_preferences[preference] = value
        return True
    
    return False


def personalize_response(base_response: str, user_preferences: dict = None) -> str:
    """Personalize responses based on user preferences"""
    global conversation_context
    
    if not conversation_context:
        return base_response
    
    preferences = user_preferences or conversation_context.user_preferences or {}
    
    # Apply personalization based on preferences
    personalized = base_response
    
    # Example personalization
    if preferences.get("verbose", False):
        # Add more detail
        personalized += "\n\n[For more details, just ask!]"
    
    if preferences.get("friendly", True):
        # Make more friendly
        personalized = personalized.replace("Error:", "Oops!").replace("Failed:", "Couldn't manage that.")
    
    return personalized


def get_natural_language_options(action: str) -> list:
    """Get various natural language ways to express the same action"""
    
    natural_variations = {
        "open": [
            "open {item}",
            "launch {item}",
            "run {item}",
            "start {item}",
            "show me {item}",
        ],
        "close": [
            "close {item}",
            "close {item}",
            "quit {item}",
            "exit {item}",
            "shut down {item}",
        ],
        "find": [
            "find {item}",
            "search for {item}",
            "look for {item}",
            "where is {item}",
            "locate {item}",
        ],
        "delete": [
            "delete {item}",
            "remove {item}",
            "trash {item}",
            "get rid of {item}",
            "clear {item}",
        ],
        "analyze": [
            "analyze {item}",
            "look at {item}",
            "examine {item}",
            "tell me about {item}",
            "what's in {item}",
        ],
    }
    
    return natural_variations.get(action.lower(), [])


def handle_command_with_confirmation(command: str, description: str = "") -> dict:
    """Handle commands that might need confirmation"""
    
    confirmation = confirm_dangerous_action(command, description)
    
    return {
        "command": command,
        "description": description,
        "requires_confirmation": confirmation["requires_confirmation"],
        "confirmation_message": confirmation.get("message", ""),
    }


# ========== HELPER FUNCTIONS FOR INTEGRATION ==========

def make_intelligent_response(task: str, base_message: str, success: bool = True):
    """Wrap base responses to make them more intelligent"""
    global conversation_context
    
    if conversation_context:
        conversation_context.add_message("assistant", base_message, task, success)
        suggestion = ResponseGenerator.suggest_help(task) if ResponseGenerator else ""
        if suggestion:
            return f"{base_message}\n\n💡 {suggestion}"
    
    return base_message

