# Gesture-Controlled Vehicle Game 🚗🖐️

This is a complete, beginner-friendly desktop game built purely with Python, OpenCV, and MediaPipe. You control a vehicle on screen using your webcam and live hand gestures! No external images required—the game draws everything using simple shapes.

## 📂 Folder Structure

```
GestureGame/
│
├── main.py              # The main runnable game script (all logic inside)
├── requirements.txt     # Python dependencies list
├── README.md            # This documentation file
└── assets/              # (Optional) Place custom images for the car/obstacles here in the future
    └── readme.txt 
```

## 🛠️ How to Install and Run

1. **Install Python:** Ensure you have Python 3.10 or newer installed (check by running `python --version` in terminal).
2. **Install Dependencies:** Open your terminal/command prompt in this folder and run:
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the Game:**
   ```bash
   python main.py
   ```

## 🎮 How the Controls Work

The game uses your webcam to track your hand. Make sure you are in a well-lit area!
- **UP:** Hold up *only* your index finger. (Vehicle moves up)
- **FORWARD:** Show an *Open Palm* (All fingers extended). (Vehicle moves forward/speeds up)
- **DOWN:** Show a *Closed Fist* (No fingers extended). (Vehicle moves down)
- **NO GESTURE:** Shows when your hand is hidden or unrecognizable. (Vehicle slows down and drifts back)

*Game objective:* Survive as long as possible by dodging the red obstacles!
- Press **S** to start the game.
- Press **R** to restart after a Game Over.
- Press **Q** to quit entirely.

## 🧠 How the Gesture Recognition Works (Beginner Explanation)

1. **MediaPipe Tracking:** Google's MediaPipe model detects 21 specific "landmarks" (dots) on your hand. 
2. **Finger Counting:** The `detect_gesture()` function checks if a finger is "open" or "closed" by looking at the Y-coordinates. If the "tip" of your finger is higher up on the screen than the "knuckle" (PIP joint), the code considers that finger extended.
3. **Gesture Logic:** By counting how many fingers are extended, we assign commands. (e.g., 0 fingers = DOWN, 1 index finger = UP).
4. **Stability Filter:** Webcams can have glitches. We use a "stability history" holding the last 3 gestures. The game only accepts your gesture if it remains identical for 3 frames in a row.

## ⚙️ Troubleshooting Tips

- **Webcam Not Opening?** If `Failed to read from webcam` appears, try changing `cv2.VideoCapture(0)` to `cv2.VideoCapture(1)` inside `main.py` if you have multiple cameras.
- **MediaPipe Errors:** Make sure you are installing the latest version (`pip install mediapipe`). Sometimes antivirus or missing permissions block webcam access. 
- **Lag/Slow Game:** Ensure your room is well lit. Dark rooms make MediaPipe work harder, reducing frames per second (FPS). 
