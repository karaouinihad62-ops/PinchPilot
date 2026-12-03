import time
import math
import cv2
import numpy as np
import mediapipe as mp
import pyautogui

# ---------------- الإعدادات ----------------
# ملاحظة: 144p (256x144) صغيرة جدًا لتتبّع يدين معًا، لذلك الافتراضي 320x180.
# يمكنك إرجاعها إلى 256, 144 لكن قد يضيع تتبّع إحدى اليدين أثناء الزووم.
PROC_W, PROC_H = 320, 180
SHOW_W, SHOW_H = 768, 432      # حجم النافذة المعروضة فقط
FRAME_R = 25                   # الإطار الداخلي
SMOOTHENING = 6                # بين 5 و 7

PINCH_ON = 0.30                # أقل من هذا = قرص
PINCH_OFF = 0.45               # أكبر من هذا = إفلات
CLICK_HOLD = 0.20              # مدة القرص قبل النقر الأيسر
RIGHT_CLICK_MAX_HOLD = 0.6     # النقر الأيمن = قرصة قصيرة أقل من هذه المدة
RIGHT_CLICK_COOLDOWN = 0.5

SCROLL_SPEED = 3000
SCROLL_DEADZONE = 0.004
SCROLL_INVERT = False

ZOOM_SPEED = 1000
ZOOM_DEADZONE = 0.003
ZOOM_INVERT = False
ZOOM_PINCH_OFF = 0.70          # أثناء الزووم نتسامح أكثر مع انفتاح الأصابع
ZOOM_GRACE = 0.5               # ثوانٍ نبقى فيها في وضع الزووم إذا ضاعت يد لحظيًا

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = False

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    max_num_hands=2,
    model_complexity=0,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)

camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

screen_w, screen_h = pyautogui.size()

prev_x, prev_y = screen_w / 2, screen_h / 2
is_left_clicking = False
last_right_click = 0.0
pinch_start_left = None
pinch_start_right = None
right_consumed = False

zoom_active = False
zoom_lost = None
zoom_prev_dist = None
zoom_accum = 0.0

scroll_prev_y = None
scroll_accum = 0.0


def pinch_ratio(lm):
    """المسافة بين الإبهام والسبابة نسبةً إلى حجم الكف."""
    palm = math.hypot(lm[0].x - lm[9].x, lm[0].y - lm[9].y)
    if palm == 0:
        return 1.0
    d = math.hypot(lm[4].x - lm[8].x, lm[4].y - lm[8].y)
    return d / palm


def finger_up(lm, tip, pip):
    return lm[tip].y < lm[pip].y


def is_scroll_pose(lm):
    """السبابة والوسطى مرفوعتان، والبنصر والخنصر مثنيتان."""
    return (finger_up(lm, 8, 6) and finger_up(lm, 12, 10)
            and not finger_up(lm, 16, 14) and not finger_up(lm, 20, 18))


def release_left():
    global is_left_clicking, pinch_start_left
    if is_left_clicking:
        pyautogui.mouseUp(button='left')
        is_left_clicking = False
    pinch_start_left = None


