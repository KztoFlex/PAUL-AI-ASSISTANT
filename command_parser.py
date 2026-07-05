"""
Command Parser and Batch Processor for PAUL
Handles multiple commands in a single input
"""

import re
from typing import List, Tuple, Dict

class CommandParser:
    """Parse and split multiple commands from user input"""
    
    # Keywords that separate commands
    COMMAND_SEPARATORS = [
        r'\band\b',           # "command and command"
        r'\bthen\b',          # "command then command"
        r'\bnext\b',          # "command next command"
        r'\balso\b',          # "command also command"
        r';\s*',              # "command; command"
        r',\s*(?!in|on|at)',  # "command, command" but not "in, on, at"
    ]
    
    # Keywords that indicate continuation (not a separator)
    CONTINUATION_KEYWORDS = [
        'in', 'on', 'at', 'with', 'from', 'to', 'for'
    ]
    
    @staticmethod
    def split_commands(query: str) -> List[str]:
        """Split a query into multiple commands"""
        
        if not query or len(query.strip()) == 0:
            return []
        
        commands = [query]
        
        # Try each separator pattern
        for separator in CommandParser.COMMAND_SEPARATORS:
            new_commands = []
            for cmd in commands:
                # Split by separator
                parts = re.split(separator, cmd, flags=re.IGNORECASE)
                
                # Clean up each part
                cleaned_parts = [p.strip() for p in parts if p.strip()]
                
                if len(cleaned_parts) > 1:
                    # Successfully split
                    new_commands.extend(cleaned_parts)
                else:
                    # No split occurred, keep original
                    new_commands.append(cmd)
            
            commands = new_commands
        
        # Remove empty commands
        commands = [cmd.strip() for cmd in commands if cmd.strip()]
        
        # Remove duplicates while preserving order
        seen = set()
        unique_commands = []
        for cmd in commands:
            if cmd.lower() not in seen:
                seen.add(cmd.lower())
                unique_commands.append(cmd)
        
        return unique_commands if len(unique_commands) > 1 else [query]
    
    @staticmethod
    def detect_multiple_commands(query: str) -> bool:
        """Check if query contains multiple commands"""
        commands = CommandParser.split_commands(query)
        return len(commands) > 1
    
    @staticmethod
    def get_command_count(query: str) -> int:
        """Get the number of commands in the query"""
        return len(CommandParser.split_commands(query))


class BatchCommandProcessor:
    """Process multiple commands sequentially"""
    
    def __init__(self, process_single_command_func):
        """
        Initialize with a function that processes a single command
        
        Args:
            process_single_command_func: Function that takes a query string and returns (success, message)
        """
        self.process_single_command = process_single_command_func
    
    def process_batch(self, query: str) -> Tuple[bool, List[Dict]]:
        """
        Process multiple commands
        
        Returns:
            (success, results) where results is a list of command results
        """
        
        # Parse commands
        commands = CommandParser.split_commands(query)
        
        if len(commands) == 1:
            # Single command - process normally
            success, message = self.process_single_command(commands[0])
            return success, [{
                "command": commands[0],
                "success": success,
                "message": message,
                "order": 1,
                "total": 1
            }]
        
        # Multiple commands
        results = []
        all_success = True
        
        for i, command in enumerate(commands, 1):
            try:
                success, message = self.process_single_command(command)
                
                results.append({
                    "command": command,
                    "success": success,
                    "message": message,
                    "order": i,
                    "total": len(commands)
                })
                
                if not success:
                    all_success = False
                    
            except Exception as e:
                results.append({
                    "command": command,
                    "success": False,
                    "message": f"Error processing command: {str(e)}",
                    "order": i,
                    "total": len(commands)
                })
                all_success = False
        
        return all_success, results
    
    @staticmethod
    def format_batch_results(results: List[Dict]) -> str:
        """Format batch results for display"""
        
        if len(results) == 1:
            # Single command result
            return results[0]["message"]
        
        # Multiple commands - format with numbering
        formatted_results = []
        
        for result in results:
            order = result["order"]
            total = result["total"]
            command = result["command"]
            message = result["message"]
            success = result["success"]
            
            status = "✓" if success else "✗"
            header = f"{status} Command {order}/{total}: {command}\n"
            formatted_results.append(f"{header}{message}")
        
        return "\n\n".join(formatted_results)
    
    @staticmethod
    def format_batch_results_json(results: List[Dict]) -> Dict:
        """Format batch results as JSON"""
        
        all_success = all(r["success"] for r in results)
        
        # Create summary message
        if len(results) == 1:
            summary = results[0]["message"]
        else:
            successful = sum(1 for r in results if r["success"])
            failed = len(results) - successful
            
            summary = f"Processed {len(results)} commands: {successful} successful"
            if failed > 0:
                summary += f", {failed} failed"
            summary += "\n\n"
            summary += BatchCommandProcessor.format_batch_results(results)
        
        return {
            "action": "ai_response" if all_success else "partial_response",
            "message": summary,
            "commands_processed": len(results),
            "successful_commands": sum(1 for r in results if r["success"]),
            "failed_commands": sum(1 for r in results if not r["success"]),
            "details": results
        }


