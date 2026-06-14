import cv2
import mediapipe as mp
import numpy as np
import time
import random
import os
import urllib.request
from collections import deque

def download_model():
    model_path = "hand_landmarker.task"
    if not os.path.exists(model_path):
        print("Downloading MediaPipe hand tracking model (~30MB)...")
        url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
        urllib.request.urlretrieve(url, model_path)
        print("Download complete!")
    return model_path

def detect_gesture(hand_landmarks):
    if not hand_landmarks:
        return "NO GESTURE"

    def get_dist(lm1, lm2):
        return ((lm1.x - lm2.x)**2 + (lm1.y - lm2.y)**2)**0.5

    wrist = hand_landmarks[0]
    
    # Thumb extension relative to inner thumb base
    dist_thumb_tip = get_dist(wrist, hand_landmarks[4])
    dist_thumb_mcp = get_dist(wrist, hand_landmarks[2])
    thumb_open = 1 if dist_thumb_tip > dist_thumb_mcp * 1.3 else 0

    fingers = [thumb_open]
    tips = [8, 12, 16, 20]
    pips = [6, 10, 14, 18] # Middle finger joints for higher structural accuracy
    
    for tip, pip in zip(tips, pips):
        # Rotation-invariant accuracy logic:
        # Check if the fingertip is extended further than the middle joint
        dist_to_tip = get_dist(wrist, hand_landmarks[tip])
        dist_to_pip = get_dist(wrist, hand_landmarks[pip])
        
        if dist_to_tip > dist_to_pip * 1.15:
            fingers.append(1) 
        else:
            fingers.append(0) 
            
    total_fingers = sum(fingers)

    # Ignore the thumb [0] for fist detection because the thumb wraps around the knuckles unpredictably
    if sum(fingers[1:]) == 0:
        return "DOWN"    # Fist
    elif total_fingers >= 4:
        return "FORWARD" # Open Palm
    elif fingers[1] == 1 and total_fingers <= 2:
        return "UP"      # Index up (forgiving if thumb/pinky loosely floats)
    else:
        return "NO GESTURE"

def move_vehicle(vehicle, gesture):
    target_vy = 0 
    target_vx = 0 
    
    if gesture == "UP":
        target_vy = -8
    elif gesture == "DOWN":
        target_vy = 8
    elif gesture == "FORWARD":
        target_vx = 5
    elif gesture == "NO GESTURE":
        target_vx = -2 
        
    # Silky smooth interpolation multiplier for butter-smooth camera-like motion
    vehicle['vy'] += (target_vy - vehicle['vy']) * 0.15
    vehicle['vx'] += (target_vx - vehicle['vx']) * 0.15
    
    vehicle['x'] += vehicle['vx']
    vehicle['y'] += vehicle['vy']
    
    vehicle['y'] = max(50, min(vehicle['y'], 430))
    vehicle['x'] = max(50, min(vehicle['x'], 300))

def draw_vehicle_sprite(frame, x, y, v_type):
    # Deprecated: Vehicle rendering is now handled by PIL vector icons in draw_game_ui
    pass

def generate_obstacles(obstacles, score, difficulty):
    if difficulty == "EASY":
        spawn_chance = max(40, 80 - int(score / 40)) # Extremely sparse
        base_speed = 3 + (score / 300) # Crawling pace
    elif difficulty == "TOUGH":
        spawn_chance = max(10, 25 - int(score / 50)) # Very dense
        base_speed = 10 + (score / 80) # Very fast
    else: # INTERMEDIATE
        spawn_chance = max(15, 35 - int(score / 50)) # Increased cube (obstacle) spawn rate
        base_speed = 8 + (score / 100) # Visibly increased base speed and scaling
        
    if random.randint(1, spawn_chance) == 1:
        new_y = random.randint(50, 400)
        
        # Prevent overlapping by checking recently spawned obstacles
        overlap = False
        for obs in obstacles:
            # If an obstacle is EXTREMELY close to the spawn line (within 80px)
            # We prevent Y-overlaps so they don't block the spawn completely
            if abs(obs['x'] - 640) < 80:
                # 40px obstacle height + 50px physical gap
                if abs(obs['y'] - new_y) < 90:
                    overlap = True
                    break
                    
        if not overlap:
            obstacles.append({
                'x': 640,
                'y': new_y,
                'w': 40,
                'h': 40,
                'speed': base_speed
            })

