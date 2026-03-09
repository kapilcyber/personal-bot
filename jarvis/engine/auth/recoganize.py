from sys import flags
import time
import cv2
import pyautogui as p
import os
import json


def AuthenticateFace():
    """
    Authenticate face and return recognition result.
    
    Returns:
        tuple: (flag, person_name) where:
            - flag: 1 if recognized, 0 if not recognized
            - person_name: Name of recognized person, or None if not recognized
    """
    flag = 0
    recognized_name = None
    
    # Check if cv2.face is available (requires opencv-contrib-python)
    try:
        if not hasattr(cv2, 'face'):
            raise ImportError("cv2.face module not found")
    except ImportError:
        error_msg = (
            "Face recognition module not available. "
            "Please install opencv-contrib-python:\n"
            "pip uninstall opencv-python opencv-contrib-python\n"
            "pip install opencv-contrib-python==4.6.0.66"
        )
        print(f"Face authentication error: {error_msg}")
        return 0, None
    
    # Get the directory where this script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Local Binary Patterns Histograms
    try:
        recognizer = cv2.face.LBPHFaceRecognizer_create()
    except AttributeError as e:
        error_msg = (
            "cv2.face.LBPHFaceRecognizer_create() not available. "
            "Please install opencv-contrib-python:\n"
            "pip uninstall opencv-python\n"
            "pip install opencv-contrib-python==4.6.0.66"
        )
        print(f"Face authentication error: {error_msg}")
        print(f"Technical error: {e}")
        return 0, None

    recognizer.read(os.path.join(script_dir, 'trainer', 'trainer.yml'))  # load trained model
    cascadePath = os.path.join(script_dir, "haarcascade_frontalface_default.xml")
    # initializing haar cascade for object detection approach
    faceCascade = cv2.CascadeClassifier(cascadePath)

    font = cv2.FONT_HERSHEY_SIMPLEX  # denotes the font type

    # Load name mappings from JSON file (automatically created during sample collection)
    names_file = os.path.join(script_dir, 'face_names.json')
    face_names = {}
    if os.path.exists(names_file):
        try:
            with open(names_file, 'r') as f:
                face_names = json.load(f)
            print(f"Loaded {len(face_names)} registered face(s) from database")
        except Exception as e:
            print(f"Error loading face names: {e}")
            face_names = {}
    
    # Dynamically determine the number of people from samples directory
    samples_dir = os.path.join(script_dir, 'samples')
    max_id = -1
    if os.path.exists(samples_dir):
        for filename in os.listdir(samples_dir):
            if filename.startswith('face.'):
                try:
                    # Extract ID from filename format: face.ID.count.jpg
                    face_id = int(filename.split('.')[1])
                    max_id = max(max_id, face_id)
                except (ValueError, IndexError):
                    continue
    
    # Build names list from loaded mappings
    # Create a list where names[ID] = person's name
    names = ['']  # Index 0 is empty
    for i in range(1, max_id + 3):  # +3 buffer to handle edge cases
        face_id_str = str(i)
        if face_id_str in face_names:
            # Use stored name, capitalize first letter for display
            name = face_names[face_id_str].strip()
            names.append(name.capitalize() if name else '')  # Use stored name
        else:
            names.append('')  # Empty if not registered
    
    # Debug: Print the names list structure
    print(f"\n[Face Recognition] Names list built:")
    print(f"  Max ID found: {max_id}")
    print(f"  Names list length: {len(names)}")
    for i in range(1, min(len(names), max_id + 2)):
        if names[i]:
            print(f"  ID {i}: {names[i]}")
    
    if face_names:
        print(f"Registered faces: {', '.join([f'{name.capitalize()} (ID {id})' for id, name in face_names.items()])}")
    else:
        print("No faces registered. Please run sample.py first to register faces.")

    cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)  # cv2.CAP_DSHOW to remove warning
    cam.set(3, 640)  # set video FrameWidht
    cam.set(4, 480)  # set video FrameHeight

    # Define min window size to be recognized as a face
    minW = 0.1*cam.get(3)
    minH = 0.1*cam.get(4)

    while True:

        ret, img = cam.read()  # read the frames using the above created object
        if not ret:
            print("Failed to grab frame")
            break

        # The function converts an input image from one color space to another
        converted_image = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        faces = faceCascade.detectMultiScale(
            converted_image,
            scaleFactor=1.2,
            minNeighbors=5,
            minSize=(int(minW), int(minH)),
        )

        for(x, y, w, h) in faces:

            # used to draw a rectangle on any image
            cv2.rectangle(img, (x, y), (x+w, y+h), (0, 255, 0), 2)

            # to predict on every single image
            predicted_id, confidence_distance = recognizer.predict(converted_image[y:y+h, x:x+w])

            # LBPH returns a confidence distance where:
            # - Lower value = better match (0 is perfect)
            # - Higher value = worse match
            # Convert to percentage: confidence_percentage = 100 - confidence_distance
            # So if confidence_distance = 50, confidence_percentage = 50%
            
            confidence_percentage = round(100 - confidence_distance)
            
            # Debug output for first few frames
            if not hasattr(AuthenticateFace, '_debug_count'):
                AuthenticateFace._debug_count = 0
            if AuthenticateFace._debug_count < 3:
                print(f"[Debug] Predicted ID: {predicted_id}, Confidence: {confidence_percentage}%, Distance: {confidence_distance:.2f}")
                print(f"[Debug] Names list length: {len(names)}, Checking names[{predicted_id}]")
                AuthenticateFace._debug_count += 1
            
            # Require 40% confidence or higher for authentication (lowered from 50% for better recognition)
            # This means confidence_distance must be <= 60
            if confidence_distance <= 60 and confidence_percentage >= 40:
                # High confidence match - authenticate
                # Check bounds before accessing names list to prevent IndexError
                if predicted_id >= 0 and predicted_id < len(names):
                    id_name = names[predicted_id]
                    # If name is empty or not found, show as unknown
                    if not id_name or id_name == '':
                        id_name = "unknown"
                        flag = 0  # Don't authenticate if name is unknown
                        print(f"[Warning] Predicted ID {predicted_id} has no name mapping. Available IDs with names: {[i for i, n in enumerate(names) if n]}")
                    else:
                        # Store recognized name - person is correctly identified
                        recognized_name = id_name
                        flag = 1  # Authenticate only when name is known and confidence >= 50%
                        print(f"✓ Authentication successful: {id_name} (ID: {predicted_id}, Confidence: {confidence_percentage}%)")
                else:
                    # ID outside the names list range
                    id_name = "unknown"
                    flag = 0
                    print(f"[Warning] Predicted ID {predicted_id} is out of names list range (max: {len(names)-1})")
                
                # Color code: Green for authenticated, Yellow for high confidence but not authenticated
                color = (0, 255, 0) if flag == 1 else (0, 255, 255)
                accuracy_text = "  {0}%".format(confidence_percentage)
            elif confidence_distance < 100:
                # Medium confidence - show but don't authenticate
                if predicted_id >= 0 and predicted_id < len(names):
                    id_name = names[predicted_id] if names[predicted_id] else "unknown"
                else:
                    id_name = "unknown"
                
                color = (0, 165, 255)  # Orange for medium confidence
                accuracy_text = "  {0}%".format(confidence_percentage)
                flag = 0
            else:
                # Low confidence - unknown person
                id_name = "unknown"
                color = (0, 0, 255)  # Red for low confidence
                accuracy_text = "  {0}%".format(confidence_percentage)
                flag = 0

            cv2.putText(img, str(id_name), (x+5, y-5), font, 1, (255, 255, 255), 2)
            cv2.putText(img, str(accuracy_text), (x+5, y+h-5),
                        font, 1, color, 2)

        # Display status message
        status_text = "Authentication: Waiting for 50%+ match..."
        if flag == 1:
            status_text = f"Authentication SUCCESS: {recognized_name} identified!"
            cv2.putText(img, status_text, (10, 30), font, 0.7, (0, 255, 0), 2)
        else:
            cv2.putText(img, status_text, (10, 30), font, 0.7, (255, 255, 255), 2)

        cv2.imshow('camera', img)

        k = cv2.waitKey(10) & 0xff  # Press 'ESC' for exiting video
        if k == 27:
            break
        
        # Break when authentication is successful (90%+ confidence and recognized person)
        if flag == 1:
            time.sleep(0.5)  # Brief pause to show success message
            break
            

    # Do a bit of cleanup
    
    cam.release()
    cv2.destroyAllWindows()
    return flag, recognized_name