class SmartCommandHandler:
    """Handle commands with intelligence about context and dependencies"""
    
    # Commands that might depend on previous context
    CONTEXT_DEPENDENT_COMMANDS = [
        'copy', 'move', 'delete', 'rename', 'analyze', 'open'
    ]
    
    # Commands that can modify state (others should be careful after these)
    STATE_MODIFYING_COMMANDS = [
        'delete', 'remove', 'clear', 'empty', 'trash',
        'create', 'make', 'new', 'format', 'shutdown', 'restart'
    ]
    
    @staticmethod
    def check_command_order(commands: List[str]) -> List[Dict]:
        """Check if commands are in a logical order"""
        
        warnings = []
        
        for i, command in enumerate(commands):
            cmd_lower = command.lower()
            
            # Warn if file operation follows another file operation on different file
            if i > 0:
                prev_cmd = commands[i-1].lower()
                
                # Check for potential sequence issues
                if any(state_mod in prev_cmd for state_mod in SmartCommandHandler.STATE_MODIFYING_COMMANDS):
                    if any(dep in cmd_lower for dep in SmartCommandHandler.CONTEXT_DEPENDENT_COMMANDS):
                        warnings.append({
                            "position": i + 1,
                            "warning": "This command might not work as expected after a state-modifying command",
                            "suggestion": "Consider splitting these commands or checking the previous command's result"
                        })
        
        return warnings
    
    @staticmethod
    def suggest_improvements(commands: List[str]) -> List[str]:
        """Suggest improvements to the command sequence"""
        
        suggestions = []
        
        if len(commands) > 5:
            suggestions.append("You're trying to do a lot at once! Consider breaking this into smaller batches for better tracking.")
        
        # Check for potentially conflicting commands
        all_commands_lower = [c.lower() for c in commands]
        
        if any('delete' in c for c in all_commands_lower) and any('undo' in c for c in all_commands_lower):
            suggestions.append("I see both delete and undo commands. Make sure you understand what will be undone.")
        
        return suggestions


def create_multi_command_response(batch_results: Dict) -> Dict:
    """Create a comprehensive response for multi-command execution"""
    
    response = {
        "action": batch_results["action"],
        "message": batch_results["message"],
        "meta": {
            "total_commands": batch_results["commands_processed"],
            "successful": batch_results["successful_commands"],
            "failed": batch_results["failed_commands"],
            "success_rate": f"{(batch_results['successful_commands'] / batch_results['commands_processed'] * 100):.0f}%"
        }
    }
    
    # Add details if there were failures
    if batch_results["failed_commands"] > 0:
        response["failed_commands"] = [
            {
                "command": r["command"],
                "message": r["message"]
            }
            for r in batch_results["details"]
            if not r["success"]
        ]
    
    return response
