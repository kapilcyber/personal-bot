import pyttsx3
import speech_recognition as sr
import eel
import time
import os
import json
import re
import threading
import queue

# Single dedicated TTS thread + queue so voice works reliably on Windows (SAPI5/COM)
_tts_queue = queue.Queue()
_tts_thread = None
_tts_started = threading.Event()


def _tts_worker():
    """Single thread that owns the pyttsx3 engine - ensures voice works every time on Windows."""
    global _tts_thread
    engine = None
    try:
        engine = pyttsx3.init('sapi5')
        voices = engine.getProperty('voices')
        if voices:
            engine.setProperty('voice', voices[0].id)
        engine.setProperty('rate', 174)
    except Exception as e:
        print(f"[TTS] Engine init error: {e}")
    _tts_started.set()

    while True:
        try:
            text_to_speak = _tts_queue.get()
            if text_to_speak is None:
                break
            text_to_speak = str(text_to_speak).strip()
            if not text_to_speak:
                continue
            try:
                if hasattr(eel, 'DisplayMessage'):
                    eel.DisplayMessage(text_to_speak)
            except Exception:
                pass
            try:
                if hasattr(eel, 'receiverText'):
                    eel.receiverText(text_to_speak)
            except Exception:
                pass
            if engine:
                try:
                    engine.say(text_to_speak)
                    engine.runAndWait()
                except RuntimeError as e:
                    if "run loop already started" in str(e):
                        try:
                            e2 = pyttsx3.init('sapi5')
                            voices = e2.getProperty('voices')
                            if voices:
                                e2.setProperty('voice', voices[0].id)
                            e2.setProperty('rate', 174)
                            e2.say(text_to_speak)
                            e2.runAndWait()
                        except Exception as e2:
                            print(f"[TTS] Fallback error: {e2}")
                    else:
                        print(f"[TTS] Error: {e}")
                except Exception as e:
                    print(f"[TTS] Error: {e}")
        except Exception as e:
            print(f"[TTS] Worker error: {e}")


def _ensure_tts_thread():
    global _tts_thread
    if _tts_thread is None or not _tts_thread.is_alive():
        _tts_started.clear()
        _tts_thread = threading.Thread(target=_tts_worker, daemon=True, name="TTSThread")
        _tts_thread.start()
        _tts_started.wait(timeout=5)


def speak(text):
    """Queue text for voice and UI - single TTS thread speaks so voice responds properly every time."""
    if text is None:
        return
    text = str(text).strip()
    if not text:
        return
    _ensure_tts_thread()
    try:
        _tts_queue.put_nowait(text)
    except Exception as e:
        print(f"[TTS] Queue error: {e}")
        try:
            if hasattr(eel, 'DisplayMessage'):
                eel.DisplayMessage(text)
            if hasattr(eel, 'receiverText'):
                eel.receiverText(text)
        except Exception:
            pass


def takecommand():

    r = sr.Recognizer()

    with sr.Microphone() as source:
        # Only show listening message occasionally to reduce UI updates
        try:
            if hasattr(eel, 'DisplayMessage'):
                eel.DisplayMessage('listening....')
        except:
            pass
        # Set pause_threshold and non_speaking_duration correctly
        # pause_threshold must be >= non_speaking_duration
        r.non_speaking_duration = 0.3  # Set this first
        r.pause_threshold = 0.5  # Must be >= non_speaking_duration
        # Adjust ambient noise only once, not every time (faster)
        r.energy_threshold = 300  # Set a reasonable default
        r.dynamic_energy_threshold = True
        
        # Shorter timeout for more responsive listening
        audio = r.listen(source, timeout=3, phrase_time_limit=4)  # Reduced timeouts

    try:
        try:
            if hasattr(eel, 'DisplayMessage'):
                eel.DisplayMessage('recognizing....')
        except:
            pass
        query = r.recognize_google(audio, language='en-in')
        print(f"user said: {query}")
        try:
            if hasattr(eel, 'DisplayMessage'):
                eel.DisplayMessage(query)
            if hasattr(eel, 'senderText'):
                eel.senderText(query)  # Show what was heard immediately
        except:
            pass
       
    except sr.WaitTimeoutError:
        # No speech detected within timeout - this is normal in continuous mode
        # Restore UI when timeout occurs
        try:
            if hasattr(eel, 'ShowHood'):
                eel.ShowHood()
        except:
            pass
        return ""
    except sr.UnknownValueError:
        # Could not understand audio - this is normal, don't print every time
        # Restore UI when recognition fails
        try:
            if hasattr(eel, 'ShowHood'):
                eel.ShowHood()
        except:
            pass
        return ""
    except Exception as e:
        # Only print actual errors, not normal recognition issues
        if "timeout" not in str(e).lower() and "unknown" not in str(e).lower():
            print(f"Error in takecommand: {e}")
        # Restore UI on error
        try:
            if hasattr(eel, 'ShowHood'):
                eel.ShowHood()
        except:
            pass
        return ""
    
    return query.lower() if query else ""


# Hotword and greeting-activated listening mode
HOTWORD_ACTIVE = False
GREETING_LISTEN_ACTIVE = False
_listening_active = False
_listening_lock = threading.Lock()
_greeting_listen_thread = None

# Greeting words that activate listening
GREETING_WORDS = ['hi', 'hello', 'hey', 'hai', 'hii', 'hellow', 'helo', 'hallo']

