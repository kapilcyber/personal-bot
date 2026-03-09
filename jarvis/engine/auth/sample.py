import cv2
import os
import json

# Get the directory where this script is located
script_dir = os.path.dirname(os.path.abspath(__file__))

cam = cv2.VideoCapture(0, cv2.CAP_DSHOW) #create a video capture object which is helpful to capture videos through webcam
cam.set(3, 640) # set video FrameWidth
cam.set(4, 480) # set video FrameHeight

# Use absolute path based on script location
detector = cv2.CascadeClassifier(os.path.join(script_dir, 'haarcascade_frontalface_default.xml'))
#Haar Cascade classifier is an effective object detection approach

# Load existing name mappings
names_file = os.path.join(script_dir, 'face_names.json')
face_names = {}
if os.path.exists(names_file):
    try:
        with open(names_file, 'r') as f:
            face_names = json.load(f)
    except:
        face_names = {}

# Ask for person's name
person_name = input("Enter the person's name (e.g., Kapil, John, etc.): ").strip()
if not person_name:
    print("Error: Name cannot be empty!")
    exit(1)

# Check if this person already exists
existing_id = None
for face_id, name in face_names.items():
    if name.lower() == person_name.lower():
        existing_id = int(face_id)
        print(f"Person '{person_name}' already exists with ID {existing_id}")
        use_existing = input("Use existing ID? (y/n): ").strip().lower()
        if use_existing == 'y':
            face_id = existing_id
            break
        else:
            # Find next available ID
            existing_id = None

# If new person, assign next available ID
if existing_id is None:
    if face_names:
        # Find the highest ID and add 1
        max_id = max([int(id) for id in face_names.keys()])
        face_id = max_id + 1
    else:
        face_id = 1  # Start from ID 1
    
    # Store the name mapping
    face_names[str(face_id)] = person_name
    with open(names_file, 'w') as f:
        json.dump(face_names, f, indent=2)
    print(f"Assigned ID {face_id} to '{person_name}'")
else:
    face_id = existing_id

print(f"Training face for: {person_name} (ID: {face_id})")

print("Taking samples, look at camera ....... ")
count = 0 # Initializing sampling face count

# Create samples directory if it doesn't exist
samples_dir = os.path.join(script_dir, 'samples')
os.makedirs(samples_dir, exist_ok=True)

while True:

    ret, img = cam.read() #read the frames using the above created object
    converted_image = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) #The function converts an input image from one color space to another
    faces = detector.detectMultiScale(converted_image, 1.3, 5)

    for (x,y,w,h) in faces:

        cv2.rectangle(img, (x,y), (x+w,y+h), (255,0,0), 2) #used to draw a rectangle on any image
        count += 1

        # Use absolute path for saving samples
        sample_path = os.path.join(samples_dir, f"face.{face_id}.{count}.jpg")
        cv2.imwrite(sample_path, converted_image[y:y+h,x:x+w])
        # To capture & Save images into the datasets folder

        cv2.imshow('image', img) #Used to display an image in a window

    k = cv2.waitKey(100) & 0xff # Waits for a pressed key
    if k == 27: # Press 'ESC' to stop
        break
    elif count >= 100: # Take 100 sample (More sample --> More accuracy)
         break

print("Samples taken now closing the program....")
cam.release()
cv2.destroyAllWindows()
