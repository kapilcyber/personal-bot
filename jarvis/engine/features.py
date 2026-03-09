import json
import os
import re
# Note: pipes.quote is deprecated, use urllib.parse.quote for URL encoding
from urllib.parse import quote as url_quote
import sqlite3
import struct
import subprocess
import time
import webbrowser
from playsound import playsound
import eel
import pyaudio
import pyautogui
import threading
import glob
from datetime import datetime, timedelta
from engine.command import speak
from engine.config import ASSISTANT_NAME, LLM_KEY
# Playing assiatnt sound function
import pywhatkit as kit
import pvporcupine

from engine.helper import extract_yt_term, markdown_to_text, remove_words
from hugchat import hugchat
import openai

# Thread-safe database connection
# Use check_same_thread=False to allow cross-thread usage
con = sqlite3.connect("jarvis.db", check_same_thread=False)
cursor = con.cursor()

# Enable row factory for better results
con.row_factory = sqlite3.Row

# Create file_paths table for storing named file paths
cursor.execute("""
    CREATE TABLE IF NOT EXISTS file_paths(
        id INTEGER PRIMARY KEY,
        name VARCHAR(100) UNIQUE,
        file_path VARCHAR(1000),
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
""")

# Create schedules table for storing meetings and appointments
cursor.execute("""
    CREATE TABLE IF NOT EXISTS schedules(
        id INTEGER PRIMARY KEY,
        title VARCHAR(200),
        date VARCHAR(20),
        time VARCHAR(10),
        description TEXT,
        calendar_event_id VARCHAR(255),
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
""")

