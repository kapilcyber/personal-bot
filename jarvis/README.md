# 🤖 Jarvis - Your Personal Desktop Voice Assistant

Jarvis is a smart and customizable desktop assistant built using **Python**, **Eel**, **HTML/CSS**, and **JavaScript**. It helps you control your PC and mobile with simple **voice** or **typed commands**.

From launching apps to making calls and chatting, Jarvis brings AI and automation to your fingertips.

---

## ✨ Features

- 🎙️ Control via **Voice & Typing**
- 📞 Make Phone Calls via Mobile (Android)
- 📲 Pickup & Disconnect Calls
- 💻 Launch Desktop Applications
- 🌐 Open Your Favorite URLs
- 📔 Built-in Phone Book
- 🙋 Store and Use Your Personal Details
- 🤖 Chat Interaction
- 🎵 Play Videos/Songs on YouTube & Spotify
- 🌤️ Check Weather Updates

---

## 🖼️ Demo

### 🔐 Face Authentication  
![Face Authentication]

### 🎤 Speech to Text Recognition  
![Speech to Text]

### 🎵 Play Music on Spotify  
![Play Music in Spotify]

---

## 🚀 Running Jarvis

**From the project root** (`main5`):

```bash
python jarvis/run.py
```

**If your terminal is already in the `jarvis` folder** (prompt shows `...\main5\jarvis>`), run:

```bash
python run.py
```
Do **not** run `cd jarvis` when you're already in `jarvis` (that would look for a non-existent `jarvis\jarvis` folder).

**If the app port (default 8080) is in use:** The app will try to free it automatically. If it still fails, run:
```bash
netstat -ano | findstr :8080
taskkill /F /PID 12345
```
Replace `12345` with the number from the rightmost column. You can change the port in `jarvis/engine/config.py` (set `PORT = 8080` or another free port).

**If you see `numpy.core.multiarray failed to import`:** OpenCV 4.6.0.66 needs NumPy &lt; 2. Run (from `main5`):
```bash
pip install "numpy<2"
pip install -r jarvis/requirements.txt
```
From the `jarvis` folder use `pip install -r requirements.txt` instead of `jarvis/requirements.txt`.

---

## 🛠️ Tech Stack

- **Python** – Core logic
- **Eel** – Web-Python integration
- **HTML/CSS/JS** – Interactive frontend

