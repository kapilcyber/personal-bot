import cv2
import numpy as np
from PIL import Image #pillow package
import os

# Check if cv2.face is available (requires opencv-contrib-python)
if not hasattr(cv2, 'face'):
    error_msg = (
        "\n" + "="*60 + "\n"
        "ERROR: cv2.face module not found!\n\n"
        "Face recognition requires opencv-contrib-python.\n"
        "Please run these commands:\n\n"
        "  pip uninstall opencv-python opencv-contrib-python\n"
        "  pip install opencv-contrib-python==4.6.0.66\n\n"
        "="*60 + "\n"
    )
    print(error_msg)
    raise ImportError("cv2.face module not available. Install opencv-contrib-python.")

# Get the directory where this script is located
script_dir = os.path.dirname(os.path.abspath(__file__))

path = os.path.join(script_dir, 'samples') # Path for samples already taken

try:
    recognizer = cv2.face.LBPHFaceRecognizer_create() # Local Binary Patterns Histograms
except AttributeError as e:
    error_msg = (
        "\n" + "="*60 + "\n"
        "ERROR: Cannot create face recognizer!\n\n"
        "Please install opencv-contrib-python:\n"
        "  pip uninstall opencv-python\n"
        "  pip install opencv-contrib-python==4.6.0.66\n\n"
        f"Technical error: {e}\n"
        "="*60 + "\n"
    )
    print(error_msg)
    raise

detector = cv2.CascadeClassifier(os.path.join(script_dir, "haarcascade_frontalface_default.xml"))
#Haar Cascade classifier is an effective object detection approach


def Images_And_Labels(path): # function to fetch the images and labels

    imagePaths = [os.path.join(path,f) for f in os.listdir(path)]     
    faceSamples=[]
    ids = []

    for imagePath in imagePaths: # to iterate particular image path

        gray_img = Image.open(imagePath).convert('L') # convert it to grayscale
        img_arr = np.array(gray_img,'uint8') #creating an array

        id = int(os.path.split(imagePath)[-1].split(".")[1])
        faces = detector.detectMultiScale(img_arr)

        for (x,y,w,h) in faces:
            faceSamples.append(img_arr[y:y+h,x:x+w])
            ids.append(id)

    return faceSamples,ids

print ("Training faces. It will take a few seconds. Wait ...")

faces,ids = Images_And_Labels(path)
recognizer.train(faces, np.array(ids))

# Create trainer directory if it doesn't exist
trainer_dir = os.path.join(script_dir, 'trainer')
os.makedirs(trainer_dir, exist_ok=True)

recognizer.write(os.path.join(trainer_dir, 'trainer.yml'))  # Save the trained model as trainer.yml

print("Model trained, Now we can recognize your face.")
