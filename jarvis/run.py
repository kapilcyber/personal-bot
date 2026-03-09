import multiprocessing
import os
import sys
import subprocess

# Ensure we run from the jarvis folder (where run.py lives) so www/ and imports work
JARVIS_DIR = os.path.dirname(os.path.abspath(__file__))
if os.getcwd() != JARVIS_DIR:
    os.chdir(JARVIS_DIR)
if JARVIS_DIR not in sys.path:
    sys.path.insert(0, JARVIS_DIR)


# To run Jarvis
def startJarvis():
    """Code for process 1 - Main Jarvis application"""
    # Child process may have different cwd; set it again
    os.chdir(JARVIS_DIR)
    if JARVIS_DIR not in sys.path:
        sys.path.insert(0, JARVIS_DIR)
    print("[Process 1] Starting Jarvis main application...")
    try:
        from main import start
        start()
    except Exception as e:
        print(f"[Process 1] ✗ Error: {e}")
        import traceback
        traceback.print_exc()

# To run hotword
def listenHotword():
    """Code for process 2 - Hotword detection"""
    os.chdir(JARVIS_DIR)
    if JARVIS_DIR not in sys.path:
        sys.path.insert(0, JARVIS_DIR)
    print("[Process 2] Starting hotword detection...")
    try:
        from engine.features import hotword
        hotword()
    except Exception as e:
        print(f"[Process 2] ✗ Error: {e}")
        import traceback
        traceback.print_exc()


# Start both processes
if __name__ == '__main__':
    try:
        p1 = multiprocessing.Process(target=startJarvis, name="JarvisMain")
        p2 = multiprocessing.Process(target=listenHotword, name="HotwordDetector")
        
        p1.start()
        p2.start()
        
        # Wait for main process to finish
        p1.join()
        
        # Terminate hotword process if still running
        if p2.is_alive():
            print("[Main] Terminating hotword detection process...")
            p2.terminate()
            p2.join(timeout=5)
            if p2.is_alive():
                print("[Main] ⚠ Hotword process did not terminate gracefully")
        
        print("[Main] System stopped")
    except KeyboardInterrupt:
        print("[Main] Interrupted by user")
        if 'p1' in locals() and p1.is_alive():
            p1.terminate()
        if 'p2' in locals() and p2.is_alive():
            p2.terminate()
    except Exception as e:
        print(f"[Main] ✗ Critical error: {e}")
        import traceback
        traceback.print_exc()