def check_collision(vehicle, obstacles):
    vx, vy = vehicle['x'], vehicle['y']
    vw, vh = 40, 30 
    for obs in obstacles:
        ox, oy = obs['x'], obs['y']
        ow, oh = obs['w'], obs['h']
        if (vx < ox + ow and vx + vw > ox and
            vy < oy + oh and vy + vh > oy):
            return True
    return False

from PIL import Image, ImageDraw, ImageFont

FONT_PATH_REGULAR = "assets/fonts/Poppins-Regular.ttf"
FONT_PATH_BOLD = "assets/fonts/Poppins-SemiBold.ttf"
FONT_PATH_ICON = "assets/fonts/fa-solid-900.ttf"

FONTS = {}
def get_font(font_type, size):
    key = (font_type, size)
    if key not in FONTS:
        path = FONT_PATH_ICON if font_type == 'icon' else (FONT_PATH_BOLD if font_type == 'bold' else FONT_PATH_REGULAR)
        FONTS[key] = ImageFont.truetype(path, size)
    return FONTS[key]

VEHICLE_ICONS = {}
try:
    VEHICLE_ICONS = {
        'CAR': Image.open("assets/icons/CAR.png").convert("RGBA").resize((40, 40)).transpose(Image.FLIP_LEFT_RIGHT),
        'BIKE': Image.open("assets/icons/BIKE.png").convert("RGBA").resize((40, 40)).transpose(Image.FLIP_LEFT_RIGHT),
        'JET': Image.open("assets/icons/JET.png").convert("RGBA").rotate(-45, expand=True).resize((40, 40))
    }
except Exception as e:
    print(f"Warning: Could not load realistic icons: {e}")

def draw_glass_panel(frame, x1, y1, x2, y2, color=(42, 23, 15), alpha=0.5):
    overlay = frame.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), color, -1)
    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)

def draw_game_ui(frame, vehicle, obstacles, score, high_scores, difficulty, gesture, fps, webcam_img):
    # SLEEK FROST / MIDNIGHT ELECTRIC THEME (BGR Format)
    NAVY, CYAN, PURPLE, RED, LIGHT_GRAY = (30, 20, 15), (255, 200, 80), (150, 255, 50), (90, 50, 255), (245, 245, 245)
    
    frame[:, :] = NAVY
    t = time.time()
    offset = int(t * 50) % 60
    for i in range(-600, 1000, 60):
        cv2.line(frame, (i + offset, 0), (i + offset + 480, 480), (35, 20, 15), 1, cv2.LINE_AA)

    vx, vy = int(vehicle['x']), int(vehicle['y'])
    
    for obs in obstacles:
        ox, oy = int(obs['x']), int(obs['y'])
        cv2.rectangle(frame, (ox, oy), (ox + obs['w'], oy + obs['h']), (40, 40, 100), -1)
        cv2.rectangle(frame, (ox, oy), (ox + obs['w'], oy + obs['h']), RED, 1, cv2.LINE_AA)

    draw_glass_panel(frame, 0, 0, 640, 50, alpha=0.7, color=(15, 10, 10))
    cv2.line(frame, (0, 50), (640, 50), PURPLE, 1, cv2.LINE_AA)

    ges_color = LIGHT_GRAY; icon_char = "\uf256"
    if "UP" in gesture: ges_color = CYAN; icon_char = "\uf0a6" 
    elif "DOWN" in gesture: ges_color = RED; icon_char = "\uf6de" 
    elif "FORWARD" in gesture: ges_color = CYAN; icon_char = "\uf256" 

    draw_glass_panel(frame, 220, 420, 420, 470, alpha=0.8, color=(20, 20, 20))
    cv2.rectangle(frame, (220, 420), (420, 470), ges_color, 1, cv2.LINE_AA)
    
    if webcam_img is not None:
        webcam_resized = cv2.resize(webcam_img, (160, 120))
        cv2.rectangle(frame, (478, 358), (642, 482), PURPLE, 2, cv2.LINE_AA)
        frame[360:480, 480:640] = webcam_resized
        draw_glass_panel(frame, 485, 450, 635, 475, alpha=0.9, color=(0,0,0))
    
    pil_img = Image.fromarray(frame)
    draw = ImageDraw.Draw(pil_img)
    
    def put_text(txt, pos, color_bgr, f_type='bold', size=20, anchor='la'):
        color_rgb = (color_bgr[2], color_bgr[1], color_bgr[0]) 
        draw.text(pos, txt, font=get_font(f_type, size), fill=color_rgb, anchor=anchor)

    put_text("\uf091", (15, 12), CYAN, 'icon', 22)
    put_text(f"{score}", (50, 12), CYAN, 'bold', 22)
    
    put_text(f"HIGH: {max(score, high_scores[difficulty])}", (220, 15), LIGHT_GRAY, 'regular', 18)
    
    put_text("\uf62a", (470, 15), LIGHT_GRAY, 'icon', 18)
    put_text(f"{fps} FPS", (500, 15), LIGHT_GRAY, 'regular', 16)
    
    put_text("\uf080", (570, 15), PURPLE, 'icon', 18)
    put_text(f"{difficulty[:3]}", (595, 15), PURPLE, 'regular', 16)

    if gesture != "NO GESTURE":
        put_text(icon_char, (260, 432), ges_color, 'icon', 22)
    put_text(f"{gesture}", (300, 435), ges_color, 'bold', 16)

    v_type = vehicle.get('type', 'CAR')
    if v_type in VEHICLE_ICONS:
        img_icon = VEHICLE_ICONS[v_type]
        pil_img.paste(img_icon, (vx, vy-5), img_icon)
    else:
        v_icon = "\uf1b9" if v_type == 'CAR' else ("\uf21c" if v_type == 'BIKE' else "\uf0fb")
        put_text(v_icon, (vx+1, vy-2), CYAN, 'icon', 30)

    if webcam_img is not None:
        put_text("\uf030 LIVE", (560, 462), RED, 'bold', 12, anchor='mm')
    
    np.copyto(frame, np.array(pil_img))