# Create settings table for storing app settings
cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings(
        key VARCHAR(100) PRIMARY KEY,
        value TEXT,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
""")

@eel.expose
def playAssistantSound():
    """Play the assistant startup sound"""
    try:
        # Get the jarvis directory (where main.py is located)
        # From engine/features.py: go up 2 levels to jarvis/
        jarvis_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        # Construct path using os.path.join for cross-platform compatibility
        music_dir = os.path.join(jarvis_dir, "www", "assets", "audio", "start_sound.mp3")
        
        if os.path.exists(music_dir):
            playsound(music_dir)
        else:
            print(f"[playAssistantSound] ⚠ Sound file not found: {music_dir}")
    except Exception as e:
        print(f"[playAssistantSound] ✗ Error playing sound: {e}")
        # Don't crash if sound fails - it's not critical


def personalizedGreeting(person_name):
    """
    Generate and speak a personalized greeting based on the person's name.
    Returns the greeting text so the UI can display it.

    Args:
        person_name: Name of the recognized person

    Returns:
        str: The greeting text that was spoken
    """
    import random
    from datetime import datetime

    current_hour = datetime.now().hour

    # Time-based greeting
    if 5 <= current_hour < 12:
        time_greeting = "Good morning"
    elif 12 <= current_hour < 17:
        time_greeting = "Good afternoon"
    elif 17 <= current_hour < 21:
        time_greeting = "Good evening"
    else:
        time_greeting = "Hey"

    # Personalized greeting options
    greetings = [
        f"{time_greeting} {person_name}! How are you? What's up?",
        f"Hi {person_name}! How's it going? What can I help you with?",
        f"{time_greeting} {person_name}! How are you doing today?",
        f"Hey {person_name}! What's happening? How can I assist you?",
        f"Hi there {person_name}! How are you? What would you like to do?",
        f"{time_greeting} {person_name}! How's everything? What can I help you with?",
    ]

    # Pick a random greeting for variety
    greeting = random.choice(greetings)
    speak(greeting)
    return greeting

    
def openCommand(query):
    """Open an application or website - with comprehensive error handling"""
    try:
        query = query.replace(ASSISTANT_NAME, "")
        query = query.replace("open", "")
        query = query.lower().strip()  # FIX: Assign the lowercased result back

        app_name = query.strip()
        
        # Normalize app name - remove common suffixes like "pro", "premium", "plus", etc.
        suffixes_to_remove = [' pro', ' premium', ' plus', ' lite', ' basic', ' standard', ' deluxe', 'max', 'mini']
        for suffix in suffixes_to_remove:
            if app_name.endswith(suffix):
                app_name = app_name[:-len(suffix)].strip()
                print(f"Normalized app name: '{query.strip()}' -> '{app_name}'")
                break

        # Define common apps and websites first (before database check for faster response)
        # Move outside if block to ensure it's always defined
        common_apps = {
            'chrome': 'chrome.exe',
            'google chrome': 'chrome.exe',
            'firefox': 'firefox.exe',
            'edge': 'msedge.exe',
            'microsoft edge': 'msedge.exe',
            'notepad': 'notepad.exe',
            'calculator': 'calc.exe',
            'calc': 'calc.exe',
            'paint': 'mspaint.exe',
            'cmd': 'cmd.exe',
            'command prompt': 'cmd.exe',
            'powershell': 'powershell.exe',
            'task manager': 'taskmgr.exe',
            'file explorer': 'explorer.exe',
            'explorer': 'explorer.exe'
        }
        
        # Websites - check these first for known web apps
        app_websites = {
            'spotify': 'https://open.spotify.com',
            'youtube': 'https://www.youtube.com',
            'netflix': 'https://www.netflix.com',
            'facebook': 'https://www.facebook.com',
            'instagram': 'https://www.instagram.com',
            'twitter': 'https://www.twitter.com',
            'linkedin': 'https://www.linkedin.com',
            'github': 'https://www.github.com',
            'gmail': 'https://mail.google.com',
            'outlook': 'https://outlook.live.com',
            'discord': 'https://discord.com',
            'zoom': 'https://zoom.us',
            'teams': 'https://teams.microsoft.com',
            'whatsapp': 'https://web.whatsapp.com',
            'telegram': 'https://web.telegram.org'
        }
        
        if app_name != "":
            # Check known websites first (fastest path)
            if app_name in app_websites:
                url = app_websites[app_name]
                print(f"[OpenCommand] Opening {app_name} website: {url}")
                
                # Try multiple methods to ensure it opens
                opened = False
                last_error = None
                
                # Speak in background thread to avoid blocking UI
                def speak_async():
                    try:
                        speak(f"Opening {app_name} in browser")
                    except Exception as e:
                        print(f"[OpenCommand] Error speaking: {e}")
                
                speak_thread = threading.Thread(target=speak_async, daemon=True)
                speak_thread.start()
                
                # Method 1: Windows start command (most reliable on Windows)
                try:
                    # Use start with proper URL handling
                    cmd = f'start "" "{url}"'
                    process = subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                    # Don't wait - open immediately and restore UI
                    opened = True
                    print(f"[OpenCommand] ✓ Method 1 (start command) succeeded for {url}")
                    # Restore UI IMMEDIATELY after opening
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except:
                        pass
                    return  # Return immediately, don't try other methods
                except Exception as e:
                    print(f"[OpenCommand] Method 1 exception: {e}")
                    last_error = str(e)
            
            # Method 2: webbrowser module (uses default browser)
            if not opened:
                try:
                    webbrowser.open(url, new=1, autoraise=True)
                    time.sleep(0.3)
                    opened = True
                    print(f"[OpenCommand] ✓ Method 2 (webbrowser) succeeded for {url}")
                except Exception as e:
                    print(f"[OpenCommand] Method 2 failed: {e}")
                    last_error = str(e)
            
            # Method 3: Find and use default browser from registry
            if not opened:
                try:
                    import winreg
                    # Get default browser from registry
                    try:
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 
                                           r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice") as key:
                            prog_id = winreg.QueryValueEx(key, "ProgId")[0]
                        
                        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, f"{prog_id}\\shell\\open\\command") as key:
                            browser_cmd = winreg.QueryValueEx(key, "")[0]
                            # Remove quotes and %1 placeholder
                            browser_path = browser_cmd.split('"')[1] if '"' in browser_cmd else browser_cmd.split()[0]
                            browser_path = browser_path.replace('%1', '').replace('"%1"', '').strip()
                            
                            if os.path.exists(browser_path):
                                subprocess.Popen([browser_path, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                                opened = True
                                print(f"[OpenCommand] ✓ Method 3 (registry browser) succeeded: {browser_path}")
                    except Exception as reg_error:
                        print(f"[OpenCommand] Method 3 registry lookup failed: {reg_error}")
                except ImportError:
                    print("[OpenCommand] winreg not available (not Windows?)")
                except Exception as e:
                    print(f"[OpenCommand] Method 3 exception: {e}")
                    last_error = str(e)
            
            # Method 4: Direct browser executable (common locations)
            if not opened:
                try:
                    browsers = [
                        (r'C:\Program Files\Google\Chrome\Application\chrome.exe', 'Chrome'),
                        (r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe', 'Chrome'),
                        (r'C:\Program Files\Microsoft\Edge\Application\msedge.exe', 'Edge'),
                        (r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', 'Edge'),
                        (r'C:\Program Files\Mozilla Firefox\firefox.exe', 'Firefox'),
                        (r'C:\Program Files (x86)\Mozilla Firefox\firefox.exe', 'Firefox'),
                    ]
                    for browser_path, browser_name in browsers:
                        if os.path.exists(browser_path):
                            subprocess.Popen([browser_path, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            opened = True
                            print(f"[OpenCommand] ✓ Method 4 (direct {browser_name}) succeeded: {browser_path}")
                            break
                except Exception as e:
                    print(f"[OpenCommand] Method 4 failed: {e}")
                    last_error = str(e)
            
            # Method 5: os.startfile (Windows specific, last resort)
            if not opened:
                try:
                    os.startfile(url)
                    opened = True
                    print(f"[OpenCommand] ✓ Method 5 (os.startfile) succeeded for {url}")
                except Exception as e:
                    print(f"[OpenCommand] Method 5 failed: {e}")
                    last_error = str(e)
            
            if opened:
                print(f"[OpenCommand] ✓ Successfully opened {url}")
                # Restore UI state after opening
                try:
                    if hasattr(eel, 'ShowHood'):
                        eel.ShowHood()
                except:
                    pass
                return
            else:
                error_msg = f"Could not open {app_name} website. All methods failed. Last error: {last_error}"
                print(f"[OpenCommand] ✗ {error_msg}")
                try:
                    speak(f"Sorry, I couldn't open {app_name}. Please check your browser settings.")
                except:
                    pass
                # Restore UI state even on error
                try:
                    if hasattr(eel, 'ShowHood'):
                        eel.ShowHood()
                except:
                    pass
                return
            
            # Check common apps
            if app_name in common_apps:
                exe_name = common_apps[app_name]
                
                # Speak in background thread to avoid blocking UI
                def speak_async():
                    try:
                        speak("Opening "+app_name)
                    except Exception as e:
                        print(f"Error speaking: {e}")
                
                speak_thread = threading.Thread(target=speak_async, daemon=True)
                speak_thread.start()
                
                # Method 1: Use start command (most reliable)
                try:
                    subprocess.Popen(f'start {exe_name}', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    print(f"Opened {app_name} using start command")
                    # Restore UI state IMMEDIATELY
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except Exception as e:
                        print(f"[OpenCommand] Error restoring UI: {e}")
                    return
                except Exception as e:
                    print(f"Method 1 failed for {app_name}: {e}")
                import traceback
                traceback.print_exc()
            
            # Method 2: Try os.startfile if it's a full path
            if not opened:
                try:
                    # Try common paths
                    common_paths = [
                        f'C:\\Windows\\System32\\{exe_name}',
                        f'C:\\Windows\\{exe_name}',
                    ]
                    for path in common_paths:
                        if os.path.exists(path):
                            os.startfile(path)
                            print(f"Opened {app_name} using os.startfile: {path}")
                            opened = True
                            # Restore UI state
                            try:
                                if hasattr(eel, 'ShowHood'):
                                    eel.ShowHood()
                            except:
                                pass
                            return
                except Exception as e:
                    print(f"Method 2 failed for {app_name}: {e}")
                    import traceback
                    traceback.print_exc()
            
            # Method 3: Try subprocess.run as last resort
            if not opened:
                try:
                    result = subprocess.run(f'start {exe_name}', shell=True, 
                                          capture_output=True, text=True, timeout=2)
                    if result.returncode == 0:
                        opened = True
                        # Restore UI state
                        try:
                            if hasattr(eel, 'ShowHood'):
                                eel.ShowHood()
                        except:
                            pass
                        return
                except Exception as e:
                    print(f"Method 3 failed for {app_name}: {e}")
                    import traceback
                    traceback.print_exc()
            
            if not opened:
                try:
                    speak(f"Could not open {app_name}. Please check if it's installed.")
                except:
                    print(f"Could not open {app_name}. Please check if it's installed.")
                # Restore UI state
                try:
                    if hasattr(eel, 'ShowHood'):
                        eel.ShowHood()
                except:
                    pass
                return
        
        # If not in known apps/websites, check database
        try:
            cursor.execute(
                'SELECT path FROM sys_command WHERE name IN (?)', (app_name,))
            results = cursor.fetchall()

            if len(results) != 0:
                try:
                    speak("Opening "+app_name)
                except:
                    pass
                try:
                    os.startfile(results[0][0])
                    # Restore UI state
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except:
                        pass
                except Exception as e:
                    print(f"Error opening file: {e}")
                    try:
                        speak(f"Could not open {app_name}")
                    except:
                        pass
                    # Restore UI state even on error
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except:
                        pass
                    return
                return

            cursor.execute(
                'SELECT url FROM web_command WHERE name IN (?)', (app_name,))
            results = cursor.fetchall()
            
            if len(results) != 0:
                url = results[0][0]
                try:
                    speak("Opening "+app_name)
                except:
                    pass
                opened = False
                
                # Try multiple methods
                try:
                    subprocess.Popen(f'start "" "{url}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    opened = True
                except:
                    try:
                        webbrowser.open(url, new=1, autoraise=True)
                        opened = True
                    except:
                        try:
                            os.startfile(url)
                            opened = True
                        except:
                            pass
                
                if opened:
                    # Restore UI state
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except:
                        pass
                    return
                else:
                    try:
                        speak(f"Could not open {app_name}")
                    except:
                        pass
                    # Restore UI state
                    try:
                        if hasattr(eel, 'ShowHood'):
                            eel.ShowHood()
                    except:
                        pass
                    return
        except Exception as db_error:
            print(f"Database error (non-critical): {db_error}")
        
        # Last resort: try as executable
        try:
            speak("Opening "+app_name)
        except:
            pass
        opened = False
        
        # Try multiple methods
        methods = [
            (f'start {app_name}.exe', f"{app_name}.exe"),
            (f'start {app_name}', app_name),
        ]
        
        for cmd, name in methods:
            try:
                # Method 1: subprocess.Popen (non-blocking, more reliable)
                subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print(f"Attempted to open {name} using Popen")
                opened = True
                # Don't return immediately, try both methods
                time.sleep(0.3)
            except Exception as e:
                print(f"Popen failed for {name}: {e}")
                try:
                    # Method 2: subprocess.run (blocking, but sometimes works better)
                    result = subprocess.run(cmd, shell=True, 
                                          capture_output=True, text=True, timeout=2)
                    if result.returncode == 0:
                        print(f"Opened {name} using subprocess.run")
                        opened = True
                        break
                except Exception as e2:
                    print(f"subprocess.run failed for {name}: {e2}")
        
        if not opened:
            print(f"All methods failed for {app_name}")
            try:
                speak(f"Could not find {app_name}. Please add it in Assistant Settings or check if it's installed.")
            except Exception as e:
                print(f"Error speaking error message: {e}")
            # Restore UI state
            try:
                if hasattr(eel, 'ShowHood'):
                    eel.ShowHood()
            except:
                pass
    except Exception as e:
        print(f"Critical error in openCommand: {e}")
        import traceback
        traceback.print_exc()
        try:
            speak("Sorry, I encountered an error opening that application")
        except:
            pass
        # Restore UI state even on critical error
        try:
            if hasattr(eel, 'ShowHood'):
                eel.ShowHood()
        except:
            pass

       

def PlayYoutube(query):
    search_term = extract_yt_term(query)
    speak("Playing "+search_term+" on YouTube")
    kit.playonyt(search_term)


def hotword():
    """Hotword detection - activates listening when 'jarvis' or 'alexa' is detected"""
    porcupine=None
    paud=None
    audio_stream=None
    try:
        # pre trained keywords    
        porcupine=pvporcupine.create(keywords=["jarvis","alexa"]) 
        paud=pyaudio.PyAudio()
        audio_stream=paud.open(rate=porcupine.sample_rate,channels=1,format=pyaudio.paInt16,input=True,frames_per_buffer=porcupine.frame_length)
        
        print("Hotword detection started - Listening for 'Jarvis' or 'Alexa'...")
        
        # loop for streaming
        while True:
            keyword=audio_stream.read(porcupine.frame_length)
            keyword=struct.unpack_from("h"*porcupine.frame_length,keyword)

            # processing keyword comes from mic 
            keyword_index=porcupine.process(keyword)

            # checking first keyword detected for not
            if keyword_index>=0:
                print("Hotword detected!")
                
                # Activate listening mode instead of pressing keys
                from engine.command import activate_listening
                # Run listening in a separate thread to not block hotword detection
                listening_thread = threading.Thread(target=lambda: activate_listening(source="hotword"), daemon=True, name="ListeningThread")
                listening_thread.start()
                
    except KeyboardInterrupt:
        print("Hotword detection interrupted by user")
    except Exception as e:
        print(f"Error in hotword detection: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if porcupine is not None:
            porcupine.delete()
        if audio_stream is not None:
            audio_stream.close()
        if paud is not None:
            paud.terminate()
        print("Hotword detection stopped")



# find contacts
def findContact(query):
    
    words_to_remove = [ASSISTANT_NAME, 'make', 'a', 'to', 'phone', 'call', 'send', 'message', 'wahtsapp', 'video']
    query = remove_words(query, words_to_remove)

    try:
        query = query.strip().lower()
        cursor.execute("SELECT mobile_no FROM contacts WHERE LOWER(name) LIKE ? OR LOWER(name) LIKE ?", ('%' + query + '%', query + '%'))
        results = cursor.fetchall()
        print(results[0][0])
        mobile_number_str = str(results[0][0])

        if not mobile_number_str.startswith('+91'):
            mobile_number_str = '+91' + mobile_number_str

        return mobile_number_str, query
    except:
        speak('not exist in contacts')
        return 0, 0


def find_contact_email(name):
    """
    Search for a contact's email address in the local phone book database.
    
    Args:
        name: Name of the contact to search for
        
    Returns:
        dict with 'name', 'email', 'mobile_no', 'address' if found, None otherwise
    """
    try:
        name = name.strip().lower()
        cursor.execute(
            "SELECT name, email, mobile_no, address FROM contacts WHERE LOWER(name) LIKE ? OR LOWER(name) LIKE ?",
            ('%' + name + '%', name + '%')
        )
        results = cursor.fetchall()
        
        if results and len(results) > 0:
            # Return first match
            row = results[0]
            contact_info = {
                'name': row[0] if row[0] else name,
                'email': row[1] if row[1] else None,
                'mobile_no': row[2] if row[2] else None,
                'address': row[3] if row[3] else None
            }
            print(f"Found contact in local database: {contact_info}")
            return contact_info
        else:
            print(f"Contact '{name}' not found in local database")
            return None
    except Exception as e:
        print(f"Error searching local contacts: {e}")
        import traceback
        traceback.print_exc()
        return None
    
def whatsApp(mobile_no, message, flag, name):
    

    if flag == 'message':
        target_tab = 12
        jarvis_message = "message send successfully to "+name

    elif flag == 'call':
        target_tab = 7
        message = ''
        jarvis_message = "calling to "+name

    else:
        target_tab = 6
        message = ''
        jarvis_message = "staring video call with "+name


    # Encode the message for URL
    encoded_message = url_quote(message)
    print(encoded_message)
    # Construct the URL
    whatsapp_url = f"whatsapp://send?phone={mobile_no}&text={encoded_message}"

    # Construct the full command
    full_command = f'start "" "{whatsapp_url}"'

    # Open WhatsApp with the constructed URL using cmd.exe
    subprocess.run(full_command, shell=True)
    time.sleep(5)
    subprocess.run(full_command, shell=True)
    
    pyautogui.hotkey('ctrl', 'f')

    for i in range(1, target_tab):
        pyautogui.hotkey('tab')

    pyautogui.hotkey('enter')
    speak(jarvis_message)

# chat bot 
def chatBot(query):
    user_input = query.lower()
    chatbot = hugchat.ChatBot(cookie_path="engine\cookies.json")
    id = chatbot.new_conversation()
    chatbot.change_conversation(id)
    response =  chatbot.chat(user_input)
    print(response)
    speak(response)
    return response

# android automation

def makeCall(name, mobileNo):
    mobileNo =mobileNo.replace(" ", "")
    speak("Calling "+name)
    command = 'adb shell am start -a android.intent.action.CALL -d tel:'+mobileNo
    os.system(command)


# to send message
def sendMessage(message, mobileNo, name):
    from engine.helper import replace_spaces_with_percent_s, goback, keyEvent, tapEvents, adbInput
    message = replace_spaces_with_percent_s(message)
    mobileNo = replace_spaces_with_percent_s(mobileNo)
    speak("sending message")
    goback(4)
    time.sleep(1)
    keyEvent(3)
    # open sms app
    tapEvents(136, 2220)
    #start chat
    tapEvents(819, 2192)
    # search mobile no
    adbInput(mobileNo)
    #tap on name
    tapEvents(601, 574)
    # tap on input
    tapEvents(390, 2270)
    #message
    adbInput(message)
    #send
    tapEvents(957, 1397)
    speak("message send successfully to "+name)

def geminai(query):
    try:
        # Skip empty or very short queries
        if not query or len(query.strip()) < 2:
            return
        
        query = query.replace(ASSISTANT_NAME, "")
        query = query.replace("search", "")
        query = query.strip()
        
        if not query:
            return
        
        # Configure OpenAI
        client = openai.OpenAI(api_key=LLM_KEY)

        # Check if it's a calendar query first (before AI responds)
        calendar_keywords = ['calendar', 'schedule', 'meeting', 'event', 'appointment', 'today', 'upcoming', 'what\'s on', 'whats on']
        if any(keyword in query.lower() for keyword in calendar_keywords):
            calendar_response = handle_calendar_query(query)
            if calendar_response:
                speak(calendar_response)
                return calendar_response
        
        # Generate a response using OpenAI
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # or "gpt-4o" for better quality
            messages=[
                {
                    "role": "system",
                    "content": "You are Jarvis, a helpful AI assistant with access to Google Calendar. You can check calendar events, schedules, and meetings. Be friendly, concise, and natural. Don't mention being an AI or LLM. Respond conversationally. If asked about calendar, schedule, or meetings, you have access to check them. Don't greet the user unless they greet you first. Keep responses brief and helpful."
                },
                {
                    "role": "user",
                    "content": query
                }
            ],
            max_tokens=150,
            temperature=0.7
        )
        
        filter_text = response.choices[0].message.content.strip()
        
        # Don't speak if response is empty or just greetings
        if filter_text and len(filter_text) > 5:
            speak(filter_text)
        else:
            speak("I'm here to help. What would you like to do?")
            
    except openai.APIError as e:
        print(f"OpenAI API Error: {e}")
        speak("I'm having trouble connecting to the AI service. Please check your internet connection and API key.")
    except openai.AuthenticationError as e:
        print(f"OpenAI Authentication Error: {e}")
        speak("Authentication failed. Please check your OpenAI API key in the configuration.")
    except Exception as e:
        print(f"Error in geminai: {e}")
        import traceback
        traceback.print_exc()
        speak("Sorry, I encountered an error. Please try again.")

# Settings Modal 



# Assistant name
@eel.expose
def assistantName():
    name = ASSISTANT_NAME
    return name


@eel.expose
def personalInfo():
    try:
        cursor.execute("SELECT * FROM info")
        results = cursor.fetchall()
        jsonArr = json.dumps(results[0])
        eel.getData(jsonArr)
        return 1    
    except:
        print("no data")


@eel.expose
def updatePersonalInfo(name, designation, mobileno, email, city):
    cursor.execute("SELECT COUNT(*) FROM info")
    count = cursor.fetchone()[0]

    if count > 0:
        # Update existing record
        cursor.execute(
            '''UPDATE info 
               SET name=?, designation=?, mobileno=?, email=?, city=?''',
            (name, designation, mobileno, email, city)
        )
    else:
        # Insert new record if no data exists
        cursor.execute(
            '''INSERT INTO info (name, designation, mobileno, email, city) 
               VALUES (?, ?, ?, ?, ?)''',
            (name, designation, mobileno, email, city)
        )

    con.commit()
    personalInfo()
    return 1



@eel.expose
def displaySysCommand():
    cursor.execute("SELECT * FROM sys_command")
    results = cursor.fetchall()
    jsonArr = json.dumps(results)
    eel.displaySysCommand(jsonArr)
    return 1


@eel.expose
def deleteSysCommand(id):
    cursor.execute("DELETE FROM sys_command WHERE id = ?", (id,))
    con.commit()


@eel.expose
def addSysCommand(key, value):
    cursor.execute(
        '''INSERT INTO sys_command VALUES (?, ?, ?)''', (None,key, value))
    con.commit()


@eel.expose
def displayWebCommand():
    cursor.execute("SELECT * FROM web_command")
    results = cursor.fetchall()
    jsonArr = json.dumps(results)
    eel.displayWebCommand(jsonArr)
    return 1


@eel.expose
def addWebCommand(key, value):
    cursor.execute(
        '''INSERT INTO web_command VALUES (?, ?, ?)''', (None, key, value))
    con.commit()


@eel.expose
def deleteWebCommand(id):
    cursor.execute("DELETE FROM web_command WHERE Id = ?", (id,))
    con.commit()


@eel.expose
def displayPhoneBookCommand():
    cursor.execute("SELECT * FROM contacts")
    results = cursor.fetchall()
    jsonArr = json.dumps(results)
    eel.displayPhoneBookCommand(jsonArr)
    return 1


@eel.expose
def deletePhoneBookCommand(id):
    cursor.execute("DELETE FROM contacts WHERE Id = ?", (id,))
    con.commit()


@eel.expose
def InsertContacts(Name, MobileNo, Email, City):
    cursor.execute(
        '''INSERT INTO contacts VALUES (?, ?, ?, ?, ?)''', (None,Name, MobileNo, Email, City))
    con.commit()


@eel.expose
def addFilePath(name, file_path):
    """
    Add or update a named file path in the database.
    
    Args:
        name: Name of the file (e.g., "resume", "cover letter")
        file_path: Full path to the file
        
    Returns:
        bool: True if successful
    """
    try:
        # Check if file path exists
        if not os.path.exists(file_path):
            speak(f"File not found: {file_path}")
            return False
        
        # Normalize path
        file_path = os.path.abspath(file_path)
        
        # Check if name already exists
        cursor.execute("SELECT COUNT(*) FROM file_paths WHERE name = ?", (name.lower(),))
        count = cursor.fetchone()[0]
        
        if count > 0:
            # Update existing
            cursor.execute(
                "UPDATE file_paths SET file_path = ? WHERE name = ?",
                (file_path, name.lower())
            )
        else:
            # Insert new
            cursor.execute(
                "INSERT INTO file_paths (name, file_path) VALUES (?, ?)",
                (name.lower(), file_path)
            )
        
        con.commit()
        speak(f"File path saved for {name}")
        return True
    except Exception as e:
        print(f"Error adding file path: {e}")
        speak("Could not save file path")
        return False


@eel.expose
def getFilePaths():
    """
    Get all saved file paths.
    
    Returns:
        str: JSON array of file paths
    """
    try:
        cursor.execute("SELECT name, file_path FROM file_paths")
        results = cursor.fetchall()
        file_paths = [{"name": row[0], "path": row[1]} for row in results]
        return json.dumps(file_paths)
    except Exception as e:
        print(f"Error getting file paths: {e}")
        return json.dumps([])


def getFilePathByName(name):
    """
    Get file path by name from database.
    
    Args:
        name: Name of the file (e.g., "resume")
        
    Returns:
        str: File path if found, None otherwise
    """
    try:
        cursor.execute("SELECT file_path FROM file_paths WHERE name = ?", (name.lower(),))
        result = cursor.fetchone()
        if result:
            file_path = result[0]
            if os.path.exists(file_path):
                return file_path
        return None
    except Exception as e:
        print(f"Error getting file path: {e}")
        return None


# ==================== FULL PC FILE ACCESS FUNCTIONS ====================

def get_available_drives():
    """
    Get all available drives on Windows system.
    
    Returns:
        list: List of drive letters (e.g., ['C:', 'D:', 'E:'])
    """
    try:
        drives = []
        # Method 1: Use subprocess with wmic (more reliable)
        try:
            result = subprocess.run(
                ['wmic', 'logicaldisk', 'get', 'name'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    line = line.strip()
                    if line and line != 'Name' and ':' in line:
                        drive = line.split()[0] if ' ' in line else line
                        if drive.endswith(':'):
                            drives.append(drive)
        except:
            pass
        
        # Method 2: Fallback - try to list drives using os
        if not drives:
            import string
            for letter in string.ascii_uppercase:
                drive = f"{letter}:"
                if os.path.exists(drive + os.sep):
                    drives.append(drive)
        
        return drives if drives else ['C:']  # Default to C: if nothing found
    except Exception as e:
        print(f"Error getting drives: {e}")
        return ['C:']  # Default to C: on error


def find_file_anywhere(query, file_types=None, timeout_per_drive=30):
    """
    Search for a file across all available drives on the PC.
    Uses smart search strategy: common directories first, then all drives.
    
    Args:
        query: File name or partial file name to search for
        file_types: Optional list of file extensions to filter (e.g., ['.pdf', '.doc'])
        timeout_per_drive: Maximum seconds to search per drive (default: 30)
        
    Returns:
        str: Full path to the first matching file, or None if not found
    """
    try:
        query_lower = query.lower().strip()
        
        # Remove common command words, but be careful not to remove the actual filename
        # Only remove if they're separate words, not part of the filename
        query_lower = re.sub(r'\b(print|open|show|view|file|this|the|please|would|you|like|to)\b', '', query_lower).strip()
        
        # If query is empty after cleaning, return None
        if not query_lower:
            return None
        
        # Extract file name (with or without extension)
        file_name = query_lower
        
        # If query contains a file extension, use it
        if '.' in file_name:
            # Has extension - search for exact or partial match
            search_patterns = [file_name, file_name.split('.')[0]]
        else:
            # No extension - search for any file with this name
            # Include the full name and try common extensions
            search_patterns = [file_name]
        
        # Smart search strategy: Search common directories first
        common_dirs = [
            os.path.join(os.path.expanduser('~'), 'Desktop'),
            os.path.join(os.path.expanduser('~'), 'Documents'),
            os.path.join(os.path.expanduser('~'), 'Downloads'),
            os.path.join(os.path.expanduser('~'), 'OneDrive', 'Desktop'),
            os.path.join(os.path.expanduser('~'), 'OneDrive', 'Documents'),
            os.getcwd(),  # Current directory
        ]
        
        # Search common directories first (fast)
        for search_dir in common_dirs:
            if not os.path.exists(search_dir):
                continue
            
            try:
                # Exact match first
                for pattern in search_patterns:
                    # Try with common extensions if no extension provided
                    if '.' not in pattern:
                        extensions = ['.pdf', '.doc', '.docx', '.txt', '.jpg', '.png', '.xlsx', '.pptx']
                        for ext in extensions:
                            if file_types and ext not in file_types:
                                continue
                            test_path = os.path.join(search_dir, pattern + ext)
                            if os.path.exists(test_path):
                                return os.path.abspath(test_path)
                    else:
                        test_path = os.path.join(search_dir, pattern)
                        if os.path.exists(test_path):
                            return os.path.abspath(test_path)
                
                # Partial match (case insensitive, recursive)
                for root, dirs, files in os.walk(search_dir):
                    for file in files:
                        file_lower = file.lower()
                        # Check if any pattern matches
                        for pattern in search_patterns:
                            pattern_lower = pattern.lower()
                            if pattern_lower in file_lower or file_lower.startswith(pattern_lower):
                                # Check file type filter if provided
                                if file_types:
                                    file_ext = os.path.splitext(file)[1].lower()
                                    if file_ext not in file_types:
                                        continue
                                file_path = os.path.join(root, file)
                                if os.path.exists(file_path):
                                    return os.path.abspath(file_path)
            except (PermissionError, OSError) as e:
                # Skip directories we can't access
                continue
            except Exception as e:
                print(f"Error searching {search_dir}: {e}")
                continue
        
        # If not found in common directories, search all drives
        drives = get_available_drives()
        print(f"Searching across {len(drives)} drives: {drives}")
        
        def search_drive(drive, result_list):
            """Search a single drive and append result to result_list"""
            try:
                drive_path = drive + os.sep
                if not os.path.exists(drive_path):
                    return
                
                # Limit depth to prevent extremely long searches, but increase for better results
                max_depth = 15  # Increased from 10
                files_checked = 0
                max_files_to_check = 50000  # Limit total files checked per drive
                
                for root, dirs, files in os.walk(drive_path):
                    # Check depth
                    depth = root[len(drive_path):].count(os.sep)
                    if depth > max_depth:
                        dirs[:] = []  # Don't recurse deeper
                        continue
                    
                    # Skip system directories to speed up search
                    skip_dirs = ['$Recycle.Bin', 'System Volume Information', 'Windows', 'Program Files', 'Program Files (x86)', 'ProgramData']
                    dirs[:] = [d for d in dirs if d not in skip_dirs]
                    
                    for file in files:
                        files_checked += 1
                        if files_checked > max_files_to_check:
                            return  # Stop if checked too many files
                        
                        file_lower = file.lower()
                        # Check if any pattern matches (more flexible matching)
                        for pattern in search_patterns:
                            pattern_lower = pattern.lower()
                            # More flexible matching: contains pattern, starts with, or all words match
                            if (pattern_lower in file_lower or 
                                file_lower.startswith(pattern_lower) or
                                all(word in file_lower for word in pattern_lower.split() if len(word) > 2)):
                                # Check file type filter if provided
                                if file_types:
                                    file_ext = os.path.splitext(file)[1].lower()
                                    if file_ext not in file_types:
                                        continue
                                file_path = os.path.join(root, file)
                                if os.path.exists(file_path):
                                    result_list.append(os.path.abspath(file_path))
                                    print(f"Found match on {drive}: {file_path}")
                                    return  # Found, stop searching
            except (PermissionError, OSError):
                # Skip drives/directories we can't access
                pass
            except Exception as e:
                print(f"Error searching drive {drive}: {e}")
        
        # Search drives with timeout protection
        for drive in drives:
            print(f"Searching drive {drive}...")
            result_list = []
            search_thread = threading.Thread(target=search_drive, args=(drive, result_list), daemon=True)
            search_thread.start()
            
            # Use longer timeout for C: drive, shorter for others
            timeout = timeout_per_drive if drive == 'C:' else min(timeout_per_drive, 20)
            search_thread.join(timeout=timeout)
            
            if result_list:
                print(f"File found on {drive}: {result_list[0]}")
                return result_list[0]
            
            if search_thread.is_alive():
                print(f"Search on {drive} timed out, moving to next drive")
        
        return None
        
    except Exception as e:
        print(f"Error in find_file_anywhere: {e}")
        return None


@eel.expose
def getCurrentFilePath():
    """
    Get the current file path from the IDE/editor context.
    This should be called from the frontend to get the currently open file.
    
    Returns:
        str: Current file path, or None if not available
    """
    # This will be set by the frontend when a file is open
    # For now, return None - the frontend should pass it
    return None


def find_file_to_print(query):
    """
    Find a file to print based on the query.
    Handles:
    - "print this file" - uses current file from IDE context
    - "print resume" - looks up from file_paths table
    - "print document.pdf" - searches all drives using find_file_anywhere()
    - "print prince" - searches for files containing "prince" in name
    
    Args:
        query: User's voice query containing file name
        
    Returns:
        str: Path to the file if found, None otherwise
    """
    try:
        query_lower = query.lower().strip()
        
        # Handle "print this file" - get current file from context
        if "this file" in query_lower or "current file" in query_lower:
            # Try to get from Eel (set by frontend)
            try:
                current_file = eel.getCurrentFilePath()()
                if current_file and os.path.exists(current_file):
                    return current_file
            except:
                pass
            
            # Fallback: ask user
            speak("Which file would you like to print?")
            return None
        
        # Handle named files (e.g., "print resume", "print cover letter")
        # Check for common file names without extensions
        named_files = ["resume", "cv", "cover letter", "coverletter", "invoice", "letter"]
        for file_name in named_files:
            if file_name in query_lower:
                file_path = getFilePathByName(file_name)
                if file_path:
                    return file_path
                else:
                    speak(f"{file_name} not found in settings. Please add it in Assistant Settings.")
                    return None
        
        # Extract file name from query
        # Remove "print" and common words, but keep the actual filename
        file_query = re.sub(r'\b(print|this|the|file|please|would|you|like|to|about)\b', '', query_lower).strip()
        
        # If query is empty or just whitespace, return None
        if not file_query or file_query == "":
            return None
        
        # Provide feedback that we're searching
        print(f"Searching for file: {file_query}")
        
        # Use comprehensive search across all drives
        try:
            file_path = find_file_anywhere(file_query, file_types=None)
            
            if file_path:
                print(f"Found file: {file_path}")
            else:
                print(f"File not found: {file_query}")
            
            return file_path
        except Exception as e:
            print(f"Error during file search: {e}")
            return None
        
    except Exception as e:
        print(f"Error finding file: {e}")
        return None


def find_file_to_open(query):
    """
    Find a file to open based on the query.
    Handles commands like "open file", "show file", "view file".
    Uses comprehensive search across all drives.
    
    Args:
        query: User's voice query containing file name
        
    Returns:
        str: Path to the file if found, None otherwise
    """
    try:
        query_lower = query.lower()
        
        # Handle "open this file" or "show this file"
        if "this file" in query_lower or "current file" in query_lower:
            # Try to get from Eel (set by frontend)
            try:
                if hasattr(eel, 'getCurrentFilePath'):
                    current_file = eel.getCurrentFilePath()()
                    if current_file and os.path.exists(current_file):
                        return current_file
            except:
                pass
            
            # Fallback: ask user
            speak("Which file would you like to open?")
            return None
        
        # Handle named files from database
        named_files = ["resume", "cv", "cover letter", "coverletter", "invoice", "letter"]
        for file_name in named_files:
            if file_name in query_lower:
                file_path = getFilePathByName(file_name)
                if file_path:
                    return file_path
        
        # Extract file name from query
        # Remove command words but keep the actual filename
        file_query = re.sub(r'\b(open|show|view|file|this|the|please|would|you|like|to)\b', '', query_lower).strip()
        
        if not file_query:
            return None
        
        print(f"Searching for file: '{file_query}'")
        
        # Try exact match first, then partial match
        # Search with common file extensions
        file_types_to_try = [
            None,  # Try all file types first
            ['.pdf', '.doc', '.docx', '.txt', '.xlsx', '.pptx'],  # Documents
            ['.jpg', '.jpeg', '.png', '.gif', '.bmp'],  # Images
            ['.mp4', '.avi', '.mov', '.mkv'],  # Videos
        ]
        
        for file_types in file_types_to_try:
            file_path = find_file_anywhere(file_query, file_types=file_types)
            if file_path:
                print(f"File found: {file_path}")
                return file_path
        
        # If not found, try searching for each word separately (for multi-word queries like "flow chart")
        words = file_query.split()
        if len(words) > 1:
            # Try searching for each word
            for word in words:
                if len(word) > 2:  # Skip very short words
                    file_path = find_file_anywhere(word, file_types=None)
                    if file_path:
                        print(f"File found by word '{word}': {file_path}")
                        return file_path
        
        print(f"File not found: '{file_query}'")
        return None
        
    except Exception as e:
        print(f"Error finding file to open: {e}")
        import traceback
        traceback.print_exc()
        return None


def openFile(file_path):
    """
    Open a file using Windows default application.
    Supports all file types (PDFs, documents, images, videos, code files, etc.).
    
    Args:
        file_path: Full path to the file to open
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        if not file_path:
            speak("No file specified")
            return False
        
        # Normalize path
        file_path = os.path.abspath(file_path)
        
        if not os.path.exists(file_path):
            speak(f"File not found: {os.path.basename(file_path)}")
            return False
        
        # Open file using Windows default application
        try:
            os.startfile(file_path)
            speak(f"Opening {os.path.basename(file_path)}")
            return True
        except PermissionError:
            speak(f"Access denied to {os.path.basename(file_path)}")
            return False
        except Exception as e:
            print(f"Error opening file: {e}")
            speak(f"Could not open {os.path.basename(file_path)}")
            return False
            
    except Exception as e:
        print(f"Error in openFile: {e}")
        speak("Error opening file")
        return False


# ==================== PRINTER FUNCTIONS ====================

# Try to import printer libraries
try:
    import win32print
    import win32api
    PRINTER_AVAILABLE = True
except ImportError:
    PRINTER_AVAILABLE = False


def get_default_printer():
    """
    Get the default printer name.
    
    Returns:
        str: Default printer name, or None if not available
    """
    try:
        if PRINTER_AVAILABLE:
            return win32print.GetDefaultPrinter()
        else:
            # Fallback: use PowerShell to get default printer
            result = subprocess.run(
                ['powershell', '-Command', 'Get-Printer | Where-Object {$_.Default -eq $true} | Select-Object -ExpandProperty Name'],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
            return None
    except Exception as e:
        print(f"Error getting default printer: {e}")
        return None


def print_file(file_path, printer_name=None, copies=1):
    """
    Print a file (PDF, DOC, DOCX, TXT, etc.) to the specified or default printer.
    
    Args:
        file_path: Path to the file to print
        printer_name: Name of the printer (uses default if None)
        copies: Number of copies to print (default: 1)
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        if not os.path.exists(file_path):
            speak(f"File not found: {file_path}")
            return False
        
        # Get printer name
        if not printer_name:
            printer_name = get_default_printer()
            if not printer_name:
                speak("No printer found. Please set up a default printer.")
                return False
        
        # Normalize file path
        file_path = os.path.abspath(file_path)
        file_ext = os.path.splitext(file_path)[1].lower()
        
        speak(f"Connecting to printer {printer_name}")
        time.sleep(0.5)
        speak("Starting print job")
        
        # Print based on file type
        if file_ext == '.pdf':
            # Print PDF using multiple methods with proper error checking
            print(f"[Print] Attempting to print PDF: {file_path}")
            success = False
            
            # Method 1: Try using Start-Process with Print verb (requires default PDF app)
            try:
                for i in range(copies):
                    result = subprocess.run(
                        ['powershell', '-Command', 
                         f'Start-Process -FilePath "{file_path}" -Verb Print -WindowStyle Hidden'],
                        timeout=30,
                        capture_output=True,
                        text=True
                    )
                    if result.returncode == 0:
                        print(f"[Print] Method 1 (Start-Process Print) succeeded for copy {i+1}")
                        success = True
                        if copies > 1 and i < copies - 1:
                            time.sleep(2)  # Wait between copies
                    else:
                        print(f"[Print] Method 1 failed (return code {result.returncode}): {result.stderr}")
                        raise Exception(f"Start-Process failed: {result.stderr}")
            except Exception as e:
                print(f"[Print] Method 1 error: {e}")
                success = False
            
            # Method 2: Use os.startfile with "print" verb (Windows-specific, more reliable)
            if not success:
                try:
                    print("[Print] Trying Method 2: os.startfile with print verb")
                    for i in range(copies):
                        os.startfile(file_path, "print")
                        print(f"[Print] Method 2 (os.startfile) executed for copy {i+1}")
                        success = True
                        if copies > 1 and i < copies - 1:
                            time.sleep(2)  # Wait between copies
                except Exception as e:
                    print(f"[Print] Method 2 error: {e}")
                    success = False
            
            # Method 3: Try using Adobe Reader directly if available
            if not success:
                try:
                    print("[Print] Trying Method 3: Adobe Reader direct print")
                    pdf_viewers = [
                        r"C:\Program Files\Adobe\Acrobat DC\Acrobat\Acrobat.exe",
                        r"C:\Program Files (x86)\Adobe\Acrobat Reader DC\Reader\Acrobat.exe",
                        r"C:\Program Files\Adobe\Acrobat Reader DC\Reader\Acrobat.exe",
                    ]
                    for viewer in pdf_viewers:
                        if os.path.exists(viewer):
                            print(f"[Print] Found PDF viewer: {viewer}")
                            for i in range(copies):
                                # Adobe Reader /t parameter prints directly
                                subprocess.Popen([viewer, "/t", file_path, printer_name or ""], 
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                                print(f"[Print] Method 3 (Adobe Reader) executed for copy {i+1}")
                                success = True
                                if copies > 1 and i < copies - 1:
                                    time.sleep(2)
                            if success:
                                break
                except Exception as e:
                    print(f"[Print] Method 3 error: {e}")
                    success = False
            
            # Method 4: Try opening with default app (user can print manually)
            if not success:
                try:
                    print("[Print] Trying Method 4: Open with default app (user can print manually)")
                    os.startfile(file_path)  # Opens in default viewer
                    print("[Print] Method 4: Opened PDF in default viewer - user can print manually")
                    try:
                        speak("I've opened the PDF. Please use the print option in the viewer to print it.")
                    except:
                        pass
                    # Don't return True here since we're not actually printing
                    return False
                except Exception as e:
                    print(f"[Print] Method 4 error: {e}")
            
            # Report result
            if success:
                try:
                    speak(f"Printing {copies} copy of PDF")
                except:
                    pass
                print(f"[Print] ✓ PDF printing initiated successfully")
                return True
            else:
                try:
                    speak("Could not print PDF automatically. Please ensure you have a PDF viewer installed and a default printer set up. I can open the PDF for you to print manually.")
                except:
                    pass
                print(f"[Print] ✗ All PDF printing methods failed")
                return False
        
        elif file_ext in ['.txt', '.doc', '.docx', '.rtf']:
            # Print text/document files
            try:
                if PRINTER_AVAILABLE:
                    win32api.ShellExecute(
                        0,
                        "print",
                        file_path,
                        f'/d:"{printer_name}"',
                        ".",
                        0
                    )
                    speak(f"Printing document on {printer_name}")
                    return True
                else:
                    for i in range(copies):
                        subprocess.run(['print', f'/d:{printer_name}', file_path], shell=True, timeout=30)
                        if copies > 1 and i < copies - 1:
                            time.sleep(1)
                    speak(f"Printing {copies} copy of document")
                    return True
            except Exception as e:
                print(f"Error printing document: {e}")
                speak("Could not print document")
                return False
        
        elif file_ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif']:
            # Print images with proper error checking
            print(f"[Print] Attempting to print image: {file_path}")
            success = False
            
            # Method 1: Try using Start-Process with Print verb
            try:
                for i in range(copies):
                    result = subprocess.run(
                        ['powershell', '-Command',
                         f'Start-Process -FilePath "{file_path}" -Verb Print -WindowStyle Hidden'],
                        timeout=30,
                        capture_output=True,
                        text=True
                    )
                    if result.returncode == 0:
                        print(f"[Print] Method 1 (Start-Process Print) succeeded for copy {i+1}")
                        success = True
                        if copies > 1 and i < copies - 1:
                            time.sleep(2)
                    else:
                        print(f"[Print] Method 1 failed (return code {result.returncode}): {result.stderr}")
                        raise Exception(f"Start-Process failed: {result.stderr}")
            except Exception as e:
                print(f"[Print] Method 1 error: {e}")
                success = False
            
            # Method 2: Use os.startfile with "print" verb
            if not success:
                try:
                    print("[Print] Trying Method 2: os.startfile with print verb")
                    for i in range(copies):
                        os.startfile(file_path, "print")
                        print(f"[Print] Method 2 (os.startfile) executed for copy {i+1}")
                        success = True
                        if copies > 1 and i < copies - 1:
                            time.sleep(2)
                except Exception as e:
                    print(f"[Print] Method 2 error: {e}")
                    success = False
            
            # Report result
            if success:
                try:
                    speak(f"Printing {copies} copy of image")
                except:
                    pass
                print(f"[Print] ✓ Image printing initiated successfully")
                return True
            else:
                try:
                    speak("Could not print image automatically. I can open it for you to print manually.")
                except:
                    pass
                print(f"[Print] ✗ All image printing methods failed")
                return False
        
        else:
            # Try generic print command
            try:
                subprocess.run(['print', file_path], shell=True, timeout=30)
                speak("Printing file")
                return True
            except Exception as e:
                print(f"Error printing file: {e}")
                speak(f"Could not print {file_ext} file")
                return False
                
    except Exception as e:
        print(f"Error in print_file: {e}")
        speak("Print error occurred")
        return False


@eel.expose
def printDocument(file_path=None, printer_name=None, copies=1):
    """
    Print a document via voice command or direct call.
    
    Args:
        file_path: Path to file to print (optional, will ask if not provided)
        printer_name: Printer name (optional, uses default)
        copies: Number of copies (default: 1)
        
    Returns:
        bool: True if successful
    """
    try:
        if file_path:
            return print_file(file_path, printer_name, copies)
        else:
            speak("Please specify which file to print")
            return False
    except Exception as e:
        print(f"Error in printDocument: {e}")
        speak("Could not print document")
        return False


# ==================== GOOGLE SERVICES FUNCTIONS ====================

def get_google_credentials():
    """
    Get authenticated Google credentials for all services.
    
    Returns:
        google.oauth2.credentials.Credentials: Credentials object, or None if not available
    """
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from engine.config import GOOGLE_CREDENTIALS_FILE, GOOGLE_TOKEN_FILE, GOOGLE_SCOPES
        
        creds = None
        # Get jarvis directory (go up 2 levels from engine/features.py to jarvis/)
        # engine/features.py -> engine/ -> jarvis/
        script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        credentials_path = os.path.join(script_dir, GOOGLE_CREDENTIALS_FILE)
        token_path = os.path.join(script_dir, GOOGLE_TOKEN_FILE)
        
        # Check if credentials file exists
        if not os.path.exists(credentials_path):
            print(f"Google credentials not found at {credentials_path}")
            return None
        
        # Load existing token
        if os.path.exists(token_path):
            creds = Credentials.from_authorized_user_file(token_path, GOOGLE_SCOPES)
        
        # If there are no (valid) credentials available, let the user log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(credentials_path, GOOGLE_SCOPES)
                creds = flow.run_local_server(port=0)
            
            # Save the credentials for the next run
            with open(token_path, 'w') as token:
                token.write(creds.to_json())
        
        return creds
    except Exception as e:
        print(f"Error getting Google credentials: {e}")
        import traceback
        traceback.print_exc()
        return None


def get_calendar_service():
    """
    Get authenticated Google Calendar service.
    
    Returns:
        googleapiclient.discovery.Resource: Calendar service object, or None if not available
    """
    try:
        from googleapiclient.discovery import build
        creds = get_google_credentials()
        if not creds:
            return None
        service = build('calendar', 'v3', credentials=creds)
        return service
    except Exception as e:
        print(f"Error getting calendar service: {e}")
        return None


def get_gmail_service():
    """
    Get authenticated Gmail service.
    
    Returns:
        googleapiclient.discovery.Resource: Gmail service object, or None if not available
    """
    try:
        from googleapiclient.discovery import build
        creds = get_google_credentials()
        if not creds:
            return None
        service = build('gmail', 'v1', credentials=creds)
        return service
    except Exception as e:
        print(f"Error getting Gmail service: {e}")
        return None


def get_unread_emails(limit=10):
    """
    Get unread emails from Gmail.
    
    Args:
        limit: Maximum number of emails to return
    
    Returns:
        list: List of email dictionaries
    """
    try:
        service = get_gmail_service()
        if not service:
            return []
        
        # Get unread messages
        results = service.users().messages().list(
            userId='me',
            q='is:unread',
            maxResults=limit
        ).execute()
        
        messages = results.get('messages', [])
        email_list = []
        
        for msg in messages:
            message = service.users().messages().get(userId='me', id=msg['id']).execute()
            
            # Extract headers
            headers = message['payload'].get('headers', [])
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
            date = next((h['value'] for h in headers if h['name'] == 'Date'), '')
            
            email_list.append({
                'id': msg['id'],
                'subject': subject,
                'from': sender,
                'date': date,
                'snippet': message.get('snippet', '')
            })
        
        return email_list
    except Exception as e:
        print(f"Error getting unread emails: {e}")
        import traceback
        traceback.print_exc()
        return []


def send_email(to, subject, body, attachments=None):
    """
    Send an email via Gmail.
    
    Args:
        to: Recipient email address
        subject: Email subject
        body: Email body (plain text or HTML)
        attachments: List of file paths (optional)
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        from email.mime.base import MIMEBase
        from email import encoders
        import base64
        
        service = get_gmail_service()
        if not service:
            return False
        
        message = MIMEMultipart()
        message['to'] = to
        message['subject'] = subject
        
        # Add body
        message.attach(MIMEText(body, 'plain'))
        
        # Add attachments if any
        if attachments:
            for file_path in attachments:
                if os.path.exists(file_path):
                    with open(file_path, 'rb') as f:
                        part = MIMEBase('application', 'octet-stream')
                        part.set_payload(f.read())
                        encoders.encode_base64(part)
                        part.add_header(
                            'Content-Disposition',
                            f'attachment; filename= {os.path.basename(file_path)}'
                        )
                        message.attach(part)
        
        # Encode message
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        
        # Send message
        send_message = service.users().messages().send(
            userId='me',
            body={'raw': raw_message}
        ).execute()
        
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        import traceback
        traceback.print_exc()
        return False


def get_drive_service():
    """
    Get authenticated Google Drive service.
    
    Returns:
        googleapiclient.discovery.Resource: Drive service object, or None if not available
    """
    try:
        from googleapiclient.discovery import build
        creds = get_google_credentials()
        if not creds:
            return None
        service = build('drive', 'v3', credentials=creds)
        return service
    except Exception as e:
        print(f"Error getting Drive service: {e}")
        return None


def get_sheets_service():
    """
    Get authenticated Google Sheets service.
    
    Returns:
        googleapiclient.discovery.Resource: Sheets service object, or None if not available
    """
    try:
        from googleapiclient.discovery import build
        creds = get_google_credentials()
        if not creds:
            return None
        service = build('sheets', 'v4', credentials=creds)
        return service
    except Exception as e:
        print(f"Error getting Sheets service: {e}")
        return None


def get_contacts_service():
    """
    Get authenticated Google Contacts service.
    
    Returns:
        googleapiclient.discovery.Resource: Contacts service object, or None if not available
    """
    try:
        from googleapiclient.discovery import build
        creds = get_google_credentials()
        if not creds:
            return None
        service = build('people', 'v1', credentials=creds)
        return service
    except Exception as e:
        print(f"Error getting Contacts service: {e}")
        return None


def get_google_contacts(limit=10):
    """
    Get Google Contacts.
    
    Args:
        limit: Maximum number of contacts to return (default: 10)
    
    Returns:
        list: List of contact dictionaries with name, emails, phones, or empty list if error
    """
    try:
        service = get_contacts_service()
        if not service:
            return []
        
        # Call the People API
        results = service.people().connections().list(
            resourceName='people/me',
            pageSize=limit,
            personFields='names,emailAddresses,phoneNumbers'
        ).execute()
        
        contacts = []
        connections = results.get('connections', [])
        
        for person in connections:
            contact = {
                'name': '',
                'emails': [],
                'phones': []
            }
            
            # Get name
            names = person.get('names', [])
            if names:
                contact['name'] = names[0].get('displayName', '')
            
            # Get emails
            emails = person.get('emailAddresses', [])
            contact['emails'] = [email.get('value', '') for email in emails]
            
            # Get phone numbers
            phones = person.get('phoneNumbers', [])
            contact['phones'] = [phone.get('value', '') for phone in phones]
            
            if contact['name']:  # Only add contacts with names
                contacts.append(contact)
        
        return contacts
    except Exception as e:
        print(f"Error getting Google Contacts: {e}")
        import traceback
        traceback.print_exc()
        return []


def search_google_contact(name):
    """
    Search for a contact in Google Contacts by name.
    
    Args:
        name: Name to search for (partial match supported)
    
    Returns:
        dict: Contact dictionary with name, emails, phones, or None if not found
    """
    try:
        service = get_contacts_service()
        if not service:
            return None
        
        # Search for contacts
        results = service.people().searchContacts(
            query=name,
            readMask='names,emailAddresses,phoneNumbers'
        ).execute()
        
        results_list = results.get('results', [])
        if not results_list:
            return None
        
        # Get the first matching contact
        person = results_list[0].get('person', {})
        if not person:
            return None
        
        contact = {
            'name': '',
            'emails': [],
            'phones': []
        }
        
        # Get name
        names = person.get('names', [])
        if names:
            contact['name'] = names[0].get('displayName', '')
        
        # Get emails
        emails = person.get('emailAddresses', [])
        contact['emails'] = [email.get('value', '') for email in emails]
        
        # Get phone numbers
        phones = person.get('phoneNumbers', [])
        contact['phones'] = [phone.get('value', '') for phone in phones]
        
        return contact if contact['name'] else None
    except Exception as e:
        print(f"Error searching Google Contact: {e}")
        import traceback
        traceback.print_exc()
        return None


def get_today_events():
    """
    Get today's calendar events from Google Calendar.
    
    Returns:
        list: List of event dictionaries, or empty list if error
    """
    try:
        service = get_calendar_service()
        if not service:
            return []
        
        # Get today's date range
        now = datetime.now()
        time_min = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat() + 'Z'
        time_max = now.replace(hour=23, minute=59, second=59, microsecond=999999).isoformat() + 'Z'
        
        # Call the Calendar API
        events_result = service.events().list(
            calendarId='primary',
            timeMin=time_min,
            timeMax=time_max,
            maxResults=10,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        return events
    except Exception as e:
        print(f"Error getting calendar events: {e}")
        return []


def get_upcoming_events(hours=24):
    """
    Get upcoming calendar events from Google Calendar.
    
    Args:
        hours: Number of hours to look ahead (default: 24)
    
    Returns:
        list: List of event dictionaries, or empty list if error
    """
    try:
        service = get_calendar_service()
        if not service:
            return []
        
        # Get time range
        now = datetime.now()
        time_min = now.isoformat() + 'Z'
        time_max = (now + timedelta(hours=hours)).isoformat() + 'Z'
        
        # Call the Calendar API
        events_result = service.events().list(
            calendarId='primary',
            timeMin=time_min,
            timeMax=time_max,
            maxResults=10,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        return events
    except Exception as e:
        print(f"Error getting upcoming events: {e}")
        return []


def format_calendar_response(events):
    """
    Format calendar events into a readable response.
    
    Args:
        events: List of event dictionaries from Google Calendar API
    
    Returns:
        str: Formatted string describing the events
    """
    if not events:
        return "You have no events scheduled."
    
    if len(events) == 1:
        event = events[0]
        start = event['start'].get('dateTime', event['start'].get('date'))
        start_time = datetime.fromisoformat(start.replace('Z', '+00:00'))
        time_str = start_time.strftime('%I:%M %p')
        return f"You have one event: {event.get('summary', 'No title')} at {time_str}."
    
    response = f"You have {len(events)} events: "
    event_list = []
    for event in events[:5]:  # Limit to 5 events
        start = event['start'].get('dateTime', event['start'].get('date'))
        start_time = datetime.fromisoformat(start.replace('Z', '+00:00'))
        time_str = start_time.strftime('%I:%M %p')
        title = event.get('summary', 'No title')
        event_list.append(f"{title} at {time_str}")
    
    response += ", ".join(event_list)
    if len(events) > 5:
        response += f", and {len(events) - 5} more."
    else:
        response += "."
    
    return response


def handle_calendar_query(query):
    """
    Handle calendar-related queries and return appropriate response.
    
    Args:
        query: User's query about calendar
    
    Returns:
        str: Response about calendar events, or None if not a calendar query
    """
    try:
        query_lower = query.lower()
        
        # Check if it's a calendar query
        calendar_keywords = ['calendar', 'schedule', 'meeting', 'event', 'appointment', 'today', 'upcoming']
        if not any(keyword in query_lower for keyword in calendar_keywords):
            return None
        
        # Try to get calendar service first
        service = get_calendar_service()
        if not service:
            return "I couldn't connect to your Google Calendar. Please make sure credentials.json is set up and you've authenticated."
        
        # Get appropriate events
        if 'today' in query_lower:
            events = get_today_events()
        else:
            events = get_upcoming_events(hours=24)
        
        if events:
            return format_calendar_response(events)
        else:
            if 'today' in query_lower:
                return "You have no events scheduled for today."
            else:
                return "You have no upcoming events scheduled."
    except Exception as e:
        print(f"Error in handle_calendar_query: {e}")
        import traceback
        traceback.print_exc()
        return f"I encountered an error checking your calendar: {str(e)}"


def parse_date_time(date_str, time_str):
    """
    Parse date and time strings into datetime object.
    
    Args:
        date_str: Date string (e.g., "tomorrow", "2024-12-10", "10th December")
        time_str: Time string (e.g., "3 PM", "15:00", "3:30 PM")
    
    Returns:
        datetime: Parsed datetime object
    """
    try:
        from datetime import datetime, timedelta
        import re
        
        now = datetime.now()
        
        # Parse date
        date_lower = date_str.lower() if date_str else ""
        if "today" in date_lower:
            event_date = now.date()
        elif "tomorrow" in date_lower:
            event_date = (now + timedelta(days=1)).date()
        elif "day after tomorrow" in date_lower or "day after" in date_lower:
            event_date = (now + timedelta(days=2)).date()
        else:
            # Try to parse date string
            try:
                # Try YYYY-MM-DD format
                event_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            except:
                try:
                    # Try DD-MM-YYYY format
                    event_date = datetime.strptime(date_str, "%d-%m-%Y").date()
                except:
                    try:
                        # Try DD/MM/YYYY format
                        event_date = datetime.strptime(date_str, "%d/%m/%Y").date()
                    except:
                        # Default to today
                        event_date = now.date()
        
        # Parse time
        time_lower = time_str.lower() if time_str else ""
        
        # Extract hour and minute
        hour = None
        minute = 0
        
        # Check for AM/PM
        is_pm = "pm" in time_lower or "p.m" in time_lower
        is_am = "am" in time_lower or "a.m" in time_lower
        
        # Extract numbers
        numbers = re.findall(r'\d+', time_str)
        if numbers:
            hour = int(numbers[0])
            if len(numbers) > 1:
                minute = int(numbers[1])
            
            # Convert to 24-hour format
            if is_pm and hour < 12:
                hour += 12
            elif is_am and hour == 12:
                hour = 0
        else:
            # Default to current time + 1 hour
            hour = (now.hour + 1) % 24
            minute = now.minute
        
        # Create datetime
        event_datetime = datetime.combine(event_date, datetime.min.time().replace(hour=hour, minute=minute))
        
        return event_datetime
    except Exception as e:
        print(f"Error parsing date/time: {e}")
        # Default to tomorrow at 3 PM
        from datetime import datetime, timedelta
        now = datetime.now()
        return datetime.now() + timedelta(days=1, hours=15-now.hour)


def create_calendar_event(title, start_time, end_time=None, description=None, attendees=None):
    """
    Create a calendar event.
    
    Args:
        title: Event title
        start_time: Start time (datetime object)
        end_time: End time (datetime object, optional)
        description: Event description (optional)
        attendees: List of email addresses (optional)
    
    Returns:
        dict: Created event, or None if error
    """
    try:
        service = get_calendar_service()
        if not service:
            return None
        
        from datetime import timedelta
        
        # Set end_time (default: 1 hour after start)
        if not end_time:
            end_time = start_time + timedelta(hours=1)
        
        # Format for API (use local timezone)
        local_tz = datetime.now().astimezone().tzinfo
        start_iso = start_time.replace(tzinfo=local_tz).isoformat()
        end_iso = end_time.replace(tzinfo=local_tz).isoformat()
        
        event = {
            'summary': title,
            'start': {
                'dateTime': start_iso,
                'timeZone': str(local_tz),
            },
            'end': {
                'dateTime': end_iso,
                'timeZone': str(local_tz),
            },
        }
        
        if description:
            event['description'] = description
        
        if attendees:
            event['attendees'] = [{'email': email} for email in attendees]
        
        created_event = service.events().insert(calendarId='primary', body=event).execute()
        return created_event
    except Exception as e:
        print(f"Error creating calendar event: {e}")
        import traceback
        traceback.print_exc()
        return None


def find_calendar_event_by_title(title, start_date=None):
    """
    Find a calendar event by title.
    
    Args:
        title: Event title to search for
        start_date: Optional date to narrow search
    
    Returns:
        dict: Event dictionary, or None if not found
    """
    try:
        service = get_calendar_service()
        if not service:
            return None
        
        # Get events from today or specified date
        if start_date:
            time_min = start_date.isoformat() + 'Z'
            time_max = (start_date + timedelta(days=1)).isoformat() + 'Z'
        else:
            now = datetime.now()
            time_min = now.isoformat() + 'Z'
            time_max = (now + timedelta(days=30)).isoformat() + 'Z'
        
        events_result = service.events().list(
            calendarId='primary',
            timeMin=time_min,
            timeMax=time_max,
            maxResults=50,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        # Search for matching title
        title_lower = title.lower()
        for event in events:
            event_title = event.get('summary', '').lower()
            if title_lower in event_title or event_title in title_lower:
                return event
        
        return None
    except Exception as e:
        print(f"Error finding calendar event: {e}")
        return None


def reschedule_calendar_event(event_id, new_start_time, new_end_time=None):
    """
    Reschedule a calendar event.
    
    Args:
        event_id: ID of the event to reschedule
        new_start_time: New start time (datetime)
        new_end_time: New end time (datetime, optional)
    
    Returns:
        dict: Updated event, or None if error
    """
    try:
        service = get_calendar_service()
        if not service:
            return None
        
        # Get existing event
        event = service.events().get(calendarId='primary', eventId=event_id).execute()
        
        # Set end_time (default: 1 hour after start)
        if not new_end_time:
            new_end_time = new_start_time + timedelta(hours=1)
        
        # Update event times
        local_tz = datetime.now().astimezone().tzinfo
        event['start'] = {
            'dateTime': new_start_time.replace(tzinfo=local_tz).isoformat(),
            'timeZone': str(local_tz),
        }
        event['end'] = {
            'dateTime': new_end_time.replace(tzinfo=local_tz).isoformat(),
            'timeZone': str(local_tz),
        }
        
        # Update event
        updated_event = service.events().update(
            calendarId='primary',
            eventId=event_id,
            body=event
        ).execute()
        
        return updated_event
    except Exception as e:
        print(f"Error rescheduling calendar event: {e}")
        import traceback
        traceback.print_exc()
        return None


def delete_calendar_event(event_id):
    """
    Delete a calendar event.
    
    Args:
        event_id: ID of the event to delete
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        service = get_calendar_service()
        if not service:
            return False
        
        service.events().delete(calendarId='primary', eventId=event_id).execute()
        return True
    except Exception as e:
        print(f"Error deleting calendar event: {e}")
        return False


# ==================== SCHEDULER FUNCTIONS ====================

def checkUpcomingMeetings():
    """
    Check for upcoming meetings and send notifications.
    This function runs in a background thread.
    """
    try:
        # Use a separate connection for thread safety
        thread_con = sqlite3.connect("jarvis.db", check_same_thread=False)
        thread_cursor = thread_con.cursor()
        
        # Get current time
        now = datetime.now()
        
        # Check for meetings in the next 15 minutes
        future_time = now + timedelta(minutes=15)
        
        # Query schedules table (assuming it exists)
        try:
            thread_cursor.execute("""
                SELECT title, date, time, description 
                FROM schedules 
                WHERE date = ? AND time BETWEEN ? AND ?
            """, (now.strftime("%Y-%m-%d"), now.strftime("%H:%M"), future_time.strftime("%H:%M")))
            
            meetings = thread_cursor.fetchall()
            
            for meeting in meetings:
                title, date, meeting_time, description = meeting
                speak(f"Reminder: You have a meeting '{title}' at {meeting_time}")
                time.sleep(1)
                
                # Send desktop notification
                try:
                    from plyer import notification
                    notification.notify(
                        title="Meeting Reminder",
                        message=f"{title} at {meeting_time}",
                        timeout=10
                    )
                except:
                    pass
        except sqlite3.OperationalError:
            # Table doesn't exist yet, that's okay
            pass
        
        thread_con.close()
    except Exception as e:
        print(f"Error checking upcoming meetings: {e}")


# ==================== EMAIL FUNCTIONS ====================

def checkNewEmails():
    """
    Check for new emails and notify the user.
    This function runs in a background thread.
    """
    try:
        print("[Email Checker] Starting email check...")
        # Use a separate connection for thread safety
        thread_con = sqlite3.connect("jarvis.db", check_same_thread=False)
        thread_cursor = thread_con.cursor()
        
        # Create table for tracking notified emails if it doesn't exist
        try:
            thread_cursor.execute("""
                CREATE TABLE IF NOT EXISTS notified_emails(
                    email_id VARCHAR(255) PRIMARY KEY,
                    notified_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            thread_con.commit()
            print("[Email Checker] Database table ready")
        except Exception as e:
            print(f"[Email Checker] Error creating notified_emails table: {e}")
            import traceback
            traceback.print_exc()
        
        # Get list of already notified email IDs
        try:
            thread_cursor.execute("SELECT email_id FROM notified_emails")
            notified_ids = {row[0] for row in thread_cursor.fetchall()}
            print(f"[Email Checker] Already notified {len(notified_ids)} emails")
        except Exception as e:
            print(f"[Email Checker] Error getting notified IDs: {e}")
            import traceback
            traceback.print_exc()
            notified_ids = set()
        
        # Check if Gmail credentials are available
        try:
            credentials_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'credentials.json')
            token_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'token.json')
            
            if not os.path.exists(credentials_path):
                print("[Email Checker] ⚠ Gmail credentials.json not found. Email checking disabled.")
                print(f"[Email Checker] Expected location: {credentials_path}")
                thread_con.close()
                return
            
            if not os.path.exists(token_path):
                print("[Email Checker] ⚠ Gmail token.json not found. Please authenticate first.")
                print(f"[Email Checker] Expected location: {token_path}")
                thread_con.close()
                return
                
            print("[Email Checker] ✓ Gmail credentials found, proceeding...")
        except Exception as e:
            print(f"[Email Checker] Error checking credentials: {e}")
            thread_con.close()
            return
        
        # Try to check Gmail (if credentials are set up)
        try:
            print("[Email Checker] Fetching unread emails from Gmail...")
            unread_emails = get_unread_emails(limit=10)
            
            if unread_emails is None:
                print("[Email Checker] ⚠ No unread emails returned (authentication may be required)")
                print("[Email Checker] Run test_auth.py to re-authenticate if needed")
                thread_con.close()
                return
            
            print(f"[Email Checker] ✓ Found {len(unread_emails)} unread emails")
            
            if unread_emails:
                new_emails = [email for email in unread_emails if email.get('id') and email['id'] not in notified_ids]
                print(f"Found {len(new_emails)} new emails to notify")
                
                if new_emails:
                    for email in new_emails:
                        # Extract sender name (before <email>)
                        sender = email.get('from', 'Unknown')
                        if '<' in sender:
                            sender_name = sender.split('<')[0].strip()
                            sender_email = sender.split('<')[1].replace('>', '').strip()
                        else:
                            sender_name = sender
                            sender_email = sender
                        
                        subject = email.get('subject', 'No subject')
                        email_id = email.get('id', '')
                        
                        print(f"New email: From {sender_name}, Subject: {subject}")
                        
                        # Send desktop notification - try multiple methods
                        notification_sent = False
                        
                        # Prepare safe strings for notifications (truncate and sanitize)
                        # Windows notification API has 64-char limit for title fields
                        MAX_TITLE_LENGTH = 60  # Leave room for "📧 New Email from " prefix
                        MAX_MESSAGE_LENGTH = 200  # Reasonable limit for message
                        
                        # Truncate sender name if too long
                        safe_sender_short = sender_name[:MAX_TITLE_LENGTH] if len(sender_name) > MAX_TITLE_LENGTH else sender_name
                        # Truncate subject if too long
                        safe_subject_short = subject[:MAX_MESSAGE_LENGTH] if len(subject) > MAX_MESSAGE_LENGTH else subject
                        
                        # Method 1: Windows PowerShell notification (built-in, most reliable)
                        if not notification_sent:
                            try:
                                # Use PowerShell's built-in escaping for strings
                                # Create a PowerShell script that properly handles special characters
                                ps_script = f'''
$ErrorActionPreference = "Stop"
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$textNodes = $template.GetElementsByTagName("text")
$senderText = @"
{safe_sender_short.replace('"', '`"').replace('$', '`$').replace('`', '``')}
"@
$subjectText = @"
{safe_subject_short.replace('"', '`"').replace('$', '`$').replace('`', '``')}
"@
$textNodes.Item(0).AppendChild($template.CreateTextNode("📧 New Email from " + $senderText)) | Out-Null
$textNodes.Item(1).AppendChild($template.CreateTextNode($subjectText)) | Out-Null
$toast = [Windows.UI.Notifications.ToastNotification]::new($template)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Jarvis Assistant").Show($toast)
                                '''
                                result = subprocess.run(['powershell', '-Command', ps_script], 
                                                       capture_output=True, timeout=5, text=True)
                                if result.returncode == 0:
                                    notification_sent = True
                                    print(f"[Email Checker] ✓ PowerShell notification sent for email from {sender_name}")
                                else:
                                    print(f"[Email Checker] PowerShell notification failed: {result.stderr}")
                            except Exception as e:
                                print(f"[Email Checker] PowerShell notification error: {e}")
                                import traceback
                                traceback.print_exc()
                        
                        # Method 2: plyer (cross-platform)
                        if not notification_sent:
                            try:
                                from plyer import notification
                                # Truncate title to 64 chars max (Windows API limit)
                                title_text = "📧 New Email from " + safe_sender_short
                                if len(title_text) > 64:
                                    # Truncate further to fit
                                    max_sender_len = 64 - len("📧 New Email from ")
                                    title_text = "📧 New Email from " + safe_sender_short[:max_sender_len]
                                
                                notification.notify(
                                    title=title_text,
                                    message=f"Subject: {safe_subject_short}",
                                    timeout=20,
                                    app_name="Jarvis Assistant"
                                )
                                notification_sent = True
                                print(f"[Email Checker] ✓ Desktop notification sent (plyer) for email from {sender_name}")
                            except ImportError:
                                print("[Email Checker] plyer not available, trying alternative...")
                            except Exception as e:
                                print(f"[Email Checker] plyer notification failed: {e}")
                                import traceback
                                traceback.print_exc()
                        
                        # Method 3: Windows toast notification (win10toast)
                        if not notification_sent:
                            try:
                                import win10toast
                                toaster = win10toast.ToastNotifier()
                                toaster.show_toast(
                                    "📧 New Email",
                                    f"From: {sender_name}\nSubject: {subject}",
                                    duration=20,
                                    threaded=True
                                )
                                notification_sent = True
                                print(f"[Email Checker] ✓ Windows toast notification sent for email from {sender_name}")
                            except ImportError:
                                print("[Email Checker] win10toast not available, trying alternative...")
                            except Exception as e:
                                print(f"[Email Checker] win10toast notification failed: {e}")
                                import traceback
                                traceback.print_exc()
                        
                        # Method 4: Simple print if all else fails (at least log it)
                        if not notification_sent:
                            print(f"[Email Checker] ⚠ Could not send desktop notification (all methods failed)")
                            print(f"[Email Checker]    Email: From {sender_name}, Subject: {subject}")
                            print(f"[Email Checker]    Install plyer or win10toast for notifications: pip install plyer win10toast")
                        
                        # Mark as notified
                        if email_id:
                            try:
                                thread_cursor.execute("""
                                    INSERT OR IGNORE INTO notified_emails (email_id) 
                                    VALUES (?)
                                """, (email_id,))
                                thread_con.commit()
                                print(f"Marked email {email_id} as notified")
                            except Exception as e:
                                print(f"Error marking email as notified: {e}")
                        
                        # Speak notification (only for first new email to avoid spam)
                        if new_emails.index(email) == 0:
                            try:
                                notification_text = f"You have {len(new_emails)} new email{'s' if len(new_emails) > 1 else ''}. Latest from {sender_name}: {subject}"
                                print(f"Speaking notification: {notification_text}")
                                speak(notification_text)
                            except Exception as e:
                                print(f"Error speaking notification: {e}")
                else:
                    print("No new emails to notify (all already notified)")
            else:
                print("No unread emails found")
        except Exception as e:
            print(f"[Email Checker] ✗ Error checking Gmail: {e}")
            import traceback
            traceback.print_exc()
            # Don't close connection here, let finally block handle it
        
        thread_con.close()
        print("[Email Checker] Email check completed")
    except Exception as e:
        print(f"[Email Checker] ✗ Critical error checking new emails: {e}")
        import traceback
        traceback.print_exc()


@eel.expose
def test_email_notifications():
    """Test function to manually check emails and send notifications"""
    print("Manual email check triggered")
    checkNewEmails()
    return "Email check completed"


# ==================== PROACTIVE CONVERSATION ====================

def start_proactive_conversation():
    """
    Make the assistant initiate conversations like a friend.
    This runs in a background thread and randomly initiates conversations.
    """
    def proactive_loop():
        import random
        while True:
            try:
                # Wait 30-60 minutes before initiating conversation
                wait_time = random.randint(1800, 3600)  # 30-60 minutes
                time.sleep(wait_time)
                
                current_hour = datetime.now().hour
                
                # Morning greetings (6 AM - 12 PM)
                if 6 <= current_hour < 12:
                    greetings = [
                        "Good morning! How are you doing today?",
                        "Morning! Ready for the day?",
                        "Hey! How's your morning going?",
                        "Good morning! What's on your agenda today?"
                    ]
                # Afternoon (12 PM - 5 PM)
                elif 12 <= current_hour < 17:
                    greetings = [
                        "Hey! How's your day going?",
                        "Afternoon! What's up?",
                        "Hi there! How are things?",
                        "Hey! How's everything?"
                    ]
                # Evening (5 PM - 10 PM)
                elif 17 <= current_hour < 22:
                    greetings = [
                        "Evening! How was your day?",
                        "Hey! How did everything go today?",
                        "Evening! What's happening?",
                        "Hey! How was your day?"
                    ]
                # Late night (10 PM - 6 AM)
                else:
                    greetings = [
                        "Hey! Still up?",
                        "Late night! What's going on?",
                        "Hi! How are you?"
                    ]
                
                greeting = random.choice(greetings)
                try:
                    speak(greeting)
                except:
                    pass
            except Exception as e:
                print(f"Error in proactive conversation: {e}")
                time.sleep(300)  # Wait 5 minutes before retrying
    
    # Start the proactive conversation thread
    proactive_thread = threading.Thread(target=proactive_loop, daemon=True, name="ProactiveConversation")
    proactive_thread.start()
    print("Proactive conversation thread started")


# ==================== SYSTEM MONITORING ====================

def get_system_status():
    """
    Get comprehensive system status (CPU, RAM, Disk).
    
    Returns:
        dict: Dictionary containing CPU, RAM, and disk usage information
    """
    try:
        import psutil
        
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()
        
        # RAM usage
        memory = psutil.virtual_memory()
        ram_percent = memory.percent
        ram_used_gb = memory.used / (1024**3)
        ram_total_gb = memory.total / (1024**3)
        ram_available_gb = memory.available / (1024**3)
        
        # Disk usage (C: drive)
        disk = psutil.disk_usage('C:')
        disk_percent = disk.percent
        disk_free_gb = disk.free / (1024**3)
        disk_total_gb = disk.total / (1024**3)
        disk_used_gb = disk.used / (1024**3)
        
        status = {
            'cpu': {
                'percent': cpu_percent,
                'count': cpu_count,
                'frequency_mhz': cpu_freq.current if cpu_freq else None
            },
            'ram': {
                'percent': ram_percent,
                'used_gb': round(ram_used_gb, 2),
                'total_gb': round(ram_total_gb, 2),
                'available_gb': round(ram_available_gb, 2)
            },
            'disk': {
                'percent': disk_percent,
                'free_gb': round(disk_free_gb, 2),
                'total_gb': round(disk_total_gb, 2),
                'used_gb': round(disk_used_gb, 2)
            }
        }
        
        return status
    except Exception as e:
        print(f"Error getting system status: {e}")
        return None


def check_cpu_usage():
    """
    Get current CPU usage percentage.
    
    Returns:
        float: CPU usage percentage
    """
    try:
        import psutil
        cpu_percent = psutil.cpu_percent(interval=1)
        return cpu_percent
    except Exception as e:
        print(f"Error checking CPU usage: {e}")
        return None


def check_ram_usage():
    """
    Get current RAM usage.
    
    Returns:
        dict: Dictionary with RAM usage details
    """
    try:
        import psutil
        memory = psutil.virtual_memory()
        return {
            'percent': memory.percent,
            'used_gb': round(memory.used / (1024**3), 2),
            'total_gb': round(memory.total / (1024**3), 2),
            'available_gb': round(memory.available / (1024**3), 2)
        }
    except Exception as e:
        print(f"Error checking RAM usage: {e}")
        return None


def check_disk_usage(drive='C:'):
    """
    Get disk usage for a specific drive.
    
    Args:
        drive: Drive letter (e.g., 'C:', 'D:')
    
    Returns:
        dict: Dictionary with disk usage details
    """
    try:
        import psutil
        disk = psutil.disk_usage(drive)
        return {
            'drive': drive,
            'percent': disk.percent,
            'free_gb': round(disk.free / (1024**3), 2),
            'total_gb': round(disk.total / (1024**3), 2),
            'used_gb': round(disk.used / (1024**3), 2)
        }
    except Exception as e:
        print(f"Error checking disk usage: {e}")
        return None


def format_system_status(status):
    """
    Format system status into a readable string.
    
    Args:
        status: Dictionary from get_system_status()
    
    Returns:
        str: Formatted status message
    """
    if not status:
        return "Unable to get system status."
    
    cpu = status['cpu']
    ram = status['ram']
    disk = status['disk']
    
    message = f"System status: CPU usage is {cpu['percent']:.1f} percent. "
    message += f"RAM usage is {ram['percent']:.1f} percent, {ram['used_gb']} gigabytes used out of {ram['total_gb']} gigabytes. "
    message += f"Disk usage is {disk['percent']:.1f} percent, {disk['free_gb']} gigabytes free out of {disk['total_gb']} gigabytes."
    
    return message


# ==================== POWER MANAGEMENT ====================

def shutdown_computer(delay=60, cancel=False):
    """
    Shutdown the computer with optional delay.
    
    Args:
        delay: Delay in seconds before shutdown (default: 60)
        cancel: If True, cancel pending shutdown
    
    Returns:
        bool: True if successful
    """
    try:
        if cancel:
            subprocess.run(['shutdown', '/a'], shell=True, check=False)
            speak("Shutdown cancelled")
            return True
        
        if delay <= 0:
            delay = 0
        
        subprocess.run(['shutdown', '/s', '/t', str(delay)], shell=True, check=False)
        if delay == 0:
            speak("Shutting down now")
        else:
            speak(f"Computer will shutdown in {delay} seconds")
        return True
    except Exception as e:
        print(f"Error shutting down: {e}")
        speak("Failed to shutdown computer")
        return False


def restart_computer(delay=60, cancel=False):
    """
    Restart the computer with optional delay.
    
    Args:
        delay: Delay in seconds before restart (default: 60)
        cancel: If True, cancel pending restart
    
    Returns:
        bool: True if successful
    """
    try:
        if cancel:
            subprocess.run(['shutdown', '/a'], shell=True, check=False)
            speak("Restart cancelled")
            return True
        
        if delay <= 0:
            delay = 0
        
        subprocess.run(['shutdown', '/r', '/t', str(delay)], shell=True, check=False)
        if delay == 0:
            speak("Restarting now")
        else:
            speak(f"Computer will restart in {delay} seconds")
        return True
    except Exception as e:
        print(f"Error restarting: {e}")
        speak("Failed to restart computer")
        return False


def sleep_computer():
    """
    Put the computer to sleep.
    
    Returns:
        bool: True if successful
    """
    try:
        os.system('rundll32.exe powrprof.dll,SetSuspendState 0,1,0')
        speak("Putting computer to sleep")
        return True
    except Exception as e:
        print(f"Error putting computer to sleep: {e}")
        speak("Failed to put computer to sleep")
        return False


def hibernate_computer():
    """
    Hibernate the computer.
    
    Returns:
        bool: True if successful
    """
    try:
        os.system('rundll32.exe powrprof.dll,SetSuspendState 1,1,0')
        speak("Hibernating computer")
        return True
    except Exception as e:
        print(f"Error hibernating computer: {e}")
        speak("Failed to hibernate computer")
        return False


def cancel_shutdown():
    """
    Cancel a pending shutdown or restart.
    
    Returns:
        bool: True if successful
    """
    try:
        subprocess.run(['shutdown', '/a'], shell=True, check=False)
        speak("Shutdown cancelled")
        return True
    except Exception as e:
        print(f"Error cancelling shutdown: {e}")
        return False


# ==================== PROCESS MANAGEMENT ====================

def list_processes(limit=20):
    """
    List running processes.
    
    Args:
        limit: Maximum number of processes to return
    
    Returns:
        list: List of process dictionaries
    """
    try:
        import psutil
        processes = []
        
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
            try:
                proc_info = proc.info
                proc_info['memory_mb'] = round(proc.memory_info().rss / (1024**2), 2)
                processes.append(proc_info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        # Sort by CPU usage
        processes.sort(key=lambda x: x.get('cpu_percent', 0), reverse=True)
        
        return processes[:limit]
    except Exception as e:
        print(f"Error listing processes: {e}")
        return []


def find_process(process_name):
    """
    Find processes by name.
    
    Args:
        process_name: Name or partial name of the process
    
    Returns:
        list: List of matching processes
    """
    try:
        import psutil
        matching_processes = []
        process_name_lower = process_name.lower()
        
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                if process_name_lower in proc.info['name'].lower():
                    proc_info = proc.info.copy()
                    proc_info['memory_mb'] = round(proc.memory_info().rss / (1024**2), 2)
                    proc_info['cpu_percent'] = proc.cpu_percent(interval=0.1)
                    matching_processes.append(proc_info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        return matching_processes
    except Exception as e:
        print(f"Error finding process: {e}")
        return []


def kill_process(process_name, force=False):
    """
    Kill process by name.
    
    Args:
        process_name: Name of the process to kill
        force: If True, force kill the process
    
    Returns:
        bool: True if successful
    """
    try:
        import psutil
        killed_count = 0
        
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                if process_name.lower() in proc.info['name'].lower():
                    if force:
                        proc.kill()
                    else:
                        proc.terminate()
                    killed_count += 1
                    speak(f"Terminated {proc.info['name']}")
            except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                print(f"Error killing process {proc.info.get('name', 'unknown')}: {e}")
        
        if killed_count == 0:
            speak(f"No process named {process_name} found")
            return False
        
        return True
    except Exception as e:
        print(f"Error killing process: {e}")
        speak(f"Failed to kill process {process_name}")
        return False


def get_top_processes(limit=10, sort_by='cpu'):
    """
    Get top processes by CPU or memory usage.
    
    Args:
        limit: Number of processes to return
        sort_by: 'cpu' or 'memory'
    
    Returns:
        list: List of top processes
    """
    try:
        import psutil
        processes = []
        
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                proc_info = {
                    'pid': proc.pid,
                    'name': proc.name(),
                    'cpu_percent': proc.cpu_percent(interval=0.1),
                    'memory_percent': proc.memory_percent(),
                    'memory_mb': round(proc.memory_info().rss / (1024**2), 2)
                }
                processes.append(proc_info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        # Sort by specified metric
        if sort_by == 'cpu':
            processes.sort(key=lambda x: x['cpu_percent'], reverse=True)
        else:
            processes.sort(key=lambda x: x['memory_percent'], reverse=True)
        
        return processes[:limit]
    except Exception as e:
        print(f"Error getting top processes: {e}")
        return []


def format_process_list(processes):
    """
    Format process list into a readable string.
    
    Args:
        processes: List of process dictionaries
    
    Returns:
        str: Formatted process list
    """
    if not processes:
        return "No processes found."
    
    message = f"Found {len(processes)} processes. "
    top_5 = processes[:5]
    for proc in top_5:
        name = proc.get('name', 'Unknown')
        cpu = proc.get('cpu_percent', 0)
        message += f"{name} using {cpu:.1f} percent CPU. "
    
    if len(processes) > 5:
        message += f"And {len(processes) - 5} more processes."
    
    return message


# ==================== NETWORK MANAGEMENT ====================

def get_network_status():
    """
    Get network interface status and statistics.
    
    Returns:
        dict: Network status information
    """
    try:
        import psutil
        
        # Network I/O statistics
        net_io = psutil.net_io_counters()
        bytes_sent = net_io.bytes_sent / (1024**2)  # MB
        bytes_recv = net_io.bytes_recv / (1024**2)  # MB
        
        # Network interfaces
        interfaces = psutil.net_if_addrs()
        interface_stats = psutil.net_if_stats()
        
        active_interfaces = []
        for interface_name, addrs in interfaces.items():
            stats = interface_stats.get(interface_name)
            if stats and stats.isup:
                active_interfaces.append({
                    'name': interface_name,
                    'isup': stats.isup,
                    'speed': stats.speed
                })
        
        return {
            'bytes_sent_mb': round(bytes_sent, 2),
            'bytes_recv_mb': round(bytes_recv, 2),
            'active_interfaces': active_interfaces
        }
    except Exception as e:
        print(f"Error getting network status: {e}")
        return None


def toggle_wifi(enabled=True):
    """
    Enable or disable WiFi adapter.
    
    Args:
        enabled: True to enable, False to disable
    
    Returns:
        bool: True if successful
    """
    try:
        if enabled:
            subprocess.run(['netsh', 'interface', 'set', 'interface', 'Wi-Fi', 'admin=enable'], 
                         shell=True, check=False, capture_output=True)
            speak("WiFi enabled")
        else:
            subprocess.run(['netsh', 'interface', 'set', 'interface', 'Wi-Fi', 'admin=disable'], 
                         shell=True, check=False, capture_output=True)
            speak("WiFi disabled")
        return True
    except Exception as e:
        print(f"Error toggling WiFi: {e}")
        speak("Failed to toggle WiFi")
        return False


def check_internet_connection(host='8.8.8.8', timeout=3):
    """
    Check if internet connection is available.
    
    Args:
        host: Host to ping (default: Google DNS)
        timeout: Timeout in seconds
    
    Returns:
        bool: True if internet is available
    """
    try:
        import socket
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, 53))
        return True
    except Exception as e:
        return False


def get_ip_address():
    """
    Get local IP address.
    
    Returns:
        str: IP address or None
    """
    try:
        import socket
        hostname = socket.gethostname()
        ip_address = socket.gethostbyname(hostname)
        return ip_address
    except Exception as e:
        print(f"Error getting IP address: {e}")
        return None


def ping_host(host='google.com', count=4):
    """
    Ping a host and return results.
    
    Args:
        host: Host to ping
        count: Number of ping packets
    
    Returns:
        bool: True if ping successful
    """
    try:
        result = subprocess.run(['ping', host, '-n', str(count)], 
                              shell=True, capture_output=True, text=True, timeout=10)
        return result.returncode == 0
    except Exception as e:
        print(f"Error pinging host: {e}")
        return False


# ==================== SYSTEM MAINTENANCE ====================

def clean_temp_files():
    """
    Clean temporary files from common temp directories.
    
    Returns:
        dict: Cleanup results
    """
    try:
        import shutil
        
        temp_dirs = [
            os.path.join(os.environ.get('TEMP', ''), '*'),
            os.path.join(os.environ.get('TMP', ''), '*'),
            os.path.join(os.path.expanduser('~'), 'AppData', 'Local', 'Temp', '*')
        ]
        
        total_size = 0
        files_deleted = 0
        
        for temp_pattern in temp_dirs:
            if '*' in temp_pattern:
                temp_dir = os.path.dirname(temp_pattern)
                if os.path.exists(temp_dir):
                    for item in os.listdir(temp_dir):
                        item_path = os.path.join(temp_dir, item)
                        try:
                            if os.path.isfile(item_path):
                                size = os.path.getsize(item_path)
                                os.remove(item_path)
                                total_size += size
                                files_deleted += 1
                            elif os.path.isdir(item_path):
                                size = sum(os.path.getsize(os.path.join(dirpath, filename))
                                          for dirpath, dirnames, filenames in os.walk(item_path)
                                          for filename in filenames)
                                shutil.rmtree(item_path)
                                total_size += size
                                files_deleted += 1
                        except (PermissionError, OSError):
                            pass
        
        total_size_mb = total_size / (1024**2)
        return {
            'files_deleted': files_deleted,
            'size_freed_mb': round(total_size_mb, 2)
        }
    except Exception as e:
        print(f"Error cleaning temp files: {e}")
        return None


def run_disk_cleanup():
    """
    Run Windows disk cleanup utility.
    
    Returns:
        bool: True if successful
    """
    try:
        subprocess.Popen(['cleanmgr.exe'], shell=True)
        speak("Disk cleanup started")
        return True
    except Exception as e:
        print(f"Error running disk cleanup: {e}")
        speak("Failed to start disk cleanup")
        return False


def check_system_files():
    """
    Run Windows System File Checker (sfc /scannow).
    Note: This requires admin privileges and may take a while.
    
    Returns:
        bool: True if command started successfully
    """
    try:
        speak("Starting system file check. This may take several minutes and requires administrator privileges.")
        subprocess.Popen(['sfc', '/scannow'], shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except Exception as e:
        print(f"Error running system file check: {e}")
        speak("Failed to start system file check")
        return False


def optimize_disk(drive='C:'):
    """
    Optimize/defragment a disk drive.
    
    Args:
        drive: Drive letter to optimize
    
    Returns:
        bool: True if successful
    """
    try:
        speak(f"Starting disk optimization for {drive}. This may take a while.")
        subprocess.Popen(['defrag', drive, '/O'], shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except Exception as e:
        print(f"Error optimizing disk: {e}")
        speak("Failed to start disk optimization")
        return False


def check_for_updates():
    """
    Check for Windows updates.
    Note: This requires admin privileges.
    
    Returns:
        bool: True if command started successfully
    """
    try:
        speak("Checking for Windows updates. This may take a while.")
        # Use PowerShell to check for updates
        ps_command = 'Get-WindowsUpdate'
        subprocess.Popen(['powershell', '-Command', ps_command], shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except Exception as e:
        print(f"Error checking for updates: {e}")
        speak("Failed to check for updates. You may need to check manually through Windows Update.")
        return False