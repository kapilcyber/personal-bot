# Face Recognition Setup Guide

## How Face Recognition Works

The system identifies people by:
1. **Training**: Taking 100 photos of each person's face
2. **ID Assignment**: Each person gets a unique numeric ID (1, 2, 3, etc.)
3. **Name Mapping**: Map the ID to the person's name in the code
4. **Recognition**: When you show your face, it predicts the ID and displays the name

---

## Step-by-Step: Training "Kapil" (or Any Person)

### Step 1: Take Face Samples

1. Open terminal/command prompt
2. Navigate to the jarvis folder
3. Run the sample collection script:

```bash
cd jarvis/engine/auth
python sample.py
```

4. When prompted, enter a **numeric ID** for the person:
   - For Kapil, enter: `1`
   - For another person, enter: `2`, `3`, etc.

5. Look at the camera and wait for 100 photos to be taken
6. Press `ESC` to stop early (if needed)

**Result**: Photos saved as `face.1.1.jpg`, `face.1.2.jpg`, ... `face.1.100.jpg` in `samples/` folder

### Step 2: Train the Model

1. Run the trainer script:

```bash
python trainer.py
```

2. Wait for training to complete (takes a few seconds)

**Result**: Model saved as `trainer/trainer.yml`

### Step 3: Map ID to Name

1. Open `jarvis/engine/auth/recoganize.py`
2. Find the `names` list (around line 56)
3. Update the name for the ID you used:

```python
names = [
    '',           # Index 0 - not used
    'Kapil',      # ID 1 - This is Kapil
    'Person2',     # ID 2 - Add more people here
    'Person3',     # ID 3
]
```

**Important**: 
- If you trained Kapil with ID = 1, set `names[1] = 'Kapil'`
- If you trained Kapil with ID = 2, set `names[2] = 'Kapil'`
- Make sure the list has enough elements for all your IDs

### Step 4: Test Recognition

1. Run the main Jarvis application
2. During face authentication, it will:
   - Show your face in a camera window
   - Display your name (e.g., "Kapil") above the face
   - Show accuracy percentage
   - Grant access if recognized

---

## Example: Training Multiple People

### Person 1: Kapil
- Run `sample.py` → Enter ID: `1`
- Take 100 photos
- Run `trainer.py`
- In `recoganize.py`: `names[1] = 'Kapil'`

### Person 2: John
- Run `sample.py` → Enter ID: `2`
- Take 100 photos
- Run `trainer.py` (retrains with both people)
- In `recoganize.py`: `names[2] = 'John'`

### Person 3: Sarah
- Run `sample.py` → Enter ID: `3`
- Take 100 photos
- Run `trainer.py` (retrains with all three people)
- In `recoganize.py`: `names[3] = 'Sarah'`

---

## Troubleshooting

### Problem: Shows "unknown" or wrong name
**Solution**: 
- Make sure you trained with enough samples (100 is recommended)
- Check that the ID in `names` list matches the ID you used during training
- Retrain if needed

### Problem: "list index out of range" error
**Solution**: 
- Make sure the `names` list has enough elements
- If you trained with ID = 5, make sure `names[5]` exists

### Problem: Low accuracy
**Solution**:
- Take more samples (100+ photos)
- Ensure good lighting
- Look directly at camera
- Remove old samples and retrain

### Problem: Doesn't recognize at all
**Solution**:
- Check if `trainer.yml` exists in `trainer/` folder
- Make sure you ran `trainer.py` after taking samples
- Verify camera is working

---

## Quick Reference

| ID | Name | Training Status |
|----|------|----------------|
| 1  | Kapil | ✅ Trained |
| 2  | Person2 | ⚠️ Not trained |
| 3  | Person3 | ⚠️ Not trained |

**To add a new person:**
1. `python sample.py` → Enter new ID
2. Take 100 photos
3. `python trainer.py` → Retrain model
4. Update `names[ID] = 'PersonName'` in `recoganize.py`

---

## Current Configuration

Check `jarvis/engine/auth/recoganize.py` lines 56-62 to see your current name mapping.

