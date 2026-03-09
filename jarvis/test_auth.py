"""
Google Authentication Test Script

This script helps you authenticate with Google services (Calendar, Gmail, Drive, Sheets, Contacts).
Run this script to trigger the authentication flow manually.

Usage:
    python test_auth.py
"""

import os
import sys

# Add the jarvis directory to the path
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, script_dir)

def test_google_authentication():
    """Test Google authentication flow"""
    print("=" * 60)
    print("Google Authentication Test")
    print("=" * 60)
    print()
    
    # Check if credentials.json exists
    credentials_path = os.path.join(script_dir, "credentials.json")
    if not os.path.exists(credentials_path):
        print("[ERROR] credentials.json not found!")
        print(f"   Expected location: {credentials_path}")
        print()
        print("Please make sure credentials.json is in the jarvis folder.")
        return False
    
    print(f"[OK] Found credentials.json at: {credentials_path}")
    print()
    
    # Check if token.json exists
    token_path = os.path.join(script_dir, "token.json")
    if os.path.exists(token_path):
        print(f"[WARNING] token.json already exists at: {token_path}")
        print("   If authentication fails, delete this file and try again.")
        print()
        response = input("Do you want to delete the existing token and re-authenticate? (y/n): ")
        if response.lower() == 'y':
            try:
                os.remove(token_path)
                print("[OK] Deleted old token.json")
                print()
            except Exception as e:
                print(f"[ERROR] Error deleting token.json: {e}")
                return False
    else:
        print("[INFO] No existing token.json found. Will create a new one.")
        print()
    
    print("Starting Google authentication...")
    print("=" * 60)
    print()
    print("A browser window should open automatically.")
    print("   If it doesn't, check the console for a URL to visit manually.")
    print()
    print("Steps:")
    print("   1. Sign in with your Google account")
    print("   2. Review the permissions requested")
    print("   3. Click 'Allow' or 'Continue'")
    print("   4. Wait for 'The authentication flow has completed' message")
    print("   5. Close the browser")
    print()
    print("Please wait while authentication starts...")
    print()
    
    try:
        from engine.features import get_google_credentials
        
        creds = get_google_credentials()
        
        if creds:
            print()
            print("=" * 60)
            print("[SUCCESS] AUTHENTICATION SUCCESSFUL!")
            print("=" * 60)
            print()
            print(f"[OK] Token saved to: {token_path}")
            print()
            print("Granted Scopes:")
            if hasattr(creds, 'scopes') and creds.scopes:
                for scope in creds.scopes:
                    print(f"   - {scope}")
            print()
            print("[OK] You can now use Google Calendar, Gmail, Drive, Sheets, and Contacts!")
            print()
            
            # Test calendar service
            print("Testing Calendar service...")
            try:
                from engine.features import get_calendar_service
                calendar_service = get_calendar_service()
                if calendar_service:
                    print("[OK] Calendar service: Working")
                else:
                    print("[ERROR] Calendar service: Failed")
            except Exception as e:
                print(f"[ERROR] Calendar service error: {e}")
            
            # Test Gmail service
            print("Testing Gmail service...")
            try:
                from engine.features import get_gmail_service
                gmail_service = get_gmail_service()
                if gmail_service:
                    print("[OK] Gmail service: Working")
                else:
                    print("[ERROR] Gmail service: Failed")
            except Exception as e:
                print(f"[ERROR] Gmail service error: {e}")
            
            # Test Drive service
            print("Testing Drive service...")
            try:
                from engine.features import get_drive_service
                drive_service = get_drive_service()
                if drive_service:
                    print("[OK] Drive service: Working")
                else:
                    print("[ERROR] Drive service: Failed")
            except Exception as e:
                print(f"[ERROR] Drive service error: {e}")
            
            print()
            print("=" * 60)
            print("[SUCCESS] All tests completed!")
            print("=" * 60)
            return True
        else:
            print()
            print("=" * 60)
            print("[ERROR] AUTHENTICATION FAILED")
            print("=" * 60)
            print()
            print("Possible reasons:")
            print("   1. Browser didn't open - check firewall/antivirus")
            print("   2. User cancelled authentication")
            print("   3. Invalid credentials.json")
            print("   4. Network connection issue")
            print()
            print("Check the error messages above for more details.")
            return False
            
    except ImportError as e:
        print()
        print("[ERROR] Could not import required modules")
        print(f"   Error: {e}")
        print()
        print("Make sure you're running this from the jarvis folder:")
        print(f"   cd {script_dir}")
        print("   python test_auth.py")
        return False
    except Exception as e:
        print()
        print("=" * 60)
        print("[ERROR] ERROR DURING AUTHENTICATION")
        print("=" * 60)
        print()
        print(f"Error: {e}")
        print()
        import traceback
        print("Full error details:")
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print()
    success = test_google_authentication()
    print()
    
    if success:
        print("[SUCCESS] You're all set! Try asking Jarvis:")
        print("   - 'What's on my calendar today?'")
        print("   - 'Check my emails'")
        print("   - 'List Drive files'")
        print()
    else:
        print("[INFO] Troubleshooting tips:")
        print("   1. Make sure credentials.json is in the jarvis folder")
        print("   2. Check that you have internet connection")
        print("   3. Verify credentials.json is valid (from Google Cloud Console)")
        print("   4. Try deleting token.json and running again")
        print("   5. Check console output for specific error messages")
        print()
    
    try:
        input("Press Enter to exit...")
    except (EOFError, KeyboardInterrupt):
        pass  # Exit silently if run non-interactively