def activate_listening(source="unknown"):
    """Activate continuous listening mode when hotword or greeting is detected - process commands continuously"""
    global _listening_active
    
    with _listening_lock:
        if _listening_active:
            # Already listening, skip
            return
        _listening_active = True
    
    try:
        print(f"[Listening] Continuous listening activated from {source}...")
        try:
            speak("Yes, I'm listening")
        except Exception as e:
            print(f"[Listening] Error speaking activation message: {e}")
        
        # Exit phrases that stop continuous listening
        exit_phrases = ['stop', 'goodbye', 'bye', 'exit', 'quit', 'deactivate', 'sleep', 'rest']
        consecutive_timeouts = 0
        max_timeouts = 5  # Exit after 5 consecutive timeouts (about 15 seconds of silence)
        
        # Continuous listening loop
        while _listening_active:
            try:
                # Listen for command
                query = takecommand()
                
                if query and len(query.strip()) > 0:
                    query_lower = query.lower().strip()
                    print(f"[Listening] Command received: {query}")
                    
                    # Check for exit phrases
                    if any(phrase in query_lower for phrase in exit_phrases):
                        print("[Listening] Exit phrase detected, stopping continuous listening")
                        try:
                            speak("Goodbye! I'll be here when you need me.")
                        except Exception as e:
                            print(f"[Listening] Error speaking exit message: {e}")
                        break
                    
                    # Reset timeout counter on successful command
                    consecutive_timeouts = 0
                    
                    # Process command directly (no queue)
                    print(f"[Listening] Processing command in allCommands: '{query}'")
                    try:
                        allCommands(query)
                        print(f"[Listening] ✓ Command processed successfully: '{query}'")
                    except Exception as e:
                        print(f"[Listening] ✗ Error processing command '{query}': {e}")
                        import traceback
                        traceback.print_exc()
                        try:
                            speak("Sorry, I encountered an error processing that command")
                        except Exception as e2:
                            print(f"[Listening] Error speaking error message: {e2}")
                else:
                    # No command detected - increment timeout counter
                    consecutive_timeouts += 1
                    if consecutive_timeouts >= max_timeouts:
                        print("No commands for a while, returning to detection mode")
                        try:
                            speak("I'm going back to listening mode. Say hi or hello when you need me.")
                        except:
                            pass
                        break
                    
            except sr.WaitTimeoutError:
                # No speech detected - this is normal, continue listening
                consecutive_timeouts += 1
                if consecutive_timeouts >= max_timeouts:
                    print("No speech detected for a while, returning to detection mode")
                    try:
                        speak("I'm going back to listening mode. Say hi or hello when you need me.")
                    except:
                        pass
                    break
                continue
            except sr.UnknownValueError:
                # Could not understand audio - continue listening
                print("Could not understand audio, continuing to listen...")
                continue
            except KeyboardInterrupt:
                print("Listening interrupted by user")
                break
            except Exception as e:
                print(f"Error in listening: {e}")
                import traceback
                traceback.print_exc()
                # Continue listening even on error
                time.sleep(0.5)
                continue
                
    finally:
        with _listening_lock:
            _listening_active = False
        print("[Listening] Continuous listening deactivated, returning to detection mode")


def continuous_greeting_listen():
    """Continuously listen for greetings like 'hi', 'hello' to activate listening"""
    global GREETING_LISTEN_ACTIVE, _listening_active
    
    print("[Greeting Detection] Started - Listening for 'hi', 'hello', 'hey'...")
    consecutive_errors = 0
    max_consecutive_errors = 10
    
    while GREETING_LISTEN_ACTIVE:
        # Skip if already listening (to avoid conflicts)
        if _listening_active:
            time.sleep(0.5)
            continue
            
        try:
            # Quick listen for greetings or direct commands
            query = takecommand()
            
            if query and len(query.strip()) > 0:
                query_lower = query.lower().strip()
                print(f"[Greeting Detection] Heard: {query}")
                
                # Check if it's a greeting
                is_greeting = any(greeting in query_lower for greeting in GREETING_WORDS)
                
                if is_greeting:
                    print(f"[Greeting Detection] ✓ Greeting detected: {query}")
                    consecutive_errors = 0  # Reset error counter
                    # Activate continuous listening
                    activate_listening(source="greeting")
                else:
                    # Not a greeting, but might be a direct command
                    # Check if it looks like a command (has action words)
                    command_keywords = ['open', 'play', 'search', 'find', 'show', 'tell', 'what', 'when', 'where', 'how', 'why', 'send', 'call', 'print', 'create', 'schedule']
                    might_be_command = any(keyword in query_lower for keyword in command_keywords)
                    
                    if might_be_command and not _listening_active:
                        print(f"[Greeting Detection] ✓ Direct command detected: {query}")
                        consecutive_errors = 0
                        # Process directly
                        print(f"[Greeting Detection] Processing command in allCommands: '{query}'")
                        try:
                            allCommands(query)
                            print(f"[Greeting Detection] ✓ Command processed successfully: '{query}'")
                        except Exception as e:
                            print(f"[Greeting Detection] ✗ Error processing direct command '{query}': {e}")
                            import traceback
                            traceback.print_exc()
                    # If not greeting and not command, ignore and continue listening
            else:
                consecutive_errors = 0  # No error, just no speech
                
        except sr.WaitTimeoutError:
            # No speech detected - this is normal, continue listening
            consecutive_errors = 0
            continue
        except sr.UnknownValueError:
            # Could not understand audio - continue listening
            consecutive_errors += 1
            if consecutive_errors >= max_consecutive_errors:
                print("[Greeting Detection] ⚠ Too many consecutive errors, waiting before retrying...")
                time.sleep(2)
                consecutive_errors = 0
            continue
        except KeyboardInterrupt:
            print("[Greeting Detection] Interrupted by user")
            break
        except Exception as e:
            consecutive_errors += 1
            print(f"[Greeting Detection] ✗ Error: {e}")
            import traceback
            traceback.print_exc()
            
            if consecutive_errors >= max_consecutive_errors:
                print(f"[Greeting Detection] ⚠ Too many consecutive errors ({consecutive_errors}), waiting 2 seconds before retrying...")
                time.sleep(2)
                consecutive_errors = 0
            else:
                time.sleep(0.1)
    
    print("[Greeting Detection] Stopped")

@eel.expose
def toggleContinuousMode():
    """Toggle greeting listening mode on/off"""
    global GREETING_LISTEN_ACTIVE, _greeting_listen_thread
    GREETING_LISTEN_ACTIVE = not GREETING_LISTEN_ACTIVE
    
    if GREETING_LISTEN_ACTIVE:
        # Start greeting listening thread
        if _greeting_listen_thread is None or not _greeting_listen_thread.is_alive():
            _greeting_listen_thread = threading.Thread(target=continuous_greeting_listen, daemon=True, name="GreetingListenThread")
            _greeting_listen_thread.start()
        try:
            speak("Voice listening activated. Say hi, hello, or just speak your command.")
        except:
            pass
    else:
        try:
            speak("Voice listening deactivated.")
        except:
            pass
    return GREETING_LISTEN_ACTIVE

@eel.expose
def startContinuousMode(skip_initial_speak=False):
    """Start greeting listening mode - listens for 'hi', 'hello', or direct commands.
    skip_initial_speak: if True, do not speak the 'I'm listening...' line (e.g. right after init greeting)."""
    global GREETING_LISTEN_ACTIVE, _greeting_listen_thread, HOTWORD_ACTIVE

    HOTWORD_ACTIVE = True  # Keep hotword active
    GREETING_LISTEN_ACTIVE = True

    # Start greeting listening thread if not already running
    if _greeting_listen_thread is None or not _greeting_listen_thread.is_alive():
        _greeting_listen_thread = threading.Thread(target=continuous_greeting_listen, daemon=True, name="GreetingListenThread")
        _greeting_listen_thread.start()

    print("Voice listening mode active - Say 'hi', 'hello', or just speak your command")
    print("Hotword detection also active - Say 'Jarvis' or 'Alexa' to activate")
    if not skip_initial_speak:
        try:
            speak("I'm listening. Say hi, hello, or just speak your command. You can also say Jarvis or Alexa.")
        except Exception:
            pass

