import customtkinter as ctk
import tkinter as tk
from PIL import Image, ImageTk
from pathlib import Path
import cv2
import random
import math
import shutil
import sys
import subprocess
import threading
import time

PASSWORD = "49"

WIDTH = 1100
HEIGHT = 700


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


BASE_DIR = get_base_dir()

FILES = {
    "login": "firstScreen.png",
    "background": "gamebg.png",
    "photo": "photo.png",
    "video": "video.mp4",
    "girl": "girl.png",
    "boy": "boy.png",
    "together": "together.png",
    "music": "song.m4a",
}

BTN_FG = "#B8334A"
BTN_HOVER = "#8F1D32"
BTN_BORDER = "#FF9EB0"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


def resolve_audio_file(filename: str) -> Path | None:
    candidates = [
        BASE_DIR / filename,
        BASE_DIR / filename.replace("а", "a"),
        BASE_DIR / "song.wav",
        BASE_DIR / "song.m4a",
        BASE_DIR / "song.m4а",
        BASE_DIR / "song.mp3",
    ]
    seen = set()
    for path in candidates:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        if path.exists() and path.is_file() and path.stat().st_size > 0:
            return path

    for ext in ("*.wav", "*.m4a", "*.mp3", "*.caf"):
        matches = sorted(BASE_DIR.glob(ext))
        if matches:
            return matches[0]
    return None


class MusicPlayer:
    def __init__(self, filename: str):
        self.filename = filename
        self.filepath = resolve_audio_file(filename)
        self.running = False
        self.process = None
        self.thread = None
        self._lock = threading.Lock()

    def start(self):
        with self._lock:
            if self.running and self.thread and self.thread.is_alive():
                return

            self.filepath = resolve_audio_file(self.filename)
            if self.filepath is None:
                return

            self.running = True
            path_str = str(self.filepath)

            if sys.platform == "darwin":
                player = "afplay" if shutil.which("afplay") else "ffplay"
                self.thread = threading.Thread(
                    target=self._loop_cmd, args=(player, path_str), daemon=True
                )
                self.thread.start()
            elif sys.platform == "win32":
                if self.filepath.suffix.lower() == ".wav":
                    import winsound
                    winsound.PlaySound(
                        path_str,
                        winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP
                    )
                elif shutil.which("ffplay"):
                    self.thread = threading.Thread(
                        target=self._loop_cmd, args=("ffplay", path_str), daemon=True
                    )
                    self.thread.start()
                else:
                    self.running = False
            else:
                player = "ffplay" if shutil.which("ffplay") else "mpg123"
                self.thread = threading.Thread(
                    target=self._loop_cmd, args=(player, path_str), daemon=True
                )
                self.thread.start()

    def _loop_cmd(self, player: str, path_str: str):
        fallback_used = False
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        while self.running:
            try:
                if player == "afplay":
                    cmd = ["afplay", path_str]
                elif player == "ffplay":
                    cmd = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path_str]
                else:
                    cmd = ["mpg123", "-q", path_str]

                self.process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    creationflags=creationflags
                )
                while self.running and self.process.poll() is None:
                    time.sleep(0.15)

                if not self.running:
                    break

                rc = self.process.returncode
                if rc not in (0, None, -15):
                    if player == "afplay" and not fallback_used and shutil.which("ffplay"):
                        player = "ffplay"
                        fallback_used = True
                        continue
                    break
            except Exception:
                break
            finally:
                self.process = None

        with self._lock:
            self.running = False

    def stop(self):
        with self._lock:
            self.running = False
            proc = self.process
            self.process = None

        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

        if sys.platform == "win32":
            try:
                import winsound
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass


class WinterStory:
    def __init__(self, root):
        self.root = root
        self.root.title("A little winter story")
        self.root.geometry(f"{WIDTH}x{HEIGHT}")
        self.root.resizable(False, False)
        self.root.configure(fg_color="#08090D")

        self.canvas = tk.Canvas(
            root, width=WIDTH, height=HEIGHT,
            bg="#08090D", highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

        self.images = {}
        self.sprite_originals = {}
        self.sprite_cache = {}
        self.snowflakes = []
        self.after_id = None
        self.music = MusicPlayer(FILES["music"])
        self.scene_running = False
        self.clicks = 0
        self.password_entry = None
        self.entry_window_id = None
        self.video_cap = None
        self.video_frame_img = None
        self.video_delay = 33

        self.load_images()
        self.show_login()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def load_images(self):
        for key in ("login", "background", "photo"):
            path = BASE_DIR / FILES[key]
            if not path.exists():
                continue
            try:
                image = Image.open(path).convert("RGB")
                image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
                self.images[key] = ImageTk.PhotoImage(image)
            except Exception:
                pass

        for key in ("girl", "boy", "together"):
            path = BASE_DIR / FILES[key]
            if not path.exists():
                continue
            try:
                self.sprite_originals[key] = Image.open(path).convert("RGBA")
            except Exception:
                pass

    def set_background(self, key=None, color="#08090D"):
        self.canvas.delete("all")
        self.canvas.configure(bg=color)
        if key and key in self.images:
            self.canvas.create_image(0, 0, image=self.images[key], anchor="nw", tags="bg")

    def stop_video(self):
        if self.video_cap is not None:
            try:
                self.video_cap.release()
            except Exception:
                pass
            self.video_cap = None
        self.video_frame_img = None

    def stop_scheduled_animation(self):
        if self.after_id is not None:
            try:
                self.root.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None
        self.scene_running = False
        self.stop_video()

    def create_rounded_rect(self, x1, y1, x2, y2, radius, **kwargs):
        r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
        points = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1, x2, y1 + r,
            x2, y2 - r,
            x2, y2, x2 - r, y2,
            x1 + r, y2,
            x1, y2, x1, y2 - r,
            x1, y1 + r,
            x1, y1, x1 + r, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, **kwargs)

    def create_rounded_button(self, cx, cy, width, height, text, command, font=("Georgia", 20, "bold"), tag="btn"):
        x1, y1 = cx - width / 2, cy - height / 2
        x2, y2 = cx + width / 2, cy + height / 2
        radius = height / 2

        bg_id = self.create_rounded_rect(
            x1, y1, x2, y2, radius,
            fill=BTN_FG, outline=BTN_BORDER, width=2,
            tags=(tag, f"{tag}_bg")
        )
        txt_id = self.canvas.create_text(
            cx, cy, text=text, font=font, fill="#FFF5F7",
            tags=(tag, f"{tag}_txt")
        )

        def on_enter(_event):
            self.canvas.itemconfig(bg_id, fill=BTN_HOVER)

        def on_leave(_event):
            self.canvas.itemconfig(bg_id, fill=BTN_FG)

        def on_click(_event):
            command()

        for item in (bg_id, txt_id):
            self.canvas.tag_bind(item, "<Enter>", on_enter)
            self.canvas.tag_bind(item, "<Leave>", on_leave)
            self.canvas.tag_bind(item, "<Button-1>", on_click)

        return bg_id, txt_id

    def show_login(self):
        self.stop_scheduled_animation()
        self.set_background("login", "#08090D")

        entry_w, entry_h = 310, 54
        cy_entry = int(HEIGHT * 0.66)
        self.create_rounded_rect(
            WIDTH / 2 - entry_w / 2, cy_entry - entry_h / 2,
            WIDTH / 2 + entry_w / 2, cy_entry + entry_h / 2,
            radius=27, fill="#240D14", outline=BTN_BORDER, width=2,
            tags="login_ui"
        )

        self.password_entry = tk.Entry(
            self.canvas,
            show="*",
            justify="center",
            font=("Arial", 18),
            bg="#240D14",
            fg="#FFF5F7",
            insertbackground="#FFF5F7",
            relief="flat",
            bd=0,
            highlightthickness=0
        )
        self.entry_window_id = self.canvas.create_window(
            WIDTH / 2, cy_entry,
            window=self.password_entry,
            width=entry_w - 36,
            height=entry_h - 14,
            tags="login_ui"
        )
        self.password_entry.bind("<Return>", lambda _event: self.check_password())

        self.create_rounded_button(
            WIDTH / 2, int(HEIGHT * 0.77),
            width=225, height=58,
            text="Enter",
            command=self.check_password,
            font=("Georgia", 20, "bold"),
            tag="login_btn"
        )

        self.error_id = self.canvas.create_text(
            WIDTH / 2, int(HEIGHT * 0.88), text="",
            font=("Arial", 23, "bold"), fill="#000000",
            tags="login_ui"
        )
        self.password_entry.focus_set()

    def check_password(self):
        if self.password_entry is None:
            return
        if self.password_entry.get() == PASSWORD:
            self.music.start()
            self.password_entry.destroy()
            self.password_entry = None
            self.show_winter_scene()
        else:
            self.canvas.itemconfig(self.error_id, text="Неверный пароль. Попробуй ещё раз")
            self.password_entry.delete(0, "end")

    def create_snow(self):
        self.snowflakes = []
        for _ in range(100):
            x = random.randint(0, WIDTH)
            y = random.randint(0, HEIGHT)
            size = random.randint(2, 5)
            item = self.canvas.create_oval(
                x, y, x + size, y + size,
                fill="#FFFFFF", outline="", tags="snow"
            )
            self.snowflakes.append({
                "id": item, "x": x, "y": y,
                "size": size, "speed": random.uniform(1.0, 3.0),
                "drift": random.uniform(-0.45, 0.45)
            })

    def update_snow(self):
        for flake in self.snowflakes:
            flake["y"] += flake["speed"]
            flake["x"] += flake["drift"] + math.sin(flake["y"] / 35) * 0.35
            if flake["y"] > HEIGHT:
                flake["y"] = -8
                flake["x"] = random.randint(0, WIDTH)
            self.canvas.coords(
                flake["id"],
                flake["x"], flake["y"],
                flake["x"] + flake["size"],
                flake["y"] + flake["size"]
            )

    def get_sprite_size(self, scale, character):
        original = self.sprite_originals.get(character)
        if original is None:
            return 80, 200
        base_h = 460 if character == "together" else 440
        target_h = max(35, int(base_h * scale / 1.1))
        ratio = original.width / original.height
        target_w = max(25, int(target_h * ratio))
        return target_w, target_h

    def draw_character(self, x, bottom_y, scale, character):
        original = self.sprite_originals.get(character)
        if original is None:
            self.canvas.create_text(
                x, bottom_y - 120,
                text=f"{character}.png",
                fill="white", font=("Arial", 15), tags="person"
            )
            return

        target_w, target_h = self.get_sprite_size(scale, character)
        cache_key = (character, target_w, target_h)

        if cache_key not in self.sprite_cache:
            resized = original.resize(
                (target_w, target_h), Image.Resampling.LANCZOS
            )
            self.sprite_cache[cache_key] = ImageTk.PhotoImage(resized)

        sprite = self.sprite_cache[cache_key]
        self.canvas.create_image(
            x, bottom_y - target_h / 2,
            image=sprite, tags=("person", "anim")
        )

    def show_winter_scene(self):
        self.stop_scheduled_animation()
        bg_key = "background" if "background" in self.images else None
        self.set_background(bg_key, "#050609")
        self.music.start()
        self.create_snow()

        self.scene_running = True
        self.scene_start = time.time()
        self.animate_meeting()

    def animate_meeting(self):
        if not self.scene_running:
            return

        elapsed = time.time() - self.scene_start
        self.canvas.delete("person")
        self.update_snow()

        boy_w, boy_h = self.get_sprite_size(1.0, "boy")
        girl_w, girl_h = self.get_sprite_size(1.0, "girl")

        mid_boy_bottom = HEIGHT / 2 + boy_h / 2
        mid_girl_bottom = HEIGHT / 2 + girl_h / 2
        target_bottom = 625

        if elapsed < 2.2:
            progress = elapsed / 2.2
            boy_x = (-boy_w / 2) + progress * (490 + boy_w / 2)
            girl_x = (WIDTH + girl_w / 2) - progress * (WIDTH + girl_w / 2 - 610)
            boy_y = mid_boy_bottom + progress * (target_bottom - mid_boy_bottom)
            girl_y = mid_girl_bottom + progress * (target_bottom - mid_girl_bottom)
            self.draw_character(boy_x, boy_y, 1.0, "boy")
            self.draw_character(girl_x, girl_y, 1.0, "girl")

        elif elapsed < 3.4:
            if "together" in self.sprite_originals:
                self.draw_character(WIDTH / 2, target_bottom, 1.05, "together")
            else:
                self.draw_character(490, target_bottom, 1.0, "boy")
                self.draw_character(610, target_bottom, 1.0, "girl")
                self.canvas.create_line(
                    530, 490, 570, 490,
                    fill="#E9C0AE", width=5, capstyle=tk.ROUND,
                    tags=("person", "anim")
                )

        elif elapsed < 5.6:
            progress = (elapsed - 3.4) / 2.2
            scale = max(0.12, 1.0 - progress * 0.88)
            bottom_y = target_bottom - progress * 310
            if "together" in self.sprite_originals:
                self.draw_character(WIDTH / 2, bottom_y, scale * 1.05, "together")
            else:
                boy_x = 490 + progress * 45
                girl_x = 610 - progress * 45
                self.draw_character(boy_x, bottom_y, scale, "boy")
                self.draw_character(girl_x, bottom_y, scale, "girl")

        else:
            self.scene_running = False
            self.create_rounded_button(
                WIDTH / 2, int(HEIGHT * 0.84),
                width=110, height=74,
                text="➜",
                command=self.show_ornament,
                font=("Arial", 34, "bold"),
                tag="next_btn"
            )
            return

        self.after_id = self.root.after(25, self.animate_meeting)

    def show_ornament(self):
        self.stop_scheduled_animation()
        self.canvas.delete("next_btn")

        bg_key = "background" if "background" in self.images else None
        self.set_background(bg_key, "#050609")
        self.clicks = 0

        self.draw_ornament()
        self.counter_id = self.canvas.create_text(
            WIDTH / 2, 600, text="0 / 5",
            font=("Georgia", 22), fill="white"
        )
        self.canvas.tag_bind("ornament", "<Button-1>", self.click_ornament)

    def draw_ornament(self):
        self.canvas.delete("ornament")
        self.canvas.create_rectangle(
            525, 245, 575, 285,
            fill="#D9B76A", outline="#F6D991", width=2,
            tags="ornament"
        )
        self.canvas.create_oval(
            435, 275, 665, 505,
            fill="#C63E59", outline="#F3C3CE", width=5,
            tags="ornament"
        )
        self.canvas.create_oval(
            470, 305, 515, 350,
            fill="#F8A8B5", outline="", tags="ornament"
        )
        self.canvas.create_text(
            550, 395, text="★",
            font=("Arial", 72), fill="#FFD978",
            tags="ornament"
        )

    def click_ornament(self, event=None):
        self.clicks += 1
        self.canvas.itemconfig(self.counter_id, text=f"{self.clicks} / 5")

        if self.clicks < 5:
            sparkle = self.canvas.create_text(
                random.randint(450, 650),
                random.randint(290, 490),
                text="✦", font=("Arial", 25),
                fill="#FFE5A5", tags="sparkle"
            )
            self.root.after(250, lambda: self.canvas.delete(sparkle))
        else:
            self.break_ornament()

    def break_ornament(self):
        self.canvas.delete("ornament")
        self.canvas.delete("sparkle")

        for _ in range(45):
            x = random.randint(435, 665)
            y = random.randint(275, 505)
            size = random.randint(3, 8)
            self.canvas.create_oval(
                x, y, x + size, y + size,
                fill=random.choice(
                    ["#F6D991", "#F2A5B5", "#FFFFFF", "#D75D73"]
                ), outline="", tags="shards"
            )

        self.root.after(900, self.show_video)

    def show_video(self):
        self.stop_scheduled_animation()
        self.set_background(None, "#08090D")
        video_path = BASE_DIR / FILES["video"]

        if not video_path.exists():
            self.show_final()
            return

        self.video_cap = cv2.VideoCapture(str(video_path))
        if not self.video_cap.isOpened():
            self.stop_video()
            self.show_final()
            return

        fps = self.video_cap.get(cv2.CAP_PROP_FPS)
        self.video_delay = max(15, int(1000 / fps)) if fps and fps > 1 else 33

        self.canvas.create_rectangle(
            140, 58, 960, 642,
            fill="#140A0E", outline="#D5B58D",
            width=6, tags="video_scene"
        )
        self.video_item = self.canvas.create_image(
            WIDTH / 2, 350, tags="video_scene"
        )

        self.scene_running = True
        self.animate_video()

    def animate_video(self):
        if not self.scene_running or self.video_cap is None:
            return

        ok, frame = self.video_cap.read()
        if not ok:
            self.stop_video()
            self.slide_to_final()
            return

        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(frame)
        img.thumbnail((780, 540), Image.Resampling.LANCZOS)

        self.video_frame_img = ImageTk.PhotoImage(img)
        self.canvas.itemconfig(self.video_item, image=self.video_frame_img)

        self.after_id = self.root.after(self.video_delay, self.animate_video)

    def slide_to_final(self):
        self.slide_step = 0
        self.slide_video()

    def slide_video(self):
        if self.slide_step >= 45:
            self.show_final()
            return

        self.canvas.move("video_scene", -28, 0)
        self.slide_step += 1
        self.after_id = self.root.after(20, self.slide_video)

    def show_final(self):
        self.stop_scheduled_animation()
        bg_key = "background" if "background" in self.images else None
        self.set_background(bg_key, "#08090D")
        self.create_snow()

        self.final_text_1 = self.canvas.create_text(
            WIDTH / 2, HEIGHT / 2 - 44,
            text="Я тебя очень люблю!",
            font=("Georgia", 48, "bold italic"),
            fill="#D90429",
            tags="final_text"
        )
        self.final_text_2 = self.canvas.create_text(
            WIDTH / 2, HEIGHT / 2 + 38,
            text="С Новым годом!",
            font=("Georgia", 44, "bold"),
            fill="#9B111E",
            tags="final_text"
        )

        self.final_sparks = []
        for _ in range(38):
            x = random.randint(150, WIDTH - 150)
            y = random.randint(120, HEIGHT - 120)
            glyph = random.choice(["✦", "✧", "✶", "·"])
            color = random.choice(["#D90429", "#9B111E", "#B81D24", "#6A040F"])
            size = random.randint(14, 28)
            item = self.canvas.create_text(
                x, y, text=glyph,
                font=("Arial", size, "bold"),
                fill=color, tags="sparks"
            )
            self.final_sparks.append({
                "id": item,
                "phase": random.uniform(0, math.pi * 2),
                "speed": random.uniform(0.12, 0.25),
            })

        self.final_tick = 0
        self.scene_running = True
        self.animate_final()

    def animate_final(self):
        if not self.scene_running:
            return

        self.final_tick += 1
        self.update_snow()

        palette = ["#D90429", "#9B111E", "#B81D24", "#6A040F"]
        for spark in self.final_sparks:
            spark["phase"] += spark["speed"]
            idx = int((math.sin(spark["phase"]) + 1) * 0.5 * (len(palette) - 1))
            self.canvas.itemconfig(spark["id"], fill=palette[idx])

        if self.final_tick % 6 == 0:
            burst = self.canvas.create_text(
                random.randint(240, WIDTH - 240),
                random.randint(180, HEIGHT - 180),
                text="✦", font=("Arial", random.randint(18, 30)),
                fill="#D90429", tags="burst"
            )
            self.root.after(350, lambda item=burst: self.canvas.delete(item))

        self.after_id = self.root.after(45, self.animate_final)

    def close(self):
        self.stop_scheduled_animation()
        self.music.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = ctk.CTk()
    app = WinterStory(root)
    root.mainloop()