def draw_start_screen(frame, high_scores, difficulty, vehicle_type):
    t = time.time()
    # SLEEK FROST / MIDNIGHT ELECTRIC THEME (BGR Format)
    NAVY, CYAN, PURPLE, RED, LIGHT_GRAY = (30, 20, 15), (255, 200, 80), (150, 255, 50), (90, 50, 255), (245, 245, 245)

    frame[:, :] = NAVY
    offset = int(t * 30) % 40
    for i in range(-600, 1000, 40):
        cv2.line(frame, (i + offset, 0), (i + offset + 480, 480), (52, 33, 20), 1, cv2.LINE_AA)

    draw_glass_panel(frame, 60, 40, 580, 440, alpha=0.9, color=(20, 20, 30))
    cv2.rectangle(frame, (60, 40), (580, 440), (80, 80, 80), 1, cv2.LINE_AA)
    
    pil_img = Image.fromarray(frame)
    draw = ImageDraw.Draw(pil_img)
    def put_text(txt, pos, color_bgr, f_type='bold', size=20, anchor='la'):
        color_rgb = (color_bgr[2], color_bgr[1], color_bgr[0]) 
        draw.text(pos, txt, font=get_font(f_type, size), fill=color_rgb, anchor=anchor)

    put_text("GESTURE DRIVE", (320, 80), CYAN, 'bold', 34, anchor='mm')
    put_text("NEURAL TRACKING SYSTEM", (320, 110), PURPLE, 'regular', 12, anchor='mm')

    # Controls
    put_text("\uf11b", (130, 160), LIGHT_GRAY, 'icon', 18)
    put_text("CONTROLS", (160, 160), LIGHT_GRAY, 'bold', 18)
    
    put_text("\uf0a6", (130, 200), CYAN, 'icon', 20)
    put_text("UP", (165, 200), CYAN, 'bold', 16)
    put_text("(Index Finger)", (210, 201), LIGHT_GRAY, 'regular', 14)
    
    put_text("\uf256", (130, 240), CYAN, 'icon', 20)
    put_text("FORWARD", (165, 240), CYAN, 'bold', 16)
    put_text("(Open Palm)", (260, 241), LIGHT_GRAY, 'regular', 14)

    put_text("\uf6de", (130, 280), CYAN, 'icon', 20)
    put_text("DOWN", (165, 280), CYAN, 'bold', 16)
    put_text("(Fist)", (230, 281), LIGHT_GRAY, 'regular', 14)

    # Config
    put_text("\uf013", (360, 160), LIGHT_GRAY, 'icon', 18)
    put_text("SETTINGS", (390, 160), LIGHT_GRAY, 'bold', 18)

    if vehicle_type in VEHICLE_ICONS:
        icon_small = VEHICLE_ICONS[vehicle_type].resize((24, 24))
        pil_img.paste(icon_small, (360, 198), icon_small)
    else:
        put_text("\uf1b9", (360, 200), PURPLE, 'icon', 20)
        
    put_text(f"MODEL: {vehicle_type}", (395, 200), PURPLE, 'bold', 16)
    put_text("[B/C/J] to Switch", (395, 220), LIGHT_GRAY, 'regular', 12)

    put_text("\uf080", (360, 260), PURPLE, 'icon', 20)
    put_text(f"LEVEL: {difficulty}", (395, 260), PURPLE, 'bold', 16)
    put_text("[1/2/3] to Switch", (395, 280), LIGHT_GRAY, 'regular', 12)

    current_high = high_scores[difficulty]
    if current_high > 0:
        put_text(f"BEST RECORD: {current_high}", (320, 360), CYAN, 'bold', 16, anchor='mm')

    # Start Button
    btn_color = (CYAN[0], CYAN[1], CYAN[2]) 
    draw.rounded_rectangle([200, 380, 440, 420], radius=8, outline=(btn_color[2], btn_color[1], btn_color[0]), width=2)
    put_text("PRESS [S] TO DEPLOY", (320, 400), btn_color, 'bold', 18, anchor='mm')
    
    np.copyto(frame, np.array(pil_img))