@eel.expose
def allCommands(message=1):
    """Process commands - runs in background thread to avoid blocking UI"""
    # Run command processing in a separate thread to avoid blocking the UI
    def process_command():
        try:
            if message == 1:
                query = takecommand()
                print(f"[allCommands] Query received: {query}")
                try:
                    if hasattr(eel, 'senderText'):
                        eel.senderText(query)
                except:
                    pass
            else:
                query = message
                try:
                    if hasattr(eel, 'senderText'):
                        eel.senderText(query)
                except:
                    pass
            
            # If query is empty or None, restore UI and return early
            if not query or not query.strip():
                try:
                    if hasattr(eel, 'ShowHood'):
                        eel.ShowHood()
                except:
                    pass
                # Provide voice feedback when nothing is heard
                try:
                    speak("I didn't catch that. Could you please repeat?")
                except:
                    pass
                return
            
            # Process the command (rest of the function continues below)
            _process_command_internal(query)
            
        except Exception as e:
            print(f"[allCommands] Error in process_command thread: {e}")
            import traceback
            traceback.print_exc()
            try:
                if hasattr(eel, 'ShowHood'):
                    eel.ShowHood()
            except:
                pass
    
    # Start command processing in background thread
    thread = threading.Thread(target=process_command, daemon=True)
    thread.start()
    print("[allCommands] Command processing started in background thread")
    return  # Return immediately to unblock UI


