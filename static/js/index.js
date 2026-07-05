document.addEventListener("DOMContentLoaded", () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const SpeechSynthesis = window.speechSynthesis;
    
    let continuousRecognition;
    let isActivated = false;  // Activated after saying "PAUL" once
    let isProcessing = false;
    let isSpeaking = false;
    
    // Check if speech synthesis is available
    if (!SpeechSynthesis) {
        console.error("Speech synthesis not supported");
    }
    
    if (SpeechRecognition) {
        // Single continuous recognition for everything
        continuousRecognition = new SpeechRecognition();
        continuousRecognition.continuous = true;
        continuousRecognition.lang = 'en-US';
        continuousRecognition.interimResults = true;
        continuousRecognition.maxAlternatives = 1;
    }
    const actionButton = document.getElementById("action-button");
    const voiceButton = document.getElementById("voice-button");
    const commandInput = document.getElementById("command-input");
    const statusText = document.getElementById("status-text");
    const outputBox = document.getElementById("output-box");
    const wakeWordIndicator = document.getElementById("wake-word-indicator");
    const stopButton = document.getElementById("stop-button");
    const fileInput = document.getElementById("file-input");
    const attachedFilesDiv = document.getElementById("attached-files");
    let attachedFiles = [];
    
    // Text-to-speech function with better voice
    const speak = (text) => {
        return new Promise((resolve) => {
            if (!SpeechSynthesis) {
                resolve();
                return;
            }
            
            // Cancel any ongoing speech
            SpeechSynthesis.cancel();
            
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.rate = 1.0;  // Default speech rate
            utterance.pitch = 1.0;  // Normal pitch
            utterance.volume = 1.0;
            
            // Try to select a male voice for PAUL
            const voices = SpeechSynthesis.getVoices();
            if (voices.length > 0) {
                let selectedVoice = voices[0];
                
                // Priority 1: Find Google male voices (high quality)
                for (let voice of voices) {
                    if ((voice.name.includes('Google') || voice.name.includes('Google US')) && 
                        voice.name.includes('Male')) {
                        selectedVoice = voice;
                        break;
                    }
                }
                
                // Priority 2: Find Microsoft male voices
                if (selectedVoice === voices[0]) {
                    for (let voice of voices) {
                        if (voice.name.includes('Microsoft') && voice.name.includes('Male')) {
                            selectedVoice = voice;
                            break;
                        }
                    }
                }
                
                // Priority 3: Find any English male voice
                if (selectedVoice === voices[0]) {
                    for (let voice of voices) {
                        if (voice.lang.includes('en') && 
                            (voice.name.includes('Male') || voice.name.includes('man'))) {
                            selectedVoice = voice;
                            break;
                        }
                    }
                }
                
                utterance.voice = selectedVoice;
            }
            
            utterance.onstart = () => {
                isSpeaking = true;
                stopButton.style.display = "block";
            };
            
            utterance.onend = () => {
                isSpeaking = false;
                stopButton.style.display = "none";
                resolve();
            };
            
            utterance.onerror = () => {
                isSpeaking = false;
                stopButton.style.display = "none";
                resolve();
            };
            
            isSpeaking = true;
            SpeechSynthesis.speak(utterance);
        });
    };
    
    // Start continuous listening
    const startContinuousListening = () => {
        if (!continuousRecognition) {
            console.error("Speech recognition not supported in this browser");
            outputBox.textContent = "Voice recognition is not supported in your browser. Please use Chrome, Edge, or Safari.";
            return;
        }
        try {
            continuousRecognition.start();
            console.log("Continuous recognition started");
        } catch (e) {
            console.log("Recognition already running");
        }
    };
    
    // File input handler
    fileInput.addEventListener("change", (e) => {
        attachedFiles = Array.from(e.target.files);
        displayAttachedFiles();
    });
    
    const displayAttachedFiles = () => {
        if (attachedFiles.length === 0) {
            attachedFilesDiv.style.display = "none";
            return;
        }
        
        attachedFilesDiv.style.display = "flex";
        attachedFilesDiv.innerHTML = "";
        
        attachedFiles.forEach((file, index) => {
            const fileTag = document.createElement("div");
            fileTag.style.cssText = "background: rgba(255,255,255,0.1); padding: 6px 12px; border-radius: 8px; display: flex; align-items: center; gap: 8px; font-size: 0.85rem;";
            fileTag.innerHTML = `
                <span>📎 ${file.name}</span>
                <span style="cursor: pointer; color: #ff6b6b; font-weight: bold;" onclick="this.parentElement.remove(); attachedFiles.splice(${index}, 1); if(attachedFiles.length === 0) document.getElementById('attached-files').style.display = 'none';">×</span>
            `;
            attachedFilesDiv.appendChild(fileTag);
        });
    };
    
    // Process command
    const processCommand = async (query) => {
        if (!query && attachedFiles.length === 0) {
            outputBox.textContent = "Please type a command or attach files.";
            return;
        }
        
        isProcessing = true;
        statusText.textContent = "Processing...";
        statusText.style.display = "block";
        outputBox.textContent = "";
        
        try {
            let response;
            
            if (attachedFiles.length > 0) {
                const formData = new FormData();
                formData.append("query", query || "Analyze these files");
                formData.append("agent_type", document.getElementById('agent-selector').value);
                attachedFiles.forEach(file => formData.append("files", file));
                
                response = await fetch("/process_command", {
                    method: "POST",
                    body: formData,
                });
                
                attachedFiles = [];
                fileInput.value = "";
                attachedFilesDiv.style.display = "none";
            } else {
                response = await fetch("/process_command", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({ 
                        query: query,
                        agent_type: document.getElementById('agent-selector').value 
                    }),
                });
            }
            
            if (!response.ok) {
                throw new Error("Server responded with an error");
            }
            
            const data = await response.json();
            
            if (data.action === "open_url") {
                window.open(data.url, "_blank");
                outputBox.textContent = data.message;
                await speak(data.message);
            } else if (data.action === "ai_response") {
                const responseDiv = document.createElement('div');
                responseDiv.className = 'response';
                const answerDiv = document.createElement('div');
                answerDiv.className = 'answer';
                answerDiv.innerHTML = formatAIResponse(data.message);
                responseDiv.appendChild(answerDiv);
                outputBox.innerHTML = '';
                outputBox.appendChild(responseDiv);
                await speak(data.message);
            } else {
                outputBox.textContent = data.message;
                await speak(data.message);
            }
        } catch (error) {
            console.error("Error:", error);
            const errorMsg = "An error occurred. Check the console.";
            outputBox.textContent = errorMsg;
            await speak(errorMsg);
        } finally {
            statusText.style.display = "none";
            isProcessing = false;
            commandInput.value = '';
        }
    };
    
    function escapeHtml(unsafe) {
        return unsafe
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
    
    function formatAIResponse(text) {
        if (!text) return "";
        
        // Extract code blocks first
        const codeBlockRegex = /```(\w+)?\n([\s\S]*?)```/g;
        let parts = [];
        let lastIndex = 0;
        let match;
        
        while ((match = codeBlockRegex.exec(text)) !== null) {
            // Add text before code block
            if (match.index > lastIndex) {
                parts.push({ type: 'text', content: text.substring(lastIndex, match.index) });
            }
            // Add code block
            parts.push({ type: 'code', language: match[1] || 'text', content: match[2] });
            lastIndex = match.index + match[0].length;
        }
        
        // Add remaining text
        if (lastIndex < text.length) {
            parts.push({ type: 'text', content: text.substring(lastIndex) });
        }
        
        // If no code blocks found, treat entire text as text
        if (parts.length === 0) {
            parts.push({ type: 'text', content: text });
        }
        
        // Format each part
        let html = '';
        for (let part of parts) {
            if (part.type === 'code') {
                // Format code block with syntax highlighting
                const escapedCode = escapeHtml(part.content.trim());
                html += `<div style="background: #1e1e1e; border: 1px solid #333; border-radius: 8px; padding: 16px; margin: 12px 0; overflow-x: auto;">`;
                html += `<div style="color: #888; font-size: 0.85rem; margin-bottom: 8px; font-family: monospace;">${part.language}</div>`;
                html += `<pre style="margin: 0; color: #4ec9b0; font-family: 'Consolas', 'Monaco', monospace; font-size: 0.9rem; line-height: 1.5;"><code>${escapedCode}</code></pre>`;
                html += `</div>`;
            } else {
                // Format regular text
                const escaped = escapeHtml(part.content);
                const lines = escaped.split(/\r?\n/);
                let inList = false;
                
                for (let i = 0; i < lines.length; i++) {
                    const line = lines[i].trim();
                    if (line.startsWith('- ') || line.startsWith('* ')) {
                        if (!inList) { 
                            html += '<ul style="list-style-type: none; padding-left: 0;">'; 
                            inList = true; 
                        }
                        html += '<li style="margin-bottom: 8px; padding-left: 20px; position: relative;">' +
                               '<span style="position: absolute; left: 0; color: rgba(255,255,255,0.6);">•</span>' + 
                               line.substring(2).trim() + '</li>';
                    } else {
                        if (inList) { html += '</ul>'; inList = false; }
                        if (line === '') {
                            html += '<div style="height: 0.5em;"></div>';
                        } else {
                            let formatted = line
                                .replace(/\*\*(.*?)\*\*/g, '<strong style="color: rgba(255,255,255,0.95)">$1</strong>')
                                .replace(/\*(.*?)\*/g, '<em style="color: rgba(255,255,255,0.85)">$1</em>');
                            html += '<div style="margin-bottom: 0.5em; color: rgba(255,255,255,0.9);">' + 
                                   formatted + '</div>';
                        }
                    }
                }
                if (inList) html += '</ul>';
            }
        }
        
        return html;
    }
    
    // Continuous recognition event handler
    if (continuousRecognition) {
        continuousRecognition.onresult = (event) => {
            let transcript = '';
            let isFinal = false;
            
            for (let i = event.resultIndex; i < event.results.length; i++) {
                transcript += event.results[i][0].transcript;
                if (event.results[i].isFinal) {
                    isFinal = true;
                }
            }
            
            transcript = transcript.trim();
            const transcriptLower = transcript.toLowerCase();
            
            // Show interim results
            if (!isFinal) {
                commandInput.value = transcript + '...';
                return;
            }
            
            console.log("Heard:", transcript);
            
            // Check for wake word to activate
            if (!isActivated && transcriptLower.includes('paul')) {
                isActivated = true;
                wakeWordIndicator.textContent = "✓ Activated - Listening continuously...";
                wakeWordIndicator.classList.add("active");
                console.log("PAUL activated - continuous mode enabled");
                
                // Extract command from the same sentence (remove "paul" and process the rest)
                let command = transcript.replace(/\bpaul\b/gi, '').trim();
                
                if (command.length > 3) {
                    // There's a command in the same sentence
                    console.log("Processing activation command:", command);
                    commandInput.value = command;
                    processCommand(command);
                } else {
                    // Just activation, no command
                    outputBox.innerHTML = "<div style='color: #51cf66; font-size: 1.2em;'>✓ Activated! Listening continuously...</div>";
                    commandInput.value = '';
                }
                return;
            }
            
            // Process commands only if activated
            if (isActivated && transcript.length > 0 && !isProcessing) {
                commandInput.value = transcript;
                console.log("Processing command:", transcript);
                processCommand(transcript);
            }
        };
        continuousRecognition.onerror = (event) => {
            console.error("Recognition error:", event.error);
            if (event.error === 'no-speech') {
                // Ignore no-speech errors in continuous mode
                return;
            }
            if (event.error === 'aborted') {
                return;
            }
        };
        continuousRecognition.onend = () => {
            console.log("Recognition ended, restarting...");
            // Auto-restart continuous recognition
            setTimeout(() => {
                try {
                    continuousRecognition.start();
                } catch (e) {
                    console.log("Could not restart recognition");
                }
            }, 500);
        };
    }
    
    // Button click handlers
    actionButton.addEventListener("click", () => {
        if (!isProcessing) {
            processCommand(commandInput.value);
        }
    });
    
    // Stop button handler
    stopButton.addEventListener("click", () => {
        if (isSpeaking) {
            SpeechSynthesis.cancel();
            isSpeaking = false;
            stopButton.style.display = "none";
            outputBox.textContent = "Speech stopped by user.";
        }
    });
    
    // Handle input focus - pause recognition while typing
    commandInput.addEventListener("focus", () => {
        wakeWordIndicator.textContent = "Typing mode - Voice paused";
        wakeWordIndicator.classList.remove("active");
    });
    
    commandInput.addEventListener("blur", () => {
        if (isActivated) {
            wakeWordIndicator.textContent = "✓ Activated - Listening continuously...";
            wakeWordIndicator.classList.add("active");
        } else {
            wakeWordIndicator.textContent = 'Say "PAUL" to activate';
        }
    });
    
    commandInput.addEventListener("keypress", (event) => {
        if (event.key === "Enter" && !isProcessing) {
            processCommand(commandInput.value);
        }
    });
    
    // Voice button - manual trigger for command input
    if (voiceButton) {
        voiceButton.style.display = "none";  // Hide the voice button since always listening
    }
    
    // Check browser support and start continuous listening on page load
    if (!SpeechRecognition) {
        outputBox.innerHTML = '<div style="color: #ff6b6b; padding: 20px; text-align: center;">' +
            '<strong>⚠️ Voice Recognition Not Supported</strong><br><br>' +
            'Your browser does not support voice recognition.<br>' +
            'Please use:<br>' +
            '• Google Chrome<br>' +
            '• Microsoft Edge<br>' +
            '• Safari (on macOS/iOS)<br><br>' +
            'You can still type commands in the text box below.' +
            '</div>';
        wakeWordIndicator.textContent = "Voice not supported - Type commands";
        wakeWordIndicator.style.display = "block";
        wakeWordIndicator.style.borderColor = "#ff6b6b";
        wakeWordIndicator.style.background = "rgba(255, 107, 107, 0.1)";
        wakeWordIndicator.style.color = "#ff6b6b";
    } else {
        setTimeout(() => {
            startContinuousListening();
            wakeWordIndicator.style.display = "block";
            wakeWordIndicator.textContent = 'Say "PAUL" to activate';
            outputBox.innerHTML = '<div style="color: #88ccff;">🎤 Voice recognition ready!<br><br>Say <strong>"PAUL"</strong> once to activate, then speak commands continuously.</div>';
            console.log("PAUL voice assistant initialized - waiting for activation");
        }, 500);
    }
    
    // Stop listening when page is about to unload
    window.addEventListener("beforeunload", () => {
        if (continuousRecognition) {
            try {
                continuousRecognition.stop();
            } catch (e) {}
        }
    });
});