def draw_game_over_screen(frame, score, high_score):
    # SLEEK FROST / MIDNIGHT ELECTRIC THEME (BGR Format)
    NAVY, CYAN, PURPLE, RED, LIGHT_GRAY = (30, 20, 15), (255, 200, 80), (150, 255, 50), (90, 50, 255), (245, 245, 245)

    draw_glass_panel(frame, 0, 0, 640, 480, color=(0,0,0), alpha=0.9)
    draw_glass_panel(frame, 140, 100, 500, 380, alpha=1.0, color=(25,25,25))
    cv2.rectangle(frame, (140, 100), (500, 380), RED, 1, cv2.LINE_AA)

    pil_img = Image.fromarray(frame)
    draw = ImageDraw.Draw(pil_img)
    def put_text(txt, pos, color_bgr, f_type='bold', size=20, anchor='la'):
        color_rgb = (color_bgr[2], color_bgr[1], color_bgr[0]) 
        draw.text(pos, txt, font=get_font(f_type, size), fill=color_rgb, anchor=anchor)

    put_text("\uf071", (320, 135), RED, 'icon', 36, anchor='mm')
    put_text("CRITICAL OVERLOAD", (320, 175), RED, 'bold', 24, anchor='mm')

    put_text("FINAL SCORE", (320, 220), LIGHT_GRAY, 'regular', 14, anchor='mm')
    put_text(f"{score}", (320, 250), CYAN, 'bold', 34, anchor='mm')
    
    if score >= high_score and score > 0:
        put_text("NEW HIGH SCORE ACHIEVED!", (320, 290), PURPLE, 'bold', 14, anchor='mm')
    else:
        put_text(f"HIGH SCORE: {high_score}", (320, 290), LIGHT_GRAY, 'regular', 14, anchor='mm')

    draw.rounded_rectangle([180, 330, 300, 360], radius=4, outline=(CYAN[2], CYAN[1], CYAN[0]), width=1)
    put_text("[R] RESTART", (240, 345), CYAN, 'bold', 14, anchor='mm')
    
    draw.rounded_rectangle([340, 330, 460, 360], radius=4, outline=(RED[2], RED[1], RED[0]), width=1)
    put_text("[Q] QUIT", (400, 345), RED, 'bold', 14, anchor='mm')

    np.copyto(frame, np.array(pil_img))