def _process_command_internal(query):
    """Internal function to process commands - called from background thread"""
    
    try:
        query_lower = query.lower()
        
        # Priority 1: Handle file operations (open file, show file, view file)
        if "open file" in query_lower or "show file" in query_lower or "view file" in query_lower:
            from engine.features import find_file_to_open, openFile
            
            file_path = find_file_to_open(query)
            
            if file_path:
                success = openFile(file_path)
                if not success:
                    speak("Could not open the file")
            else:
                # Ask user which file to open
                speak("Which file would you like to open?")
                file_query = takecommand()
                
                if file_query:
                    file_path = find_file_to_open(file_query)
                    if file_path:
                        openFile(file_path)
                    else:
                        speak("File not found. Please specify the file name")
                else:
                    speak("No file specified")
        
        # Priority 2: Handle print commands
        elif "print" in query_lower:
            # Handle print commands
            print(f"[Print Command] Processing print command: {query}")
            try:
                from engine.features import printDocument, find_file_to_print, get_default_printer
                
                # Check if filename is already in the query
                # Extract potential filename - handle both "print filename" and "filename print"
                potential_filename = None
                
                # Try extracting after "print" first (e.g., "print document")
                after_print = re.sub(r'^.*?\bprint\b\s+', '', query_lower, flags=re.IGNORECASE).strip()
                if after_print and len(after_print) >= 2:
                    potential_filename = after_print
                else:
                    # Try extracting before "print" (e.g., "document print" or "rent print")
                    before_print = re.sub(r'\s+\bprint\b.*$', '', query_lower, flags=re.IGNORECASE).strip()
                    if before_print and len(before_print) >= 2:
                        potential_filename = before_print
                
                # Remove common misrecognized words (like "rent" which might be misheard)
                if potential_filename:
                    potential_filename = re.sub(r'\b(rent|send|the|a|an|this|that|please|would|you|like|to|file|document)\b', '', potential_filename, flags=re.IGNORECASE).strip()
                
                print(f"[Print Command] Extracted filename: '{potential_filename}' from query: '{query}'")
                
                # Common misrecognized words that should trigger asking for filename
                invalid_words = ['rent', 'send', 'the', 'a', 'an', 'this', 'that', 'file', 'document', 'please', '']
                
                # If we have a valid filename (not empty, not in invalid words, at least 2 chars)
                if potential_filename and len(potential_filename) >= 2 and potential_filename.lower() not in invalid_words:
                    # Filename provided in query, search immediately
                    print(f"[Print Command] Searching for file: {potential_filename}")
                    try:
                        speak("Searching for file")
                    except Exception as e:
                        print(f"[Print Command] Error speaking: {e}")
                    
                    try:
                        file_path = find_file_to_print(query)
                        print(f"[Print Command] Search result: {file_path}")
                    except Exception as e:
                        print(f"[Print Command] ✗ Error in find_file_to_print: {e}")
                        import traceback
                        traceback.print_exc()
                        file_path = None
                    
                    if file_path:
                        # Extract number of copies if mentioned
                        copies = 1
                        copy_match = re.search(r'(\d+)\s*cop(?:y|ies)', query_lower)
                        if copy_match:
                            copies = int(copy_match.group(1))
                        
                        # Extract printer name if mentioned
                        printer_name = None
                        printer_match = re.search(r'on\s+printer\s+(.+)', query_lower)
                        if printer_match:
                            printer_name = printer_match.group(1).strip()
                            printer_name = re.sub(r'\s+(please|now|printer).*$', '', printer_name, flags=re.IGNORECASE)
                        
                        # Print the file
                        print(f"[Print Command] Found file: {file_path}, copies: {copies}, printer: {printer_name}")
                        try:
                            speak(f"Found {os.path.basename(file_path)}")
                            speak(f"Printing {os.path.basename(file_path)}")
                        except Exception as e:
                            print(f"[Print Command] Error speaking: {e}")
                        
                        try:
                            success = printDocument(file_path, printer_name, copies)
                            print(f"[Print Command] Print result: {success}")
                            if success:
                                try:
                                    speak("Print job started")
                                except:
                                    pass
                            else:
                                try:
                                    speak("Print failed")
                                except:
                                    pass
                        except Exception as e:
                            print(f"[Print Command] ✗ Error in printDocument: {e}")
                            import traceback
                            traceback.print_exc()
                            try:
                                speak("Print failed due to an error")
                            except:
                                pass
                    else:
                        # File not found, provide helpful message
                        print(f"[Print Command] File not found: {potential_filename}")
                        try:
                            speak(f"File '{potential_filename}' not found. Searching all drives may take a moment. Please check the file name and try again.")
                        except Exception as e:
                            print(f"[Print Command] Error speaking: {e}")
                else:
                    # No filename in query, ask user
                    print("[Print Command] No filename in query, asking user")
                    try:
                        speak("Which file would you like to print?")
                    except Exception as e:
                        print(f"[Print Command] Error speaking: {e}")
                    
                    try:
                        file_query = takecommand()
                        print(f"[Print Command] User response: {file_query}")
                    except Exception as e:
                        print(f"[Print Command] ✗ Error in takecommand: {e}")
                        import traceback
                        traceback.print_exc()
                        file_query = None
                    
                    if file_query and file_query.strip():
                        # Provide feedback that we're searching
                        print(f"[Print Command] Searching for file: {file_query}")
                        try:
                            speak("Searching for file")
                        except:
                            pass
                        
                        try:
                            file_path = find_file_to_print(file_query)
                            print(f"[Print Command] Search result: {file_path}")
                        except Exception as e:
                            print(f"[Print Command] ✗ Error in find_file_to_print: {e}")
                            import traceback
                            traceback.print_exc()
                            file_path = None
                        
                        if file_path:
                            try:
                                speak(f"Found {os.path.basename(file_path)}")
                                speak(f"Printing {os.path.basename(file_path)}")
                            except:
                                pass
                            
                            try:
                                success = printDocument(file_path, None, 1)
                                print(f"[Print Command] Print result: {success}")
                                if success:
                                    try:
                                        speak("Print job started")
                                    except:
                                        pass
                                else:
                                    try:
                                        speak("Print failed")
                                    except:
                                        pass
                            except Exception as e:
                                print(f"[Print Command] ✗ Error in printDocument: {e}")
                                import traceback
                                traceback.print_exc()
                                try:
                                    speak("Print failed due to an error")
                                except:
                                    pass
                        else:
                            try:
                                speak(f"File '{file_query}' not found. Please specify the full file name with extension, or add it in Assistant Settings")
                            except:
                                pass
                    else:
                        print("[Print Command] No file specified by user")
                        try:
                            speak("No file specified. Please say the file name you want to print, for example: print document or print resume")
                        except:
                            pass
                # Restore UI after print command processing
                try:
                    if hasattr(eel, 'ShowHood'):
                        eel.ShowHood()
                except:
                    pass
            except Exception as e:
                print(f"[Print Command] ✗ Critical error in print command handler: {e}")
                import traceback
                traceback.print_exc()
                try:
                    speak("Sorry, I encountered an error processing the print command")
                except:
                    pass
        
        # Priority 2.5: Handle song/music/play commands (check before other commands)
        elif "song" in query_lower or "music" in query_lower or ("play" in query_lower and len(query_lower.split()) <= 6):
            # Check if it's a song/music query (not a system command)
            system_keywords = ['open', 'close', 'kill', 'start', 'stop', 'shutdown', 'restart', 'cpu', 'ram', 'disk']
            is_system_command = any(keyword in query_lower for keyword in system_keywords)
            
            if not is_system_command:
                # Check if user specified a platform
                if "on spotify" in query_lower or "spotify" in query_lower:
                    # Play on Spotify
                    import webbrowser
                    # Extract song name (remove "play", "song", "music", "on spotify", "spotify")
                    song_query = re.sub(r'\b(play|song|music|on|spotify|the|a|an)\b', '', query_lower).strip()
                    if song_query:
                        # Open Spotify search
                        spotify_url = f"https://open.spotify.com/search/{song_query.replace(' ', '%20')}"
                        speak(f"Playing {song_query} on Spotify")
                        webbrowser.open(spotify_url)
                    else:
                        # Just open Spotify
                        speak("Opening Spotify")
                        webbrowser.open("https://open.spotify.com")
                
                elif "on youtube" in query_lower or "youtube" in query_lower:
                    # Play on YouTube
                    from engine.features import PlayYoutube
                    PlayYoutube(query)
                
                else:
                    # No platform specified - default to YouTube
                    from engine.features import PlayYoutube
                    # Add "on youtube" if not present
                    if "on youtube" not in query_lower:
                        query = query + " on youtube"
                    PlayYoutube(query)
        
        elif "send message" in query or "phone call" in query or "video call" in query:
            from engine.features import findContact, whatsApp, makeCall, sendMessage
            contact_no, name = findContact(query)
            if(contact_no != 0):
                speak("Which mode you want to use whatsapp or mobile")
                preferance = takecommand()
                print(preferance)

                if "mobile" in preferance:
                    if "send message" in query or "send sms" in query: 
                        speak("what message to send")
                        message = takecommand()
                        sendMessage(message, contact_no, name)
                    elif "phone call" in query:
                        makeCall(name, contact_no)
                    else:
                        speak("please try again")
                elif "whatsapp" in preferance:
                    message = ""
                    if "send message" in query:
                        message = 'message'
                        speak("what message to send")
                        query = takecommand()
                                        
                    elif "phone call" in query:
                        message = 'call'
                    else:
                        message = 'video call'
                                        
                    whatsApp(contact_no, query, message, name)

        # Priority 3: Handle calendar queries
        elif any(keyword in query_lower for keyword in ['calendar', 'schedule', 'meeting', 'event', 'appointment', 'what do i have', 'what\'s on my calendar', 'what\'s on my', 'whats on my', 'do i have any', 'show my', 'my schedule', 'my calendar', 'what\'s on', 'whats on']):
            from engine.features import handle_calendar_query, create_calendar_event, parse_date_time, find_calendar_event_by_title, reschedule_calendar_event, delete_calendar_event, search_google_contact
            from datetime import datetime
            
            # Check for schedule/create meeting command
            if "schedule" in query_lower or ("create" in query_lower and "meeting" in query_lower) or ("set" in query_lower and "meeting" in query_lower):
                # Extract person name
                person_name = None
                if "with" in query_lower:
                    # Extract name after "with"
                    parts = query_lower.split("with")
                    if len(parts) > 1:
                        person_name = parts[1].strip()
                        # Remove common words
                        person_name = re.sub(r'\b(meeting|at|on|for|the|a|an)\b', '', person_name).strip()
                
                # Ask for date
                speak("Which date would you like to schedule the meeting? Say today, tomorrow, or a specific date.")
                date_response = takecommand()
                if not date_response:
                    speak("No date provided. Cancelling meeting creation.")
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except:
                        pass
                    return
                
                # Ask for time
                speak("What time would you like to schedule the meeting? For example, 3 PM or 15:00.")
                time_response = takecommand()
                if not time_response:
                    speak("No time provided. Cancelling meeting creation.")
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except:
                        pass
                    return
                
                # Parse date and time
                try:
                    event_datetime = parse_date_time(date_response, time_response)
                    
                    # Get attendee email if person name provided
                    attendees = []
                    if person_name:
                        # Try to find contact
                        try:
                            contact = search_google_contact(person_name)
                            if contact and contact.get('emails') and len(contact['emails']) > 0:
                                # Format attendees for Google Calendar API
                                attendees = [{'email': contact['emails'][0]}]
                                speak(f"Found contact {person_name}. Scheduling meeting with {contact['emails'][0]}")
                            else:
                                speak(f"Could not find email for {person_name}. Creating meeting without attendee.")
                        except Exception as e:
                            print(f"Error searching contact: {e}")
                            speak(f"Could not find contact {person_name}. Creating meeting without attendee.")
                    
                    # Create event title
                    if person_name:
                        title = f"Meeting with {person_name}"
                    else:
                        speak("What is the meeting title?")
                        title_response = takecommand()
                        title = title_response if title_response else "Meeting"
                    
                    # Create the event
                    speak(f"Scheduling meeting for {date_response} at {time_response}")
                    event = create_calendar_event(
                        title=title,
                        start_time=event_datetime,
                        description=f"Meeting scheduled via Jarvis"
                    )
                    
                    if event:
                        speak(f"Meeting '{title}' scheduled successfully for {date_response} at {time_response}")
                        if attendees:
                            speak(f"Invitation sent to {attendees[0]}")
                    else:
                        speak("Failed to schedule the meeting. Please try again.")
                except Exception as e:
                    print(f"Error scheduling meeting: {e}")
                    speak("I encountered an error scheduling the meeting. Please try again.")
            
            # Check for reschedule command
            elif "reschedule" in query_lower or "change" in query_lower and "meeting" in query_lower:
                # Extract meeting title or person name
                meeting_title = None
                if "meeting" in query_lower:
                    # Try to extract title after "meeting"
                    parts = re.split(r'\bmeeting\b', query_lower)
                    if len(parts) > 1:
                        meeting_title = parts[1].strip()
                        meeting_title = re.sub(r'\b(with|at|on|for|the|a|an|reschedule|change)\b', '', meeting_title).strip()
                
                if not meeting_title:
                    speak("Which meeting would you like to reschedule? Please say the meeting title or person's name.")
                    meeting_title = takecommand()
                
                if meeting_title:
                    # Find the event
                    event = find_calendar_event_by_title(meeting_title)
                    if event:
                        # Ask for new date
                        speak("What is the new date for the meeting?")
                        date_response = takecommand()
                        if not date_response:
                            speak("No date provided. Cancelling reschedule.")
                            try:
                                if hasattr(eel, 'ShowHood'):
                                    eel.ShowHood()
                            except:
                                pass
                            return
                        
                        # Ask for new time
                        speak("What is the new time for the meeting?")
                        time_response = takecommand()
                        if not time_response:
                            speak("No time provided. Cancelling reschedule.")
                            try:
                                if hasattr(eel, 'ShowHood'):
                                    eel.ShowHood()
                            except:
                                pass
                            return
                        
                        # Parse new date and time
                        try:
                            new_datetime = parse_date_time(date_response, time_response)
                            
                            # Reschedule event
                            speak(f"Rescheduling meeting to {date_response} at {time_response}")
                            updated_event = reschedule_calendar_event(
                                event_id=event['id'],
                                new_start_time=new_datetime
                            )
                            
                            if updated_event:
                                speak(f"Meeting rescheduled successfully to {date_response} at {time_response}")
                            else:
                                speak("Failed to reschedule the meeting. Please try again.")
                        except Exception as e:
                            print(f"Error rescheduling: {e}")
                            speak("I encountered an error rescheduling the meeting. Please try again.")
                    else:
                        speak(f"Could not find a meeting matching '{meeting_title}'. Please check the meeting title.")
                else:
                    speak("No meeting specified. Please try again.")
            
            # Check for delete meeting command
            elif "delete" in query_lower and "meeting" in query_lower or "cancel" in query_lower and "meeting" in query_lower:
                # Extract meeting title
                meeting_title = None
                if "meeting" in query_lower:
                    parts = re.split(r'\bmeeting\b', query_lower)
                    if len(parts) > 1:
                        meeting_title = parts[1].strip()
                        meeting_title = re.sub(r'\b(with|at|on|for|the|a|an|delete|cancel)\b', '', meeting_title).strip()
                
                if not meeting_title:
                    speak("Which meeting would you like to delete? Please say the meeting title or person's name.")
                    meeting_title = takecommand()
                
                if meeting_title:
                    # Find the event
                    event = find_calendar_event_by_title(meeting_title)
                    if event:
                        # Confirm deletion
                        speak(f"Are you sure you want to delete the meeting '{event.get('summary', 'Unknown')}'? Say yes or no.")
                        confirm = takecommand()
                        if confirm and "yes" in confirm.lower():
                            success = delete_calendar_event(event['id'])
                            if success:
                                speak("Meeting deleted successfully")
                            else:
                                speak("Failed to delete the meeting. Please try again.")
                        else:
                            speak("Meeting deletion cancelled.")
                    else:
                        speak(f"Could not find a meeting matching '{meeting_title}'. Please check the meeting title.")
                else:
                    speak("No meeting specified. Please try again.")
            
            # Regular calendar query (view events)
            else:
                print(f"Calendar query detected: {query}")
                response = handle_calendar_query(query)
                print(f"Calendar response: {response}")
                
                if response:
                    speak(response)
                else:
                    # If calendar service not available, provide helpful message
                    speak("I need to authenticate with Google Calendar first. Please make sure credentials.json is in the jarvis folder and you've completed the authentication.")
        
        # Priority 3.5: Handle system monitoring queries
        elif any(keyword in query_lower for keyword in ['cpu', 'processor', 'ram', 'memory', 'disk', 'system status', 'system info', 'computer status']):
            from engine.features import get_system_status, check_cpu_usage, check_ram_usage, check_disk_usage, format_system_status
            
            if 'cpu' in query_lower or 'processor' in query_lower:
                cpu = check_cpu_usage()
                if cpu is not None:
                    speak(f"CPU usage is {cpu:.1f} percent")
                else:
                    speak("Unable to check CPU usage")
            elif 'ram' in query_lower or 'memory' in query_lower:
                ram = check_ram_usage()
                if ram:
                    speak(f"RAM usage is {ram['percent']:.1f} percent. {ram['used_gb']} gigabytes used out of {ram['total_gb']} gigabytes")
                else:
                    speak("Unable to check RAM usage")
            elif 'disk' in query_lower:
                disk = check_disk_usage()
                if disk:
                    speak(f"Disk usage is {disk['percent']:.1f} percent. {disk['free_gb']} gigabytes free out of {disk['total_gb']} gigabytes")
                else:
                    speak("Unable to check disk usage")
            else:
                # Full system status
                status = get_system_status()
                if status:
                    message = format_system_status(status)
                    speak(message)
                else:
                    speak("Unable to get system status")
        
        # Priority 3.6: Handle power management commands
        elif any(keyword in query_lower for keyword in ['shutdown', 'shut down', 'turn off', 'power off', 'restart', 'reboot', 'sleep', 'hibernate', 'cancel shutdown']):
            from engine.features import shutdown_computer, restart_computer, sleep_computer, hibernate_computer, cancel_shutdown
            
            # Extract delay if mentioned
            delay = 60  # Default delay
            delay_match = re.search(r'(\d+)\s*(?:second|sec|minute|min)', query_lower)
            if delay_match:
                delay_value = int(delay_match.group(1))
                if 'minute' in query_lower or 'min' in query_lower:
                    delay = delay_value * 60
                else:
                    delay = delay_value
            
            if 'cancel' in query_lower:
                cancel_shutdown()
            elif 'shutdown' in query_lower or 'shut down' in query_lower or 'turn off' in query_lower or 'power off' in query_lower:
                if 'now' in query_lower or 'immediately' in query_lower:
                    shutdown_computer(delay=0)
                else:
                    shutdown_computer(delay=delay)
            elif 'restart' in query_lower or 'reboot' in query_lower:
                if 'now' in query_lower or 'immediately' in query_lower:
                    restart_computer(delay=0)
                else:
                    restart_computer(delay=delay)
            elif 'sleep' in query_lower:
                sleep_computer()
            elif 'hibernate' in query_lower:
                hibernate_computer()
        
        # Priority 3.7: Handle process management commands
        elif any(keyword in query_lower for keyword in ['process', 'task', 'kill', 'end process', 'list process', 'show process', 'running process']):
            from engine.features import list_processes, find_process, kill_process, get_top_processes, format_process_list
            
            if 'kill' in query_lower or 'end' in query_lower or 'terminate' in query_lower:
                # Extract process name
                process_name = re.sub(r'.*\b(kill|end|terminate|stop)\s+', '', query_lower, flags=re.IGNORECASE).strip()
                process_name = re.sub(r'\s+(process|task|application).*$', '', process_name, flags=re.IGNORECASE)
                
                if process_name and len(process_name) > 0:
                    force = 'force' in query_lower
                    kill_process(process_name, force=force)
                else:
                    speak("Which process would you like to kill?")
                    process_query = takecommand()
                    if process_query:
                        kill_process(process_query)
            elif 'top' in query_lower or 'most' in query_lower:
                # Get top processes
                limit = 10
                sort_by = 'cpu' if 'cpu' in query_lower else 'memory'
                processes = get_top_processes(limit=limit, sort_by=sort_by)
                if processes:
                    message = f"Top {len(processes)} processes by {sort_by}: "
                    for i, proc in enumerate(processes[:5], 1):
                        message += f"{i}. {proc['name']} using {proc[f'{sort_by}_percent']:.1f} percent. "
                    speak(message)
                else:
                    speak("Unable to get process list")
            else:
                # List processes
                processes = list_processes(limit=20)
                if processes:
                    message = format_process_list(processes)
                    speak(message)
                else:
                    speak("Unable to list processes")
        
        # Priority 3.8: Handle network management commands
        elif any(keyword in query_lower for keyword in ['network', 'wifi', 'wi-fi', 'internet', 'connection', 'ip address', 'ping']):
            from engine.features import get_network_status, toggle_wifi, check_internet_connection, get_ip_address, ping_host
            
            if 'wifi' in query_lower or 'wi-fi' in query_lower:
                if 'enable' in query_lower or 'on' in query_lower or 'turn on' in query_lower:
                    toggle_wifi(enabled=True)
                elif 'disable' in query_lower or 'off' in query_lower or 'turn off' in query_lower:
                    toggle_wifi(enabled=False)
                else:
                    speak("Would you like to enable or disable WiFi?")
            elif 'ip' in query_lower or 'address' in query_lower:
                ip = get_ip_address()
                if ip:
                    speak(f"Your IP address is {ip}")
                else:
                    speak("Unable to get IP address")
            elif 'ping' in query_lower:
                # Extract hostname if mentioned
                host_match = re.search(r'ping\s+(\S+)', query_lower)
                host = host_match.group(1) if host_match else 'google.com'
                speak(f"Pinging {host}")
                success = ping_host(host=host)
                if success:
                    speak(f"Ping to {host} successful")
                else:
                    speak(f"Ping to {host} failed")
            elif 'internet' in query_lower or 'connection' in query_lower:
                if check_internet_connection():
                    speak("Internet connection is available")
                else:
                    speak("No internet connection detected")
            else:
                # Network status
                status = get_network_status()
                if status:
                    message = f"Network status: Sent {status['bytes_sent_mb']} megabytes, received {status['bytes_recv_mb']} megabytes. "
                    message += f"{len(status['active_interfaces'])} active network interfaces."
                    speak(message)
                else:
                    speak("Unable to get network status")
        
        # Priority 3.9: Handle system maintenance commands
        elif any(keyword in query_lower for keyword in ['clean', 'cleanup', 'maintenance', 'optimize', 'defrag', 'update', 'check update', 'system file', 'temp file']):
            from engine.features import clean_temp_files, run_disk_cleanup, check_system_files, optimize_disk, check_for_updates
            
            if 'temp' in query_lower or 'temporary' in query_lower:
                speak("Cleaning temporary files")
                result = clean_temp_files()
                if result:
                    speak(f"Cleaned {result['files_deleted']} files, freed {result['size_freed_mb']} megabytes")
                else:
                    speak("Failed to clean temporary files")
            elif 'disk cleanup' in query_lower or 'cleanup' in query_lower:
                run_disk_cleanup()
            elif 'optimize' in query_lower or 'defrag' in query_lower:
                # Extract drive if mentioned
                drive_match = re.search(r'([c-z]):', query_lower, re.IGNORECASE)
                drive = drive_match.group(0).upper() if drive_match else 'C:'
                optimize_disk(drive=drive)
            elif 'system file' in query_lower or 'sfc' in query_lower:
                check_system_files()
            elif 'update' in query_lower:
                check_for_updates()
            else:
                speak("What maintenance task would you like to perform? Clean temp files, disk cleanup, optimize disk, check system files, or check for updates?")
        
        # Priority 4: Handle general "open" commands (apps and files)
        elif "open" in query_lower:
            from engine.features import openCommand, find_file_to_open, openFile
            
            # Extract what to open (remove "open" keyword)
            open_query = re.sub(r'\bopen\b', '', query_lower).strip()
            
            # Normalize app name - remove common suffixes like "pro", "premium", "plus", etc.
            normalized_query = open_query
            suffixes_to_remove = [' pro', ' premium', ' plus', ' lite', ' basic', ' standard', ' deluxe']
            for suffix in suffixes_to_remove:
                if normalized_query.endswith(suffix):
                    normalized_query = normalized_query[:-len(suffix)].strip()
                    break
            
            # First, check if it's a known app or website (priority)
            # Common apps and websites that should NOT be searched as files
            known_apps_websites = [
                'netflix', 'spotify', 'youtube', 'facebook', 'instagram', 'twitter', 
                'linkedin', 'github', 'gmail', 'outlook', 'discord', 'zoom', 'teams',
                'whatsapp', 'telegram', 'chrome', 'firefox', 'edge', 'notepad', 
                'calculator', 'paint', 'cmd', 'powershell', 'explorer', 'file explorer'
            ]
            
            # Check both original and normalized query
            is_known_app = any(app in open_query for app in known_apps_websites) or \
                          any(app in normalized_query for app in known_apps_websites)
            
            if is_known_app:
                # It's a known app/website, use normalized name if needed
                if normalized_query != open_query:
                    print(f"Normalized '{open_query}' to '{normalized_query}' for app opening")
                    # Reconstruct query with normalized name
                    query = query.replace(open_query, normalized_query, 1)
                # Try opening as app first
                print(f"Known app/website detected: {normalized_query}, opening as application")
                try:
                    openCommand(query)
                except Exception as e:
                    print(f"Error in openCommand: {e}")
                    import traceback
                    traceback.print_exc()
                    try:
                        speak("Sorry, I encountered an error opening that application")
                    except:
                        pass
            else:
                # Not a known app, try file search first
                print(f"Searching for file: {open_query}")
                file_path = find_file_to_open(open_query)
                
                if file_path:
                    print(f"File found: {file_path}")
                    success = openFile(file_path)
                    if success:
                        speak(f"Opening {os.path.basename(file_path)}")
                        try:
                            if hasattr(eel, 'ShowHood'):
                                eel.ShowHood()
                        except:
                            pass
                        return
                    else:
                        speak("Could not open the file")
                        return
                
                # If file not found, try as app/command
                print(f"File not found, trying as application: {open_query}")
                try:
                    openCommand(query)
                except Exception as e:
                    print(f"Error in openCommand fallback: {e}")
                    import traceback
                    traceback.print_exc()
                    try:
                        speak("Sorry, I could not open that")
                    except:
                        pass
        
        # Priority 3.10: Handle Google Meet commands
        elif any(keyword in query_lower for keyword in ['create meet', 'google meet', 'schedule meet', 'meet link', 'create meeting']):
            from engine.features import create_google_meet
            from datetime import datetime, timedelta
            
            # Extract meeting details from query
            # Simple parsing - can be enhanced
            speak("Creating Google Meet. Please provide meeting title and time.")
            # This is a placeholder - full implementation would parse the query for details
            speak("To create a Google Meet, say: 'Create meet titled [title] at [time]'")
        
        # Priority 3.11: Handle Gmail commands
        elif any(keyword in query_lower for keyword in ['send email', 'email to', 'compose email', 'gmail']):
            from engine.features import send_email, get_unread_emails, search_google_contact
            
            if 'unread' in query_lower or 'new email' in query_lower or 'check email' in query_lower or 'check gmail' in query_lower:
                speak("Checking for new emails...")
                try:
                    emails = get_unread_emails(limit=10)
                    if emails and len(emails) > 0:
                        speak(f"You have {len(emails)} unread email{'s' if len(emails) > 1 else ''}")
                        # Read first 3 emails
                        for i, email in enumerate(emails[:3], 1):
                            sender = email.get('from', 'Unknown')
                            if '<' in sender:
                                sender_name = sender.split('<')[0].strip()
                            else:
                                sender_name = sender
                            subject = email.get('subject', 'No subject')
                            speak(f"Email {i}: From {sender_name}, Subject: {subject}")
                    else:
                        speak("You have no unread emails")
                except Exception as e:
                    print(f"Error checking emails: {e}")
                    import traceback
                    traceback.print_exc()
                    speak("Could not check your emails. Please check your Gmail connection.")
            elif 'send email' in query_lower or 'email to' in query_lower:
                # Extract recipient name or email
                recipient = None
                recipient_email = None
                
                # Try to extract recipient from query
                # Patterns: "send email to akshay", "email to akshay", "send email akshay"
                # Improved patterns to handle multi-word names and avoid capturing "to"
                
                # Method 1: Extract everything after "to" (most common pattern)
                if 'send email to' in query_lower:
                    # Pattern: "send email to [name]" - capture name after "to"
                    match = re.search(r'send\s+email\s+to\s+([a-zA-Z][a-zA-Z\s]*)', query_lower, re.IGNORECASE)
                    if match:
                        recipient = match.group(1).strip()
                        # Remove any trailing words like "please", "now", etc.
                        recipient = re.sub(r'\s+(please|now|ok|okay|thanks|thank you).*$', '', recipient, flags=re.IGNORECASE).strip()
                        print(f"Method 1 (send email to) extracted: '{recipient}'")
                elif 'email to' in query_lower:
                    # Pattern: "email to [name]" - capture name after "to"
                    match = re.search(r'email\s+to\s+([a-zA-Z][a-zA-Z\s]*)', query_lower, re.IGNORECASE)
                    if match:
                        recipient = match.group(1).strip()
                        recipient = re.sub(r'\s+(please|now|ok|okay|thanks|thank you).*$', '', recipient, flags=re.IGNORECASE).strip()
                        print(f"Method 1 (email to) extracted: '{recipient}'")
                
                # Method 2: Extract after "send email" (if "to" is not present)
                if not recipient:
                    match = re.search(r'send\s+email\s+(?!to)(.+)', query_lower, re.IGNORECASE)
                    if match:
                        recipient = match.group(1).strip()
                        recipient = re.sub(r'\s+(please|now|ok|okay|thanks|thank you).*$', '', recipient, flags=re.IGNORECASE).strip()
                
                # Method 3: Simple pattern as fallback
                if not recipient:
                    patterns = [
                        r'send\s+email\s+to\s+([a-zA-Z\s]+)',
                        r'email\s+to\s+([a-zA-Z\s]+)',
                        r'send\s+email\s+([a-zA-Z\s]+)',
                    ]
                    for pattern in patterns:
                        match = re.search(pattern, query_lower, re.IGNORECASE)
                        if match:
                            recipient = match.group(1).strip()
                            # Clean up the recipient name
                            recipient = re.sub(r'\s+(please|now|ok|okay|thanks|thank you).*$', '', recipient, flags=re.IGNORECASE).strip()
                            break
                
                # Clean up recipient - remove common stop words
                if recipient:
                    # Remove leading/trailing common words
                    recipient = re.sub(r'^(to|the|a|an)\s+', '', recipient, flags=re.IGNORECASE).strip()
                    recipient = recipient.strip()
                    print(f"Extracted recipient: '{recipient}'")
                
                # If no recipient found or recipient is just "to", ask for it
                if not recipient or recipient.lower() in ['to', 'the', 'a', 'an', '']:
                    speak("Who would you like to send the email to? Please say the person's name.")
                    recipient_response = takecommand()
                    if recipient_response:
                        recipient = recipient_response.strip()
                        # Clean up the response
                        recipient = re.sub(r'^(to|the|a|an)\s+', '', recipient, flags=re.IGNORECASE).strip()
                
                # Validate recipient - make sure it's not just "to" or empty
                if recipient and recipient.lower() not in ['to', 'the', 'a', 'an', '']:
                    print(f"Looking for contact: '{recipient}'")
                    recipient_email = None
                    recipient_name = recipient
                    
                    # Step 1: First check local phone book/contacts database
                    try:
                        from engine.features import find_contact_email
                        local_contact = find_contact_email(recipient)
                        if local_contact and local_contact.get('email'):
                            recipient_email = local_contact['email']
                            recipient_name = local_contact.get('name', recipient)
                            print(f"Found in local contacts: {recipient_name} - {recipient_email}")
                            speak(f"Found {recipient_name} in your contacts. Email address: {recipient_email}")
                        else:
                            print(f"Contact '{recipient}' not found in local contacts, checking Google Contacts...")
                    except Exception as e:
                        print(f"Error searching local contacts: {e}")
                        import traceback
                        traceback.print_exc()
                    
                    # Step 2: If not found locally, try Google Contacts
                    if not recipient_email:
                        try:
                            contact = search_google_contact(recipient)
                            if contact and contact.get('emails') and len(contact['emails']) > 0:
                                recipient_email = contact['emails'][0]
                                recipient_name = contact.get('name', recipient)
                                print(f"Found in Google Contacts: {recipient_name} - {recipient_email}")
                                speak(f"Found {recipient_name} in Google Contacts. Email address: {recipient_email}")
                        except Exception as e:
                            print(f"Error searching Google Contacts: {e}")
                            import traceback
                            traceback.print_exc()
                    
                    # Step 3: If still not found, check if it's already an email address
                    if not recipient_email:
                        if '@' in recipient:
                            recipient_email = recipient
                            speak(f"Using email address: {recipient_email}")
                        else:
                            # Step 4: Ask user for email address
                            speak(f"Could not find email for {recipient} in your contacts. Please provide the email address.")
                            email_response = takecommand()
                            if email_response and '@' in email_response:
                                recipient_email = email_response.strip()
                            else:
                                speak("Invalid email address. Cancelling email.")
                                return
                
                if recipient_email:
                    # Ask for subject
                    speak("What is the subject of the email?")
                    subject_response = takecommand()
                    if not subject_response:
                        speak("No subject provided. Cancelling email.")
                        return
                    subject = subject_response.strip()
                    
                    # Ask for message
                    speak("What is the message you want to send?")
                    message_response = takecommand()
                    if not message_response:
                        speak("No message provided. Cancelling email.")
                        return
                    message_body = message_response.strip()
                    
                    # Send the email
                    speak(f"Sending email to {recipient_email} with subject: {subject}")
                    success = send_email(
                        to=recipient_email,
                        subject=subject,
                        body=message_body
                    )
                    
                    if success:
                        speak(f"Email sent successfully to {recipient_email}")
                    else:
                        speak("Failed to send the email. Please check your Gmail connection and try again.")
                else:
                    speak("Could not determine recipient email address. Cancelling email.")
        
        # Priority 3.12: Handle Google Drive commands
        elif any(keyword in query_lower for keyword in ['drive', 'google drive', 'find file in drive', 'list drive files']):
            from engine.features import list_drive_files, search_drive_file
            
            if 'find' in query_lower or 'search' in query_lower:
                # Extract filename
                filename = re.sub(r'.*\b(find|search|file)\s+', '', query_lower, flags=re.IGNORECASE).strip()
                filename = re.sub(r'\s+(in|on|drive).*$', '', filename, flags=re.IGNORECASE)
                if filename:
                    file_info = search_drive_file(filename)
                    if file_info:
                        speak(f"Found {file_info['name']} in Google Drive")
                    else:
                        speak(f"File '{filename}' not found in Google Drive")
            else:
                files = list_drive_files(limit=10)
                if files:
                    speak(f"Found {len(files)} files in Google Drive")
                    for i, file in enumerate(files[:5], 1):
                        speak(f"File {i}: {file['name']}")
                else:
                    speak("No files found in Google Drive")
        
        # Priority 3.13: Handle Google Sheets commands
        elif any(keyword in query_lower for keyword in ['sheet', 'spreadsheet', 'google sheet', 'read sheet']):
            speak("Google Sheets integration is available. To use it, provide the spreadsheet ID and range.")
        
        # Priority 3.14: Handle Google Contacts commands
        elif any(keyword in query_lower for keyword in ['google contact', 'sync contact', 'import contact']):
            from engine.features import get_google_contacts, search_google_contact
            
            if 'search' in query_lower or 'find' in query_lower:
                # Extract contact name
                contact_name = re.sub(r'.*\b(search|find|contact)\s+', '', query_lower, flags=re.IGNORECASE).strip()
                if contact_name:
                    contact = search_google_contact(contact_name)
                    if contact:
                        speak(f"Found contact: {contact['name']}")
                        if contact['emails']:
                            speak(f"Email: {contact['emails'][0]}")
                        if contact['phones']:
                            speak(f"Phone: {contact['phones'][0]}")
                    else:
                        speak(f"Contact '{contact_name}' not found")
            else:
                contacts = get_google_contacts(limit=10)
                if contacts:
                    speak(f"Found {len(contacts)} contacts in Google Contacts")
                else:
                    speak("No contacts found in Google Contacts")
        
        else:
            # Handle all other queries (conversational AI, general questions, etc.)
            from engine.features import geminai, handle_calendar_query
            
            # Check if it's a calendar query before sending to AI
            try:
                calendar_response = handle_calendar_query(query)
                if calendar_response:
                    speak(calendar_response)
                else:
                    # Send to AI for conversational response
                    geminai(query)
            except Exception as e:
                print(f"Error in AI/conversation handler: {e}")
                # Fallback: try AI anyway
                try:
                    geminai(query)
                except Exception as e2:
                    print(f"Error in geminai fallback: {e2}")
                    speak("I'm here, but I'm having trouble processing that. Could you try again?")
    except Exception as e:
        print(f"Error in _process_command_internal: {e}")
        import traceback
        traceback.print_exc()
        try:
            speak("Sorry, something went wrong. Please try again.")
        except:
            pass
        # Restore UI even on error
        try:
            if hasattr(eel, 'ShowHood'):
                eel.ShowHood()
        except:
            pass
    
    # Always restore UI state at the end (hide SiriWave, show Oval)
    # This ensures the UI returns to normal even if command fails or times out
    try:
        if hasattr(eel, 'ShowHood'):
            eel.ShowHood()
    except:
        pass