import os
import subprocess
import time
import eel
import threading
import socket

from engine.features import playAssistantSound, personalizedGreeting
from engine.command import speak, startContinuousMode
from engine.config import PORT


def is_port_in_use(port, host='localhost'):
    """Check if a port is already in use"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return False
        except OSError:
            return True


def kill_process_on_port(port):
    """Kill all processes using the specified port on Windows"""
    try:
        result = subprocess.run(
            f'netstat -ano | findstr :{port}',
            shell=True,
            capture_output=True,
            text=True
        )
        
        if not result.stdout:
            return False
        
        # Collect unique PIDs (netstat can list same PID on multiple lines)
        pids = set()
        lines = result.stdout.strip().split('\n')
        for line in lines:
            parts = line.split()
            if len(parts) >= 5:
                try:
                    pid = parts[-1]
                    if pid.isdigit():
                        pids.add(pid)
                except (IndexError, ValueError):
                    pass
        
        killed_any = False
        for pid in pids:
            try:
                r = subprocess.run(
                    f'taskkill /F /PID {pid}',
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if r.returncode == 0:
                    print(f"Killed process {pid} using port {port}")
                    killed_any = True
            except Exception:
                pass
        return killed_any
    except Exception as e:
        print(f"Error killing process on port {port}: {e}")
        return False


def start():
    """
    Initialize and start the Jarvis assistant application.
    
    Sets up the Eel web interface, plays startup sound, handles face authentication,
    and launches the browser interface.
    """
    eel.init("www")

    # Play startup sound in background so the UI can open immediately
    threading.Thread(target=playAssistantSound, daemon=True).start()

    # NOTE: Background services (email checker, scheduler) will start AFTER face authentication
    # Removed: start_background_services() - moved to after authentication
    
    @eel.expose
    def init():
        """
        Initialize the assistant: run device setup, perform face authentication.
        
        Exposed to JavaScript via Eel for frontend integration.
        """
        try:
            # Run device setup script with proper error handling
            if os.path.exists('device.bat'):
                result = subprocess.run([r'device.bat'], shell=True, capture_output=True, text=True)
                if result.returncode != 0:
                    # ADB errors are non-critical if Android features aren't used
                    print("Warning: device.bat completed with errors (ADB may not be installed)")
                    print("This is OK if you're not using Android phone features")
            else:
                print("Warning: device.bat not found, skipping device setup")
        except Exception as e:
            print(f"Warning in device setup (non-critical): {e}")
            print("This is OK if you're not using Android phone features")
        
        eel.hideLoader()
        speak("Ready for Face Authentication")
        
        try:
            from engine.auth import recoganize
            flag, recognized_name = recoganize.AuthenticateFace()
            if flag == 1:
                eel.hideFaceAuth()
                speak("Face Authentication Successful")
                eel.hideFaceAuthSuccess()

                # Greeting: show on screen, speak, then pause so user can see and hear it
                if recognized_name:
                    greeting_text = personalizedGreeting(recognized_name)
                else:
                    greeting_text = "Hello, Welcome Sir, How can I help you?"
                    speak(greeting_text)
                eel.DisplayMessage(greeting_text)
                time.sleep(2.5)

                eel.hideStart()
                playAssistantSound()

                # Start background services ONLY AFTER successful authentication
                print("[Init] Starting background services after successful authentication...")
                start_background_services()

                # Start continuous listening (skip extra "I'm listening" since we just greeted)
                startContinuousMode(skip_initial_speak=True)
            else:
                speak("Face Authentication Fail")
                print("[Init] Authentication failed - background services will not start")
        except ImportError as e:
            error_msg = str(e)
            print(f"Face authentication import error: {error_msg}")
            print("\n" + "="*60)
            print("Face recognition requires opencv-contrib-python with numpy<2.")
            print("Run: pip install \"numpy<2\" then pip install -r requirements.txt")
            print("="*60 + "\n")
            speak("Face authentication unavailable. Starting without it.")
            eel.hideFaceAuth()
            eel.hideFaceAuthSuccess()
            greeting_text = "Hello, How can I help you?"
            speak(greeting_text)
            eel.DisplayMessage(greeting_text)
            time.sleep(2.5)
            eel.hideStart()
            playAssistantSound()
            start_background_services()
            startContinuousMode(skip_initial_speak=True)
        except Exception as e:
            error_msg = str(e)
            print(f"Face authentication error: {error_msg}")
            
            # Check if it's the cv2.face import error
            if "cv2.face" in error_msg or "numpy" in error_msg.lower() or "multiarray" in error_msg.lower():
                print("\n" + "="*60)
                print("SOLUTION: Face recognition requires opencv-contrib-python")
                print("Please run these commands:")
                print("  pip uninstall opencv-python opencv-contrib-python")
                print("  pip install \"numpy<2\"")
                print("  pip install opencv-contrib-python==4.6.0.66")
                print("="*60 + "\n")
                speak("Face authentication module not installed. Please install opencv-contrib-python package.")
            else:
                speak("Face Authentication encountered an error")
            
            # Still show the main UI so user can use other features
            eel.hideFaceAuth()
            eel.hideFaceAuthSuccess()
            greeting_text = "Hello, How can I help you?"
            speak(greeting_text)
            eel.DisplayMessage(greeting_text)
            time.sleep(2.5)
            eel.hideStart()
            playAssistantSound()
            start_background_services()
            startContinuousMode(skip_initial_speak=True)
            print("[Init] Started with face auth error - background services running")
    
    # Check if port is in use and free it if needed
    port = PORT
    import time
    max_port_retries = 5
    for attempt in range(max_port_retries):
        if not is_port_in_use(port):
            break
        print(f"Port {port} is in use. Attempting to free it...")
        kill_process_on_port(port)
        # Always wait after kill attempt; port may need time to release or netstat may be stale
        time.sleep(6)
        if not is_port_in_use(port):
            print("Port freed. Continuing...")
            break
        if attempt < max_port_retries - 1:
            time.sleep(2)  # Brief pause before next attempt
    if is_port_in_use(port):
        print(f"\nError: Port {port} is still in use.")
        print("Close any other Jarvis/Python windows, then run:")
        print(f"  netstat -ano | findstr :{port}")
        print("  taskkill /F /PID 12345   (replace 12345 with each PID from the rightmost column)")
        print("If taskkill says 'process not found', the entry is stale - wait 10 seconds and run Jarvis again.")
        return
    
    # Launch browser with proper error handling
    try:
        # Use subprocess.Popen with shell=True for Windows 'start' command
        browser_url = f'http://localhost:{port}/index.html'
        subprocess.Popen(
            f'start msedge.exe --app="{browser_url}"',
            shell=True
        )
    except Exception as e:
        print(f"Error launching browser: {e}")
        print(f"Please manually open http://localhost:{port}/index.html in your browser")

    try:
        eel.start('index.html', mode=None, host='localhost', port=port, block=True)
    except OSError as e:
        if "10048" in str(e) or "address" in str(e).lower():
            print(f"\nError: Port {port} is still in use.")
            print("Please close any existing Jarvis instances and try again.")
            print("You can find and kill the process using:")
            print(f"  netstat -ano | findstr :{port}")
            print("  taskkill /F /PID 12345   (replace 12345 with the PID from netstat)")
        else:
            raise


def run_startup_diagnostics():
    """Run diagnostics to verify all services are properly configured"""
    print("\n" + "="*60)
    print("JARVIS STARTUP DIAGNOSTICS")
    print("="*60)
    
    issues = []
    warnings = []
    
    # Check Gmail credentials
    try:
        # Get jarvis directory (where this script is located)
        jarvis_dir = os.path.dirname(os.path.abspath(__file__))
        credentials_path = os.path.join(jarvis_dir, 'credentials.json')
        token_path = os.path.join(jarvis_dir, 'token.json')
        
        if not os.path.exists(credentials_path):
            issues.append("Gmail credentials.json not found - Email features disabled")
        elif not os.path.exists(token_path):
            warnings.append("Gmail token.json not found - Run test_auth.py to authenticate")
        else:
            print("✓ Gmail credentials found")
    except Exception as e:
        warnings.append(f"Error checking Gmail credentials: {e}")
    
    # Check notification libraries
    try:
        from plyer import notification
        print("✓ plyer notification library available")
    except ImportError:
        warnings.append("plyer not installed - Desktop notifications may not work (pip install plyer)")
    
    try:
        import win10toast
        print("✓ win10toast library available")
    except ImportError:
        pass  # Optional
    
    # Check browser availability
    try:
        import webbrowser
        default_browser = webbrowser.get()
        print(f"✓ Default browser detected: {default_browser.name if hasattr(default_browser, 'name') else 'Unknown'}")
    except Exception as e:
        warnings.append(f"Browser detection issue: {e}")
    
    # Check database
    try:
        import sqlite3
        test_con = sqlite3.connect("jarvis.db", check_same_thread=False)
        test_con.close()
        print("✓ Database connection working")
    except Exception as e:
        issues.append(f"Database connection failed: {e}")
    
    # Check speech recognition
    try:
        import speech_recognition as sr
        r = sr.Recognizer()
        print("✓ Speech recognition library available")
    except Exception as e:
        issues.append(f"Speech recognition not available: {e}")
    
    # Check TTS
    try:
        import pyttsx3
        engine = pyttsx3.init()
        print("✓ Text-to-speech engine available")
    except Exception as e:
        issues.append(f"Text-to-speech not available: {e}")
    
    # Summary
    print("\n" + "-"*60)
    if issues:
        print("✗ CRITICAL ISSUES FOUND:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("✓ No critical issues found")
    
    if warnings:
        print("\n⚠ WARNINGS:")
        for warning in warnings:
            print(f"  - {warning}")
    else:
        print("✓ No warnings")
    
    print("="*60 + "\n")
    
    return len(issues) == 0


def start_background_services():
    """Start all background services (scheduler, email checker, proactive conversation)"""
    try:
        # Run diagnostics first
        diagnostics_ok = run_startup_diagnostics()
        
        if not diagnostics_ok:
            print("⚠ Starting services despite some issues...")
        
        # Start scheduler thread
        scheduler_thread = threading.Thread(
            target=run_scheduler,
            daemon=True,
            name="SchedulerThread"
        )
        scheduler_thread.start()
        print("[Services] ✓ Scheduler service started")
        
        # Start email checker thread
        email_thread = threading.Thread(
            target=run_email_checker,
            daemon=True,
            name="EmailCheckerThread"
        )
        email_thread.start()
        print("[Services] ✓ Email checker service started")
        
        # Start proactive conversation
        try:
            from engine.features import start_proactive_conversation
            start_proactive_conversation()
            print("[Services] ✓ Proactive conversation mode started")
        except Exception as e:
            print(f"[Services] ⚠ Could not start proactive conversation: {e}")
        
    except Exception as e:
        print(f"[Services] ✗ Error starting background services: {e}")
        import traceback
        traceback.print_exc()


def run_scheduler():
    """Run scheduler in a loop to check for upcoming meetings with error recovery"""
    import time
    consecutive_failures = 0
    max_failures = 5
    check_interval = 60  # 1 minute
    
    print("[Scheduler Thread] Started - will check every minute")
    while True:
        try:
            from engine.features import checkUpcomingMeetings
            checkUpcomingMeetings()
            consecutive_failures = 0  # Reset on success
            time.sleep(check_interval)
        except KeyboardInterrupt:
            print("[Scheduler Thread] Interrupted by user")
            break
        except Exception as e:
            consecutive_failures += 1
            print(f"[Scheduler Thread] ✗ Error (failure #{consecutive_failures}): {e}")
            import traceback
            traceback.print_exc()
            
            if consecutive_failures >= max_failures:
                print(f"[Scheduler Thread] ⚠ Too many consecutive failures ({consecutive_failures}). Waiting 5 minutes before retry...")
                time.sleep(300)  # Wait 5 minutes before retrying
                consecutive_failures = 0  # Reset after long wait
            else:
                # Wait before retrying
                time.sleep(check_interval)


def run_email_checker():
    """Run email checker in a loop to check for new emails with error recovery"""
    import time
    consecutive_failures = 0
    max_failures = 5
    check_interval = 300  # 5 minutes
    
    print("[Email Checker Thread] Started - will check every 5 minutes")
    while True:
        try:
            from engine.features import checkNewEmails
            checkNewEmails()
            consecutive_failures = 0  # Reset on success
            print(f"[Email Checker Thread] ✓ Check completed. Next check in {check_interval//60} minutes...")
            time.sleep(check_interval)
        except KeyboardInterrupt:
            print("[Email Checker Thread] Interrupted by user")
            break
        except Exception as e:
            consecutive_failures += 1
            print(f"[Email Checker Thread] ✗ Error (failure #{consecutive_failures}): {e}")
            import traceback
            traceback.print_exc()
            
            if consecutive_failures >= max_failures:
                print(f"[Email Checker Thread] ⚠ Too many consecutive failures ({consecutive_failures}). Waiting 10 minutes before retry...")
                time.sleep(600)  # Wait 10 minutes before retrying
                consecutive_failures = 0  # Reset after long wait
            else:
                # Exponential backoff: wait longer after each failure
                wait_time = min(check_interval * (2 ** (consecutive_failures - 1)), 600)
                print(f"[Email Checker Thread] Retrying in {wait_time//60} minutes...")
                time.sleep(wait_time)