try:
    while True:
        success, frame = camera.read()
        if not success:
            break

        frame = cv2.flip(frame, 1)
        frame = cv2.resize(frame, (PROC_W, PROC_H), interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)
        now = time.time()

        cv2.rectangle(frame, (FRAME_R, FRAME_R),
                      (PROC_W - FRAME_R, PROC_H - FRAME_R), (255, 0, 255), 1)

        # ---- تحديد اليدين حسب الموضع (وليس حسب تصنيف MediaPipe) ----
        # الصورة معكوسة: اليد التي على يمين الشاشة = يدك اليمنى (التحكم)
        hl_list = list(results.multi_hand_landmarks or [])
        for hl in hl_list:
            mp_drawing.draw_landmarks(frame, hl, mp_hands.HAND_CONNECTIONS)
        hl_list.sort(key=lambda h: h.landmark[0].x)

        ctrl_lm = other_lm = None
        if len(hl_list) == 2:
            other_lm = hl_list[0].landmark   # اليسرى (يسار الشاشة)
            ctrl_lm = hl_list[1].landmark    # اليمنى (يمين الشاشة)
        elif len(hl_list) == 1:
            ctrl_lm = hl_list[0].landmark    # يد واحدة = يد التحكم

        two_hands = ctrl_lm is not None and other_lm is not None
        mode = "NO HAND" if ctrl_lm is None else "MOVE"

        # ================= الزووم بكلتا اليدين =================
        zoom_ok = False
        if two_hands:
            thr = ZOOM_PINCH_OFF if zoom_active else PINCH_ON
            zoom_ok = (pinch_ratio(ctrl_lm) < thr and pinch_ratio(other_lm) < thr)

        if zoom_ok:
            zoom_lost = None
            if not zoom_active:
                release_left()
                pinch_start_right = None
                right_consumed = True
                pyautogui.keyDown('ctrl')
                zoom_active = True
                zoom_prev_dist = None
                zoom_accum = 0.0
        elif zoom_active:
            if zoom_lost is None:
                zoom_lost = now
            elif now - zoom_lost > ZOOM_GRACE:
                pyautogui.keyUp('ctrl')
                zoom_active = False
                zoom_lost = None

        if zoom_active:
            mode = "ZOOM"
            if zoom_ok:
                p1 = (int(ctrl_lm[8].x * PROC_W), int(ctrl_lm[8].y * PROC_H))
                p2 = (int(other_lm[8].x * PROC_W), int(other_lm[8].y * PROC_H))
                cv2.line(frame, p1, p2, (255, 255, 0), 1)
                dist = math.hypot(p1[0] - p2[0], p1[1] - p2[1]) / PROC_W
                if zoom_prev_dist is not None:
                    delta = dist - zoom_prev_dist
                    if abs(delta) > ZOOM_DEADZONE:
                        zoom_accum += delta * ZOOM_SPEED * (-1 if ZOOM_INVERT else 1)
                        steps = int(zoom_accum)
                        if steps != 0:
                            pyautogui.scroll(steps)   # Ctrl + عجلة = زووم
                            zoom_accum -= steps
                zoom_prev_dist = dist
            else:
                zoom_prev_dist = None

        else:
            # ================= التمرير =================
            scroll_lm = None
            for lm in (ctrl_lm, other_lm):
                if lm is not None and is_scroll_pose(lm):
                    scroll_lm = lm
                    break

            if scroll_lm is not None:
                mode = "SCROLL"
                release_left()
                pinch_start_right = None
                cy = (scroll_lm[8].y + scroll_lm[12].y) / 2
                if scroll_prev_y is not None:
                    dy = scroll_prev_y - cy   # اليد للأعلى = قيمة موجبة
                    if abs(dy) > SCROLL_DEADZONE:
                        scroll_accum += dy * SCROLL_SPEED * (-1 if SCROLL_INVERT else 1)
                        steps = int(scroll_accum)
                        if steps != 0:
                            pyautogui.scroll(steps)
                            scroll_accum -= steps
                scroll_prev_y = cy

            else:
                scroll_prev_y = None
                scroll_accum = 0.0

                # ====== يد التحكم: الحركة + الزر الأيسر + السحب ======
                if ctrl_lm is not None:
                    lm = ctrl_lm
                    ratio = pinch_ratio(lm)
                    ix, iy = int(lm[8].x * PROC_W), int(lm[8].y * PROC_H)

                    target_x = np.interp(ix, (FRAME_R, PROC_W - FRAME_R), (0, screen_w))
                    target_y = np.interp(iy, (FRAME_R, PROC_H - FRAME_R), (0, screen_h))
                    target_x = min(max(target_x, 2), screen_w - 2)
                    target_y = min(max(target_y, 2), screen_h - 2)

                    curr_x = prev_x + (target_x - prev_x) / SMOOTHENING
                    curr_y = prev_y + (target_y - prev_y) / SMOOTHENING
                    pyautogui.moveTo(curr_x, curr_y)
                    prev_x, prev_y = curr_x, curr_y

                    if ratio < PINCH_ON:
                        if pinch_start_left is None:
                            pinch_start_left = now
                        elif not is_left_clicking and now - pinch_start_left >= CLICK_HOLD:
                            pyautogui.mouseDown(button='left')
                            is_left_clicking = True
                    elif ratio > PINCH_OFF:
                        release_left()

                    if is_left_clicking:
                        cv2.circle(frame, (ix, iy), 4, (0, 255, 0), cv2.FILLED)

                # ====== اليد الثانية: النقر الأيمن (قرصة قصيرة) ======
                if other_lm is not None:
                    ratio = pinch_ratio(other_lm)
                    ix, iy = int(other_lm[8].x * PROC_W), int(other_lm[8].y * PROC_H)
                    if ratio < PINCH_ON:
                        cv2.circle(frame, (ix, iy), 4, (0, 0, 255), cv2.FILLED)
                        if pinch_start_right is None and not right_consumed:
                            pinch_start_right = now
                    elif ratio > PINCH_OFF:
                        if pinch_start_right is not None:
                            held = now - pinch_start_right
                            if (held <= RIGHT_CLICK_MAX_HOLD
                                    and now - last_right_click > RIGHT_CLICK_COOLDOWN):
                                pyautogui.rightClick()
                                last_right_click = now
                        pinch_start_right = None
                        right_consumed = False
                else:
                    pinch_start_right = None
                    right_consumed = False

        # إذا اختفت اليد المتحكمة أثناء الضغط نرفع الزر
        if ctrl_lm is None:
            release_left()

        # ---- شريط الحالة ----
        cv2.putText(frame, f"{mode}  hands:{len(hl_list)}", (5, 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        if ctrl_lm is not None:
            cv2.putText(frame, f"R:{pinch_ratio(ctrl_lm):.2f}", (5, PROC_H - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
        if other_lm is not None:
            cv2.putText(frame, f"L:{pinch_ratio(other_lm):.2f}", (PROC_W - 60, PROC_H - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)

        show = cv2.resize(frame, (SHOW_W, SHOW_H), interpolation=cv2.INTER_NEAREST)
        cv2.imshow("JARVIS - Dual Hand Mouse", show)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
finally:
    if is_left_clicking:
        pyautogui.mouseUp(button='left')
    if zoom_active:
        pyautogui.keyUp('ctrl')
    camera.release()
    cv2.destroyAllWindows()
