import os
import re
import time
import markdown2
from bs4 import BeautifulSoup

def extract_yt_term(command):
    # Remove common words and clean up
    command_lower = command.lower()
    
    # Remove common prefixes
    command_lower = re.sub(r'^\s*(play|song|music|video|listen to|watch)\s+', '', command_lower)
    
    # Remove "on youtube" suffix
    command_lower = re.sub(r'\s+on\s+youtube\s*$', '', command_lower)
    command_lower = re.sub(r'\s+youtube\s*$', '', command_lower)
    
    # Clean up extra spaces
    command_lower = command_lower.strip()
    
    # If command is empty or too short, return default
    if not command_lower or len(command_lower) < 2:
        return "music"  # Default fallback
    
    return command_lower


def remove_words(input_string, words_to_remove):
    # Split the input string into words
    words = input_string.split()

    # Remove unwanted words
    filtered_words = [word for word in words if word.lower() not in words_to_remove]

    # Join the remaining words back into a string
    result_string = ' '.join(filtered_words)

    return result_string



# key events like receive call, stop call, go back
def keyEvent(key_code):
    command =  f'adb shell input keyevent {key_code}'
    os.system(command)
    time.sleep(1)

# Tap event used to tap anywhere on screen
def tapEvents(x, y):
    command =  f'adb shell input tap {x} {y}'
    os.system(command)
    time.sleep(1)

# Input Event is used to insert text in mobile
def adbInput(message):
    command =  f'adb shell input text "{message}"'
    os.system(command)
    time.sleep(1)

# to go complete back
def goback(key_code):
    for i in range(6):
        keyEvent(key_code)

# To replace space in string with %s for complete message send
def replace_spaces_with_percent_s(input_string):
    return input_string.replace(' ', '%s')

def markdown_to_text(md):
    html = markdown2.markdown(md)
    soup = BeautifulSoup(html, "html.parser")
    return soup.get_text().strip()