def main():
    model_path = download_model()
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open webcam.")
        return
        
    cap.set(3, 640)
    cap.set(4, 480)
    
    # Initialize MediaPipe New Tasks API
    BaseOptions = mp.tasks.BaseOptions
    HandLandmarker = mp.tasks.vision.HandLandmarker
    HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
    
    options = HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=model_path),
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
        num_hands=1,
        min_hand_detection_confidence=0.75,
        min_hand_presence_confidence=0.75,
        min_tracking_confidence=0.75
    )
    
    with HandLandmarker.create_from_options(options) as landmarker:
        state = "START" 
        vehicle_type = "CAR"
        vehicle = {'x': 100, 'y': 240, 'vx': 0.0, 'vy': 0.0, 'type': vehicle_type}
        obstacles = []
        score = 0
        high_scores = {"EASY": 0, "INTERMEDIATE": 0, "TOUGH": 0}
        difficulty = "INTERMEDIATE" # Options: EASY, INTERMEDIATE, TOUGH
        start_time = 0
        stable_gesture = "NO GESTURE"
        gesture_history = deque(maxlen=6) # 6 frames temporal mode-filter for pure stability without deep latency
        p_time = 0 
        
        # Set the game window to fullscreen
        cv2.namedWindow("Gesture-Controlled Vehicle Game", cv2.WINDOW_NORMAL)
        cv2.setWindowProperty("Gesture-Controlled Vehicle Game", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        
        while True:
            success, img = cap.read()
            if not success:
                break
                
            img = cv2.flip(img, 1) 
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            # Use Image Mode
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
            result = landmarker.detect(mp_image)
            
            current_gesture = "NO GESTURE"
            
            if result.hand_landmarks:
                for hand_landmarks in result.hand_landmarks:
                    h, w, c = img.shape
                    
                    # Draw a bounding box for visualization
                    x_min, y_min = w, h
                    x_max, y_max = 0, 0
                    for lm in hand_landmarks:
                        x, y = int(lm.x * w), int(lm.y * h)
                        x_min, y_min = min(x_min, x), min(y_min, y)
                        x_max, y_max = max(x_max, x), max(y_max, y)
                        # Optionally draw small joint dots
                        cv2.circle(img, (x, y), 2, (100, 255, 100), -1)
                        
                    cv2.rectangle(img, (x_min - 20, y_min - 20), (x_max + 20, y_max + 20), (0, 255, 0), 2)
                    current_gesture = detect_gesture(hand_landmarks)
            
            gesture_history.append(current_gesture)
            # Statistical Majority Vote! (Filters out 1 or 2 frame tracking glitches perfectly)
            if len(gesture_history) > 0:
                stable_gesture = max(set(gesture_history), key=gesture_history.count)
                
            c_time = time.time()
            fps = int(1 / (c_time - p_time) if p_time else 0)
            p_time = c_time
            
            bg_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            key = cv2.waitKey(1) & 0xFF
            
            if state == "START":
                draw_start_screen(bg_frame, high_scores, difficulty, vehicle_type)
                if key == ord('1'): difficulty = "EASY"
                elif key == ord('2'): difficulty = "INTERMEDIATE"
                elif key == ord('3'): difficulty = "TOUGH"
                
                if key == ord('b'): vehicle_type = "BIKE"
                elif key == ord('c'): vehicle_type = "CAR"
                elif key == ord('j'): vehicle_type = "JET"
                
                if key == ord('s'):
                    state = "PLAYING"
                    start_time = time.time()
                    vehicle = {'x': 100, 'y': 240, 'vx': 0.0, 'vy': 0.0, 'type': vehicle_type}
                    obstacles = []
                    score = 0
                    
            elif state == "PLAYING":
                move_vehicle(vehicle, stable_gesture)
                generate_obstacles(obstacles, score, difficulty)
                
                for obs in obstacles:
                    obs['x'] -= obs['speed']
                obstacles = [obs for obs in obstacles if obs['x'] + obs['w'] > 0]
                
                score = int((time.time() - start_time) * 10)
                
                if check_collision(vehicle, obstacles):
                    state = "GAME_OVER"
                    if score > high_scores[difficulty]:
                        high_scores[difficulty] = score
                        
                draw_game_ui(bg_frame, vehicle, obstacles, score, high_scores, difficulty, stable_gesture, fps, img)
                
            elif state == "GAME_OVER":
                draw_game_ui(bg_frame, vehicle, obstacles, score, high_scores, difficulty, stable_gesture, fps, img)
                # Pass only the specific level's high score to the Game Over screen
                draw_game_over_screen(bg_frame, score, high_scores[difficulty])
                if key == ord('r'):
                     state = "START"
                     
            if key == ord('q'):
                break
                
            cv2.imshow("Gesture-Controlled Vehicle Game", bg_frame)

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
