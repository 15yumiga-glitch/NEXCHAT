"""Minimal always-on-top NEX DIVE desktop companion."""
import json, re, threading, time, tkinter as tk
from tkinter import messagebox, simpledialog, filedialog
from PIL import ImageTk
from screen_control import capture_primary_screen, map_preview_to_screen, click_primary_screen, press_key, press_navigation_key_for_duration, move_mouse_relative, set_process_dpi_awareness, list_visible_windows
from vision import analyze_screen, locate_click_target, vision_model_available
from exploration import plan_exploration_step, is_visual_exploration_request
from observation_memory import record_observation, recent_observations
from speech_output import speak_text, stop_speech
from voice import RealtimeVoiceListener, next_action_segment, next_learned_trigger, normalize_live_text
from learning import parse_routine_steps, normalize_key
from brain import wants_visual_click
from screen_control import validate_key
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
API = "http://127.0.0.1:8765"
EXPECTED_AGENT_VERSION = "1.6.0"


class DiveWindow:
    def __init__(self, root):
        self.root = root
        self.busy = False
        self.last_trigger = ""
        self.last_user_task = ""
        self.cancel_requested = threading.Event()
        self.screen_image = None
        self.preview_photo = None
        self.screen_control_enabled = False
        self.target_window_hwnd = None
        self.target_window_title = ""
        self.screen_capture_id = 0
        self.screen_capture_time = 0.0
        self.voice_mode_active = False
        self.voice_listener = None
        self.voice_last_dispatched = ""
        self.voice_pending_phrases = []
        self.voice_triggers = []
        self.expanded = False
        self.agent_connected = False
        self.agent_probe_running = False
        self.startup_practice_started = False
        self.practice_running = False
        self.practice_schedule_id = None
        self.observation_active = False
        self.observation_job_id = None
        self.observation_busy = False
        self.speech_output_enabled = True
        self.speech_process = None
        self.last_spoken_reply = ""
        self.chat_history = []

        root.title("NEX DIVE")
        root.geometry("420x58")
        root.minsize(320, 58)
        root.resizable(False, False)
        root.attributes("-topmost", True)
        root.configure(bg="#0b1220")
        # Start near the top-center; the user can drag it anywhere afterward.
        initial_x = max(0, (root.winfo_screenwidth() - 420) // 2)
        root.geometry(f"420x58+{initial_x}+18")

        # Compact floating capsule, shown by default.
        self.mini_frame = tk.Frame(root, bg="#101827", padx=7, pady=4,
                                   highlightthickness=1, highlightbackground="#26364d")
        self.mini_frame.pack(fill="both", expand=True)
        mini_left = tk.Frame(self.mini_frame, bg="#101827")
        mini_left.pack(side="left", fill="y")
        self.mini_title = tk.Label(mini_left, text="✦ NEX DIVE",
                                   fg="#e8f1ff", bg="#101827",
                                   font=("Segoe UI", 9, "bold"))
        self.mini_title.pack(side="left", padx=(2, 8))
        self.mini_status_label = tk.Label(mini_left, text="●",
                                          fg="#aab8ca", bg="#101827",
                                          font=("Segoe UI", 8))
        self.mini_status_label.pack(side="left")
        self.mini_live_label = tk.Label(
            mini_left, text="마이크 연결 준비 중", fg="#cbd5e1", bg="#101827",
            font=("Malgun Gothic", 9), anchor="w", width=34,
        )
        self.mini_live_label.pack(side="left", fill="x", expand=True, padx=(8, 4))
        self.mini_voice_button = tk.Button(
            self.mini_frame, text="🎙", command=self.voice_input,
            bg="#176044", fg="white", activebackground="#21845d",
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 9), width=2, takefocus=True, cursor="hand2",
        )
        self.mini_voice_button.pack(side="right", padx=(5, 0))
        self.expand_button = tk.Button(
            self.mini_frame, text="↗", command=self.toggle_expanded,
            bg="#244b78", fg="white", activebackground="#3475b8",
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 10, "bold"), width=2, takefocus=True, cursor="hand2",
        )
        self.mini_vision_button = tk.Button(
            self.mini_frame, text="◉", command=self.toggle_screen_observation,
            bg="#244b78", fg="white", activebackground="#3475b8",
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 9), width=2, takefocus=True, cursor="hand2",
        )
        self.mini_vision_button.pack(side="right", padx=(5, 0))
        self.expand_button.pack(side="right", padx=(5, 0))
        self.exit_button = tk.Button(
            self.mini_frame, text="×", command=self.exit_app,
            bg="#7f343b", fg="white", activebackground="#a3444c",
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 10, "bold"), width=2, takefocus=True, cursor="hand2",
        )
        self.exit_button.pack(side="right", padx=(5, 0))
        for widget in (self.mini_frame, self.mini_title, self.mini_status_label):
            widget.bind("<ButtonPress-1>", self.begin_drag)
            widget.bind("<B1-Motion>", self.drag_window)

        # Full controls are kept in a separate frame and only packed when expanded.
        self.main_frame = tk.Frame(root, bg="#17191f")
        head = tk.Frame(self.main_frame, bg="#20232b", padx=12, pady=9)
        head.pack(fill="x")
        tk.Label(head, text="NEX DIVE", fg="white", bg="#20232b",
                 font=("Segoe UI", 13, "bold")).pack(side="left")
        self.agent_status_label = tk.Label(
            head, text="● 연결 확인 중", fg="#aab8ca",
            bg="#20232b", font=("Segoe UI", 9),
        )
        self.agent_status_label.pack(side="right", padx=(8, 10))
        tk.Button(
            head, text="작게 접기", command=self.toggle_expanded,
            bg="#343a46", fg="white", activebackground="#4b5563",
            relief="flat", bd=0, padx=10, pady=4, takefocus=True,
        ).pack(side="right")

        self.log = tk.Text(
            self.main_frame, bg="#17191f", fg="#e5e7eb",
            insertbackground="white", relief="flat", wrap="word",
            padx=12, pady=10, state="disabled", height=8,
            font=("Malgun Gothic", 10),
        )
        self.log.pack(fill="both", expand=True, padx=4, pady=(4, 6))

        screen = tk.LabelFrame(
            self.main_frame, text="내 화면 — 요청할 때만 로컬 캡처",
            bg="#20232b", fg="#e5e7eb", padx=8, pady=7, height=235,
        )
        screen.pack(fill="x", expand=False, padx=10, pady=(0, 8))
        screen.pack_propagate(False)
        screen_tools = tk.Frame(screen, bg="#20232b")
        screen_tools.pack(fill="x")
        tk.Button(
            screen_tools, text="화면 새로 보기", command=self.refresh_screen,
            bg="#343a46", fg="white", activebackground="#4b5563",
            relief="flat", padx=8, pady=5, takefocus=True,
        ).pack(side="left")
        tk.Button(
            screen_tools, text="로컬 AI 분석", command=self.analyze_current_screen,
            bg="#315b80", fg="white", activebackground="#3d76a5",
            relief="flat", padx=8, pady=5, takefocus=True,
        ).pack(side="left", padx=4)
        self.control_button = tk.Button(
            screen_tools, text="화면 조작: 꺼짐",
            command=self.toggle_screen_control, bg="#7f343b", fg="white",
            activebackground="#a3444c", relief="flat", padx=8, pady=5,
            takefocus=True,
        )
        self.control_button.pack(side="left", padx=5)
        self.target_window_button = tk.Button(
            screen_tools, text="대상 창 선택",
            command=self.select_target_window, bg="#343a46", fg="white",
            activebackground="#4b5563", relief="flat", padx=8, pady=5,
            takefocus=True,
        )
        self.target_window_button.pack(side="left", padx=4)
        self.screen_status = tk.Label(
            screen_tools, text="화면 캡처 안 함",
            bg="#20232b", fg="#aab8ca", font=("Segoe UI", 8),
        )
        self.screen_status.pack(side="left", padx=5)
        self.observation_button = tk.Button(
            screen_tools, text="화면 관찰 시작", command=self.toggle_screen_observation,
            bg="#315b80", fg="white", activebackground="#3d76a5",
            relief="flat", padx=8, pady=5, takefocus=True,
        )
        self.observation_button.pack(side="right", padx=4)

        key_tools = tk.Frame(screen, bg="#20232b")
        key_tools.pack(fill="x", pady=(5, 0))
        tk.Button(
            key_tools, text="AI 클릭 위치 찾기", command=self.find_click_target,
            bg="#315b80", fg="white", activebackground="#3d76a5",
            relief="flat", padx=8, pady=4, takefocus=True,
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            key_tools, text="키 직접 지정",
            command=self.send_custom_key,
            bg="#343a46", fg="white", activebackground="#4b5563",
            relief="flat", padx=10, pady=5, takefocus=True, cursor="hand2",
        ).pack(side="left", padx=(0, 6))
        tk.Label(
            key_tools, text="A · F5 · Ctrl+Shift+S · Space 등",
            bg="#20232b", fg="#9ca3af", font=("Segoe UI", 8),
        ).pack(side="left")
        self.preview = tk.Label(
            screen, text="‘화면 새로 보기’를 누르면 이곳에 미리보기가 표시돼.",
            bg="#111318", fg="#9ca3af", width=72, height=7,
        )
        self.preview.pack(fill="both", expand=True, pady=(6, 0))
        self.preview.bind("<Button-1>", self.on_preview_click)

        bottom = tk.Frame(self.main_frame, bg="#20232b", padx=10, pady=9)
        bottom.pack(fill="x")
        self.entry_var = tk.StringVar()
        self.entry = tk.Entry(
            bottom, textvariable=self.entry_var, bg="#303541",
            fg="white", insertbackground="white", relief="flat",
            font=("Malgun Gothic", 10),
        )
        self.entry.pack(fill="x", ipady=8)
        self.entry.bind("<Return>", lambda _event: self.send())
        tools = tk.Frame(bottom, bg="#20232b")
        tools.pack(fill="x", pady=(7, 0))
        tk.Button(
            tools, text="가르치기", command=self.teach,
            bg="#343a46", fg="white", activebackground="#4b5563",
            relief="flat", padx=9, pady=6, takefocus=True,
        ).pack(side="left")
        tk.Button(
            tools, text="배운 작업", command=self.show_tasks,
            bg="#343a46", fg="white", activebackground="#4b5563",
            relief="flat", padx=9, pady=6, takefocus=True,
        ).pack(side="left", padx=5)
        tk.Button(
            tools, text="중지", command=self.stop,
            bg="#7f343b", fg="white", activebackground="#a3444c",
            relief="flat", padx=10, pady=6, takefocus=True,
        ).pack(side="left")
        self.practice_button = tk.Button(
            tools, text="자가 연습", command=self.run_practice,
            bg="#244b78", fg="white", activebackground="#3475b8",
            relief="flat", padx=9, pady=6, takefocus=True,
        )
        self.practice_button.pack(side="left", padx=5)
        tk.Button(
            tools, text="학습 데이터", command=self.show_training_data,
            bg="#343a46", fg="white", activebackground="#4b5563",
            relief="flat", padx=9, pady=6, takefocus=True,
        ).pack(side="left", padx=3)
        self.speech_button = tk.Button(
            tools, text="음성 답변: 켜짐", command=self.toggle_speech_output,
            bg="#276749", fg="white", activebackground="#4b5563",
            relief="flat", padx=9, pady=6, takefocus=True,
        )
        self.speech_button.pack(side="right", padx=5)
        self.voice_button = tk.Button(
            tools, text="음성 입력", command=self.voice_input,
            bg="#276749", fg="white", activebackground="#21845d",
            relief="flat", padx=9, pady=6, takefocus=True,
        )
        self.voice_button.pack(side="right", padx=5)
        tk.Button(
            tools, text="보내기", command=self.send,
            bg="#315bce", fg="white", activebackground="#4778eb",
            relief="flat", padx=12, pady=6, takefocus=True,
        ).pack(side="right")

        root.protocol("WM_DELETE_WINDOW", self.close)
        self.write("NEX DIVE", "글로 작업을 알려줘. 배운 작업은 다음부터 바로 실행할 수 있어.")
        self.write("안내", "평소에는 작은 플로팅 창으로 대기해. ↗ 버튼을 누르면 대화와 작업 도구가 열려. 마이크는 🎙 버튼으로 켜고 끌 수 있어.")
        self.root.after(400, self.check_agent_connection)
        # Start the microphone automatically; the visible mic button always provides a mute switch.
        self.root.after(1400, self.voice_input)
        self.root.after(2200, self.check_local_vision_model)

    def begin_drag(self, event):
        self._drag_offset_x = event.x_root - self.root.winfo_x()
        self._drag_offset_y = event.y_root - self.root.winfo_y()

    def drag_window(self, event):
        if not hasattr(self, "_drag_offset_x"):
            return
        x = event.x_root - self._drag_offset_x
        y = event.y_root - self._drag_offset_y
        self.root.geometry(f"+{x}+{y}")

    def toggle_expanded(self):
        if self.expanded:
            self.main_frame.pack_forget()
            self.mini_frame.pack(fill="both", expand=True)
            self.root.resizable(False, False)
            self.root.minsize(320, 58)
            self.root.geometry("420x58")
            self.expanded = False
            return
        self.mini_frame.pack_forget()
        self.main_frame.pack(fill="both", expand=True)
        self.root.resizable(True, True)
        self.root.minsize(680, 600)
        self.root.geometry("860x700")
        self.expanded = True

    def check_agent_connection(self):
        if self.agent_probe_running:
            return
        self.agent_probe_running = True

        def probe():
            connected = False
            server_version = None
            try:
                req = Request(API + "/health", headers={"Accept": "application/json"})
                with urlopen(req, timeout=1.5) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                    server_version = str(payload.get("version", "unknown"))
                    connected = bool(payload.get("ok")) and server_version == EXPECTED_AGENT_VERSION
            except (URLError, HTTPError, TimeoutError, ValueError, OSError):
                connected = False

            def apply_result():
                self.agent_probe_running = False
                self.agent_connected = connected
                if connected:
                    self.mini_status_label.configure(text="●", fg="#45d483")
                    self.agent_status_label.configure(text=f"● LOCAL AGENT v{EXPECTED_AGENT_VERSION}", fg="#45d483")
                elif server_version and server_version != EXPECTED_AGENT_VERSION:
                    self.mini_status_label.configure(text="●", fg="#f0b45c")
                    self.agent_status_label.configure(
                        text=f"● 구버전 에이전트 v{server_version} · 실행기 재시작 필요",
                        fg="#f0b45c",
                    )
                else:
                    self.mini_status_label.configure(text="●", fg="#f07878")
                    self.agent_status_label.configure(text="● LOCAL AGENT 연결 끊김", fg="#f07878")
                if connected and not self.startup_practice_started:
                    self.startup_practice_started = True
                    self.root.after(1200, self.run_practice)
                self.root.after(4000, self.check_agent_connection)

            try:
                self.root.after(0, apply_result)
            except tk.TclError:
                pass

        threading.Thread(target=probe, name="NEX-DIVE-health", daemon=True).start()

    def refresh_screen(self):
        self.screen_capture_id += 1
        self.screen_capture_time = time.monotonic()
        self.screen_image = None
        self.preview.configure(image="", text="화면을 불러오는 중…")
        self.preview_photo = None
        try:
            self.screen_image = capture_primary_screen()
            width, height = self.screen_image.size
            self.screen_photo_size = (width, height)
            preview = self.screen_image.copy()
            preview.thumbnail((680, 420))
            self.preview_photo = ImageTk.PhotoImage(preview)
            self.preview.configure(image=self.preview_photo, text="", width=0, height=0, cursor="crosshair" if self.screen_control_enabled else "")
            self.screen_status.configure(text=f"로컬 화면 {width}×{height} · 저장/전송 안 함")
        except (OSError, RuntimeError) as exc:
            self.screen_status.configure(text="화면 미리보기 실패")
            messagebox.showerror("NEX DIVE 화면", str(exc), parent=self.root)

    def analyze_current_screen(self):
        if self.screen_image is None:
            messagebox.showinfo("NEX DIVE", "먼저 ‘화면 새로 보기’를 눌러 화면을 캡처해 줘.", parent=self.root)
            return
        image_copy = self.screen_image.copy()
        self.screen_status.configure(text="로컬 비전 AI 분석 중…")
        threading.Thread(target=self.process_screen_analysis, args=(image_copy,), daemon=True).start()

    def process_screen_analysis(self, image_copy):
        try:
            description = analyze_screen(image_copy)
            self.root.after(0, self.write, "NEX VISION", description)
            self.root.after(0, self.screen_status.configure, {"text": "로컬 AI 분석 완료 · 이미지 전송은 PC 내부에서만"})
        except (RuntimeError, ValueError) as exc:
            self.root.after(0, self.write, "NEX VISION", str(exc))
            self.root.after(0, self.screen_status.configure, {"text": "로컬 AI 분석 실패"})

    def check_local_vision_model(self):
        """Auto-enable continuous observation only when the requested local model exists."""
        def probe():
            available = vision_model_available()
            try:
                self.root.after(0, self.apply_vision_model_status, available)
            except tk.TclError:
                pass
        threading.Thread(target=probe, name="NEX-DIVE-vision-health", daemon=True).start()

    def apply_vision_model_status(self, available):
        if available and not self.observation_active:
            self.write("NEX VISION", "로컬 비전 모델을 확인했어. 실시간 화면 관찰을 시작할게. ◉ 버튼으로 언제든 중지할 수 있어.")
            self.toggle_screen_observation()
        elif not available:
            self.screen_status.configure(text="로컬 비전 모델 연결 대기 · Ollama 설정은 나중에 진행")

    def toggle_screen_observation(self):
        self.observation_active = not self.observation_active
        if self.observation_active:
            self.observation_button.configure(text="화면 관찰 중지", bg="#9a5b24")
            self.mini_vision_button.configure(text="◉", bg="#9a5b24")
            self.screen_status.configure(text="화면 관찰 중 · 반복 캡처 · 로컬 분석")
            self.write("NEX VISION", "화면 관찰을 시작했어. 화면 설명만 기록하고 클릭이나 키 입력은 하지 않아. 버튼이나 중지 명령으로 언제든 멈출 수 있어.")
            self.observe_screen_once()
        else:
            self.stop_screen_observation()

    def stop_screen_observation(self):
        self.observation_active = False
        if self.observation_job_id is not None:
            try:
                self.root.after_cancel(self.observation_job_id)
            except tk.TclError:
                pass
            self.observation_job_id = None
        if hasattr(self, "observation_button"):
            self.observation_button.configure(text="화면 관찰 시작", bg="#315b80")
        self.mini_vision_button.configure(text="◉", bg="#244b78")
        if hasattr(self, "screen_status"):
            self.screen_status.configure(text="화면 관찰 중지됨")

    def observe_screen_once(self):
        if not self.observation_active or self.observation_busy:
            return
        self.observation_busy = True
        def worker():
            try:
                image = capture_primary_screen()
                description = analyze_screen(image)
                note = record_observation(description)
                self.root.after(0, self.finish_screen_observation, note, None)
            except (RuntimeError, ValueError, OSError) as exc:
                self.root.after(0, self.finish_screen_observation, None, str(exc))
        threading.Thread(target=worker, name="NEX-DIVE-screen-watch", daemon=True).start()

    def finish_screen_observation(self, note, error):
        self.observation_busy = False
        if error:
            self.screen_status.configure(text="화면 관찰 실패 · 재시도 대기")
        else:
            self.screen_status.configure(text="화면 분석 완료 · 로컬 텍스트 메모 업데이트")
        if self.observation_active:
            try:
                self.observation_job_id = self.root.after(2500, self.observe_screen_once)
            except tk.TclError:
                self.observation_job_id = None

    def find_click_target(self):
        if self.screen_image is None or time.monotonic() - self.screen_capture_time > 120:
            messagebox.showinfo("NEX DIVE", "화면 캡처가 없거나 오래됐어. 먼저 ‘화면 새로 보기’를 눌러 줘.", parent=self.root)
            return
        if not self.screen_control_enabled:
            messagebox.showinfo("NEX DIVE", "AI가 찾은 위치를 클릭하려면 먼저 ‘화면 조작’ 허용을 켜 줘.", parent=self.root)
            return
        instruction = simpledialog.askstring(
            "NEX DIVE AI 클릭",
            "화면에서 어떤 요소를 찾아 클릭할까?\n예: 설정 버튼",
            parent=self.root,
        )
        if not instruction:
            return
        image_copy = self.screen_image.copy()
        capture_id = self.screen_capture_id
        self.screen_status.configure(text="로컬 AI가 클릭 위치를 찾는 중…")
        threading.Thread(
            target=self.process_click_target,
            args=(image_copy, instruction, capture_id),
            daemon=True,
        ).start()

    def process_click_target(self, image_copy, instruction, capture_id):
        try:
            target = locate_click_target(image_copy, instruction)
            self.root.after(0, self.confirm_ai_click, target, capture_id)
        except (RuntimeError, ValueError, OSError) as exc:
            self.root.after(0, self.write, "NEX VISION", str(exc))
            self.root.after(0, self.screen_status.configure, {"text": "AI 클릭 위치 탐색 실패"})

    def confirm_visual_click_from_worker(self, target, capture_id):
        """Wait for the user confirmation dialog to finish before continuing a plan."""
        completed = threading.Event()
        outcome = {"confirmed": False}

        def ask():
            try:
                outcome["confirmed"] = self.confirm_ai_click(target, capture_id)
            finally:
                completed.set()

        self.root.after(0, ask)
        while not completed.wait(0.1):
            if self.cancel_requested.is_set():
                return False
        return outcome["confirmed"]

    def confirm_ai_click(self, target, capture_id):
        if capture_id != self.screen_capture_id or self.screen_image is None or time.monotonic() - self.screen_capture_time > 120:
            self.screen_status.configure(text="화면이 바뀌어서 이전 분석 결과를 폐기했어. 다시 캡처해 줘.")
            return False
        if not target.get("found"):
            self.write("NEX VISION", target.get("reason", "요청한 대상을 찾지 못했어."))
            self.screen_status.configure(text="AI가 클릭 대상을 찾지 못했어.")
            return False
        if not self.screen_control_enabled:
            self.screen_status.configure(text="화면 조작이 꺼져 있어 클릭하지 않았어.")
            return False
        x, y = target["x"], target["y"]
        from PIL import ImageDraw
        marked = self.screen_image.copy()
        draw = ImageDraw.Draw(marked)
        radius = max(12, min(marked.size) // 45)
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline="#ff3b30", width=5)
        marked.thumbnail((680, 420))
        self.preview_photo = ImageTk.PhotoImage(marked)
        self.preview.configure(image=self.preview_photo, text="")
        reason = target.get("reason", "요청한 요소로 추정한 위치")
        if not messagebox.askyesno(
            "NEX DIVE AI 클릭 확인",
            f"AI가 찾은 위치 ({x}, {y})를 표시했어.\n{reason}\n이 위치를 실제로 한 번 클릭할까?",
            parent=self.root,
        ):
            self.screen_status.configure(text="AI 클릭을 취소했어.")
            return False
        try:
            self.root.attributes("-topmost", False)
            try:
                click_primary_screen(x, y, enabled=self.screen_control_enabled)
            finally:
                self.root.attributes("-topmost", True)
            self.screen_status.configure(text=f"AI 위치 클릭 완료 · ({x}, {y})")
            self.screen_image = None
            self.preview.configure(image="", text="화면이 바뀌었을 수 있어. 다시 새로고침 해 줘.")
            self.preview_photo = None
            self.screen_capture_id += 1
            return True
        except (OSError, PermissionError, ValueError) as exc:
            messagebox.showerror("NEX DIVE AI 클릭", str(exc), parent=self.root)
            return False

    def toggle_screen_control(self):
        self.screen_control_enabled = not self.screen_control_enabled
        if self.screen_control_enabled:
            self.control_button.configure(text="화면 조작: 허용됨", bg="#276749")
            self.preview.configure(cursor="crosshair")
            self.screen_status.configure(text="조작 허용 · 클릭마다 확인")
            self.write("NEX DIVE", "화면 조작을 켰어. 미리보기에서 누른 위치를 실제 화면에서 클릭하기 전에 매번 확인할게.")
        else:
            self.control_button.configure(text="화면 조작: 꺼짐", bg="#7f343b")
            self.preview.configure(cursor="")
            self.screen_status.configure(text="화면 조작 꺼짐")
            self.write("NEX DIVE", "화면 조작을 껐어.")

    def ensure_screen_control_permission(self):
        if self.screen_control_enabled:
            return True
        approved = messagebox.askyesno(
            "NEX DIVE 화면 조작 허용",
            "이 명령을 수행하기 위해 선택한 프로그램에 키 입력을 보낼 수 있도록 허용할까?\n"
            "허용해도 각 키 입력 직전에 다시 확인할게. ‘중지’를 누르면 허용이 꺼져.",
            parent=self.root,
        )
        if not approved:
            return False
        self.toggle_screen_control()
        return True

    def select_target_window(self, on_selected=None, on_cancel=None):
        try:
            windows = list_visible_windows()
        except OSError as exc:
            messagebox.showerror("NEX DIVE 대상 창", str(exc), parent=self.root)
            if on_cancel: on_cancel()
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("키 입력 대상 창 선택")
        dialog.geometry("420x360")
        dialog.transient(self.root)
        dialog.attributes("-topmost", True)
        tk.Label(dialog, text="키 입력을 받을 창을 선택해 줘.", bg="#20232b", fg="white", padx=10, pady=8).pack(fill="x")
        listing = tk.Listbox(dialog, bg="#17191f", fg="#e5e7eb", selectbackground="#5865f2")
        listing.pack(fill="both", expand=True, padx=10, pady=8)
        for _hwnd, title in windows:
            listing.insert("end", title)
        if windows:
            listing.selection_set(0)
        else:
            listing.insert("end", "선택할 수 있는 창이 없어.")
        def choose():
            selection = listing.curselection()
            if not selection or not windows:
                return
            self.target_window_hwnd, self.target_window_title = windows[selection[0]]
            self.target_window_button.configure(text=f"대상: {self.target_window_title[:16]}")
            dialog.destroy()
            if on_selected: on_selected()
        actions = tk.Frame(dialog, bg="#20232b", padx=10, pady=8); actions.pack(fill="x")
        tk.Button(actions, text="선택", command=choose, bg="#276749", fg="white", relief="flat", padx=12, pady=6).pack(side="right")
        def cancel_selection():
            dialog.destroy()
            if on_cancel: on_cancel()
        dialog.protocol("WM_DELETE_WINDOW", cancel_selection)
        tk.Button(actions, text="취소", command=cancel_selection, bg="#343a46", fg="white", relief="flat", padx=12, pady=6).pack(side="right", padx=6)

    def send_custom_key(self):
        if not self.ensure_screen_control_permission():
            return

        def ask_for_key():
            raw = simpledialog.askstring(
                "NEX DIVE — 키 직접 지정",
                "보낼 키 또는 조합을 입력해 줘. 예: A, F5, Ctrl+Shift+S, Space",
                parent=self.root,
            )
            if not raw:
                return
            try:
                key = validate_key(raw)
            except (TypeError, ValueError) as exc:
                messagebox.showwarning(
                    "NEX DIVE 키 입력",
                    f"지원하지 않는 키 조합이야: {exc}",
                    parent=self.root,
                )
                return
            self.on_key_press(key)

        if not self.target_window_hwnd:
            self.select_target_window(on_selected=ask_for_key)
        else:
            ask_for_key()

    def show_training_data(self):
        try:
            examples = self.request("/v1/practice/examples").get("examples", [])
            status = self.request("/v1/practice/status")
        except (URLError, HTTPError, TimeoutError, ValueError) as exc:
            messagebox.showerror("NEX DIVE 학습 데이터", f"데이터를 불러오지 못했어: {exc}", parent=self.root)
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("NEX DIVE — 학습 데이터")
        dialog.geometry("640x460")
        dialog.minsize(520, 340)
        dialog.transient(self.root)
        dialog.configure(bg="#20232b")

        last_run = status.get("last_run") or {}
        summary = (
            f"사용자 학습 데이터 {len(examples)}개 · 자체 연습 {status.get('runs', 0)}회"
        )
        if last_run:
            summary += (
                f" · 최근 연습 {last_run.get('passed', 0)}/"
                f"{last_run.get('total', 0)} 성공"
            )
        tk.Label(
            dialog, text=summary, bg="#20232b", fg="#7fe0a4",
            anchor="w", padx=12, pady=10,
        ).pack(fill="x")

        body = tk.Frame(dialog, bg="#20232b", padx=12, pady=6)
        body.pack(fill="both", expand=True)
        listing = tk.Listbox(
            body, bg="#111827", fg="#e5e7eb",
            selectbackground="#315bce", activestyle="dotbox",
            exportselection=False,
        )
        listing.pack(side="left", fill="both", expand=True)
        scrollbar = tk.Scrollbar(body, command=listing.yview)
        scrollbar.pack(side="right", fill="y")
        listing.configure(yscrollcommand=scrollbar.set)

        details = tk.Text(
            dialog, height=7, bg="#17191f", fg="#dbeafe",
            relief="flat", wrap="word", padx=10, pady=8,
            state="disabled",
        )
        details.pack(fill="x", padx=12, pady=(4, 10))

        if not examples:
            listing.insert("end", "아직 저장된 예제가 없어. ‘가르치기’에서 작업을 저장하면 쌓여.")
        else:
            for example in examples:
                listing.insert("end", f"{example.get('text', '(명령 없음)')}  ·  {example.get('source', 'user')}")
        
        def show_example(_event=None):
            selected = listing.curselection()
            if not selected or selected[0] >= len(examples):
                return
            example = examples[selected[0]]
            steps = []
            for step in example.get("steps", []):
                if step.get("action") == "open-app":
                    steps.append(f"앱 실행: {step.get('app')}")
                elif step.get("action") == "press-key":
                    steps.append(f"키 입력: {step.get('key')}")
            text = (
                f"명령: {example.get('text', '')}\n"
                f"저장 출처: {example.get('source', '')}\n"
                f"실행 순서: {' → '.join(steps)}"
            )
            details.configure(state="normal")
            details.delete("1.0", "end")
            details.insert("end", text)
            details.configure(state="disabled")

        listing.bind("<<ListboxSelect>>", show_example)
        if examples:
            listing.selection_set(0)
            show_example()
        tk.Button(
            dialog, text="닫기", command=dialog.destroy,
            bg="#343a46", fg="white", relief="flat",
            padx=14, pady=7, takefocus=True,
        ).pack(anchor="e", padx=12, pady=(0, 10))

    def run_practice(self):
        if self.practice_running:
            return
        if not self.agent_connected:
            self.write("NEX PRACTICE", "로컬 에이전트에 연결되지 않아 연습을 시작하지 못했어.")
            return
        self.practice_running = True
        self.practice_button.configure(text="연습 중…", state="disabled")
        self.write("NEX PRACTICE", "가상 테스트 환경에서 명령 해석을 연습하고 있어. 실제 PC 조작은 하지 않아.")

        def worker():
            try:
                response = self.request("/v1/practice/run", {})
                report = response.get("report", {})
                self.root.after(0, self.finish_practice, report, None)
            except (URLError, HTTPError, TimeoutError, ValueError, KeyError) as exc:
                self.root.after(0, self.finish_practice, None, str(exc))

        threading.Thread(target=worker, name="NEX-DIVE-practice", daemon=True).start()

    def finish_practice(self, report, error):
        self.practice_running = False
        self.practice_button.configure(text="자가 연습", state="normal")
        if error:
            self.write("NEX PRACTICE", f"연습 실패: {error}")
            return
        passed = report.get("passed", 0)
        total = report.get("total", 0)
        failed = report.get("failed", 0)
        examples = report.get("dataset_examples", 0)
        new_examples = report.get("new_training_examples", 0)
        learned = report.get("learned_from_practice", 0)
        self.write(
            "NEX PRACTICE",
            f"연습 완료 · 성공 {passed}/{total} · 실패 {failed} · "
            f"새 학습 예시 {new_examples}개 · 스스로 익힌 표현 {learned}개 · "
            f"전체 학습 데이터 {examples}개",
        )
        self.schedule_autonomous_practice()
        if failed:
            for item in report.get("failures", [])[:5]:
                self.write("연습에서 찾은 문제", f"{item.get('text')}\n예상: {item.get('expected')}\n실제: {item.get('actual', item.get('error'))}")

    def schedule_autonomous_practice(self):
        """Repeat only bounded sandbox evaluation while the desktop agent is open."""
        if self.practice_schedule_id is not None:
            return
        try:
            self.practice_schedule_id = self.root.after(15 * 60 * 1000, self._run_scheduled_practice)
        except tk.TclError:
            self.practice_schedule_id = None

    def _run_scheduled_practice(self):
        self.practice_schedule_id = None
        if self.agent_connected and not self.busy and not self.practice_running:
            self.run_practice()
        else:
            self.schedule_autonomous_practice()

    def on_key_press(self, key):
        if not self.ensure_screen_control_permission():
            return
        if not self.target_window_hwnd:
            messagebox.showinfo("NEX DIVE", "먼저 ‘대상 창 선택’에서 키를 보낼 창을 골라 줘.", parent=self.root)
            return
        if not messagebox.askyesno(
            "NEX DIVE 키보드 조작 확인",
            f"선택한 창 ‘{self.target_window_title}’에 {key} 키를 한 번 보낼까?",
            parent=self.root,
        ):
            return
        try:
            self.root.attributes("-topmost", False)
            try:
                press_key(key, enabled=self.screen_control_enabled, target_hwnd=self.target_window_hwnd)
            finally:
                self.root.attributes("-topmost", True)
            self.screen_status.configure(text=f"{key} 키 전송 · 화면 확인 필요")
        except (OSError, PermissionError, ValueError) as exc:
            messagebox.showerror("NEX DIVE 키보드 조작", str(exc), parent=self.root)

    def on_preview_click(self, event):
        if not self.screen_control_enabled:
            self.screen_status.configure(text="먼저 ‘화면 조작’ 허용을 켜 줘.")
            return
        if self.screen_image is None or time.monotonic() - self.screen_capture_time > 120:
            self.screen_status.configure(text="먼저 화면을 새로 보기 해 줘.")
            return
        widget_width = max(1, self.preview.winfo_width())
        widget_height = max(1, self.preview.winfo_height())
        image_width, image_height = self.preview_photo.width(), self.preview_photo.height()
        offset_x = max(0, (widget_width - image_width) // 2)
        offset_y = max(0, (widget_height - image_height) // 2)
        px, py = event.x - offset_x, event.y - offset_y
        if not (0 <= px < image_width and 0 <= py < image_height):
            return
        screen_x, screen_y = map_preview_to_screen(
            px, py, image_width, image_height,
            self.screen_photo_size[0], self.screen_photo_size[1],
        )
        if not messagebox.askyesno(
            "NEX DIVE 화면 조작 확인",
            f"실제 화면의 ({screen_x}, {screen_y}) 위치를 한 번 클릭할까?",
            parent=self.root,
        ):
            return
        try:
            self.root.attributes("-topmost", False)
            try:
                click_primary_screen(screen_x, screen_y, enabled=self.screen_control_enabled)
            finally:
                self.root.attributes("-topmost", True)
            self.screen_status.configure(text=f"클릭 실행 · ({screen_x}, {screen_y}) · 새로고침 필요")
            self.screen_image = None
            self.preview.configure(image="", text="화면이 바뀌었을 수 있어. 다시 새로고침 해 줘.")
            self.preview_photo = None
        except (OSError, PermissionError, ValueError) as exc:
            messagebox.showerror("NEX DIVE 화면 조작", str(exc), parent=self.root)

    def voice_input(self):
        if self.voice_mode_active:
            self.voice_mode_active = False
            listener, self.voice_listener = self.voice_listener, None
            if listener:
                listener.stop()
            self.voice_button.configure(text="음성 입력", bg="#276749")
            self.mini_voice_button.configure(text="🎙", bg="#176044")
            self.mini_live_label.configure(text="마이크 꺼짐", fg="#cbd5e1")
            self.screen_status.configure(text="마이크 꺼짐")
            self.write("NEX DIVE", "실시간 음성 인식을 중지했어.")
            return
        self.voice_mode_active = True
        self.voice_last_dispatched = ""
        self.refresh_voice_triggers()
        self.voice_button.configure(text="음성 듣는 중 · 끄기", bg="#9a5b24")
        self.mini_voice_button.configure(text="●", bg="#9a5b24")
        self.mini_live_label.configure(text="마이크 연결 중 · 말해 주세요", fg="#9be6b0")
        self.screen_status.configure(text="마이크 준비 중 · PC 내부 실시간 음성 인식")
        self.voice_listener = RealtimeVoiceListener(
            on_text=self.on_voice_text,
            on_state=self.on_voice_state,
            on_utterance_end=self.on_voice_utterance_end,
        )
        self.voice_listener.start()
        self.write("NEX DIVE", "마이크가 켜졌어. 말하는 중 명령이 인식되면 문장이 끝나기 전에도 실행을 시작해. 버튼을 다시 누르면 마이크가 꺼져.")

    def refresh_voice_triggers(self):
        try:
            tasks = self.request("/v1/tasks").get("tasks", [])
            self.voice_triggers = [
                task.get("trigger", "") for task in tasks
                if isinstance(task, dict) and isinstance(task.get("trigger"), str)
            ]
        except (URLError, HTTPError, TimeoutError, ValueError):
            self.voice_triggers = []

    def on_voice_state(self, state):
        try:
            self.root.after(0, self.update_voice_state, state)
        except tk.TclError:
            pass

    def update_voice_state(self, state):
        self.screen_status.configure(text=state)
        if state.startswith("음성 엔진이 설치되지"):
            self.mini_live_label.configure(text="음성 엔진 설치 필요", fg="#f0b45c")
            self.voice_mode_active = False
            self.voice_button.configure(text="음성 입력", bg="#276749")
            self.mini_voice_button.configure(text="🎙", bg="#176044")
            self.write("설치 안내", "PowerShell에서 다음 명령을 실행해 줘: py -m pip install -r requirements-voice.txt")
        elif state.startswith("듣는 중") or state.startswith("음성 인식 준비 완료"):
            self.mini_live_label.configure(text="듣는 중 · 말해 주세요", fg="#9be6b0")
        elif state.startswith("음성 인식 오류:"):
            self.mini_live_label.configure(text="마이크 오류 · 설정 필요", fg="#f0b45c")
            self.voice_mode_active = False
            self.voice_button.configure(text="음성 입력", bg="#276749")
            self.mini_voice_button.configure(text="🎙", bg="#176044")
            self.write("음성 오류", state)

    def on_voice_text(self, text):
        try:
            self.root.after(0, self.handle_voice_text, text)
        except tk.TclError:
            pass

    def on_voice_utterance_end(self):
        try:
            self.root.after(0, setattr, self, "voice_last_dispatched", "")
        except tk.TclError:
            pass

    def handle_voice_text(self, text):
        if not self.voice_mode_active:
            return
        normalized = normalize_live_text(text)
        spoken = normalize_live_text(self.last_spoken_reply)
        speech_running = self.speech_process is not None and self.speech_process.poll() is None
        stop_words = ("멈춰", "중지", "취소", "그만")
        # Ignore the beginning of our own TTS transcript, but let explicit stop
        # words or a clearly different user utterance interrupt the reply.
        if speech_running and spoken and spoken.startswith(normalized) and not any(word in normalized for word in stop_words):
            return
        self.entry_var.set(text)
        self.mini_live_label.configure(text=text[-100:], fg="#e8f1ff")
        if speech_running:
            stop_speech(self.speech_process)
            self.speech_process = None
        phrase = next_action_segment(self.voice_last_dispatched, text)
        if not phrase:
            phrase = next_learned_trigger(self.voice_last_dispatched, text, self.voice_triggers)
        if not phrase:
            self.screen_status.configure(text=f"실시간 인식 중: {text[-55:]}")
            return
        self.voice_last_dispatched = normalize_live_text(text)
        self.mini_live_label.configure(text=f"처리 중 · {phrase[:80]}", fg="#9bc7ff")
        if any(word in phrase for word in ("멈춰", "중지", "취소", "그만")):
            self.stop()
            return
        if self.busy:
            if len(self.voice_pending_phrases) < 5:
                self.voice_pending_phrases.append(phrase)
                self.write("NEX DIVE", f"다음 음성 명령을 대기열에 넣었어: {phrase}")
                self.screen_status.configure(text=f"음성 명령 대기 중 · {len(self.voice_pending_phrases)}개")
            else:
                self.screen_status.configure(text="음성 명령 대기열이 가득 찼어. 작업이 끝난 뒤 다시 말해 줘.")
            return
        self.entry_var.set("")
        self.write("실시간 음성 명령", phrase)
        self.busy = True
        self.cancel_requested.clear()
        screen_snapshot = self.screen_image.copy() if self.screen_image is not None else None
        capture_id = self.screen_capture_id
        threading.Thread(
            target=self.process_phrase,
            args=(phrase, screen_snapshot, capture_id),
            daemon=True,
        ).start()

    def toggle_speech_output(self):
        self.speech_output_enabled = not self.speech_output_enabled
        if not self.speech_output_enabled and self.speech_process is not None:
            stop_speech(self.speech_process)
            self.speech_process = None
        if self.speech_output_enabled:
            self.speech_button.configure(text="음성 답변: 켜짐", bg="#276749")
            self.write("NEX DIVE", "음성 답변을 켰어. 앞으로 AI 답변을 Windows 기본 음성으로 읽어 줄게.")
        else:
            self.speech_button.configure(text="음성 답변: 꺼짐", bg="#343a46")
            self.write("NEX DIVE", "음성 답변을 껐어.")

    def deliver_reply(self, who, text):
        self.write(who, text)
        self.last_spoken_reply = text
        self.mini_live_label.configure(text=("AI: " + text.replace("\n", " "))[:100], fg="#8fc7ff")
        if self.speech_output_enabled and text:
            def worker():
                try:
                    self.speech_process = speak_text(text)
                except (RuntimeError, OSError, ValueError) as exc:
                    try:
                        self.root.after(0, self.write, "NEX 음성", str(exc))
                    except tk.TclError:
                        pass
            threading.Thread(target=worker, name="NEX-DIVE-speech", daemon=True).start()

    def write(self, who, text):
        self.log.configure(state="normal"); self.log.insert("end", f"{who}\n{text}\n\n"); self.log.see("end"); self.log.configure(state="disabled")
    def request(self, path, payload=None, timeout=8):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        req = Request(API+path, data=data, headers={"Content-Type":"application/json"} if data else {})
        with urlopen(req, timeout=timeout) as res: return json.loads(res.read().decode("utf-8"))
    def begin_teaching(self):
        self.voice_pending_phrases.clear()
        if self.voice_mode_active:
            self.voice_input()
        self.teach()

    def teach(self, initial_trigger=None, initial_steps=None):
        dialog = tk.Toplevel(self.root)
        dialog.title("NEX DIVE — 단계별로 가르치기")
        dialog.geometry("560x500")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg="#20232b")

        tk.Label(dialog, text="어떤 말로 이 작업을 실행할까?",
                 bg="#20232b", fg="white", anchor="w",
                 padx=14, pady=8).pack(fill="x")
        trigger_var = tk.StringVar(value=initial_trigger or self.last_trigger)
        trigger_entry = tk.Entry(dialog, textvariable=trigger_var,
                                 bg="#17191f", fg="white",
                                 insertbackground="white", relief="flat")
        trigger_entry.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(dialog, text="실행 순서를 한 단계씩 추가해 줘. 등록한 순서대로 실행돼.",
                 bg="#20232b", fg="#cbd5e1", anchor="w",
                 padx=14).pack(fill="x")

        steps = []
        labels = {
            "notepad": "메모장 열기", "calculator": "계산기 열기",
            "paint": "그림판 열기", "explorer": "파일 탐색기 열기", "musescore": "MuseScore 열기",
            "ENTER": "Enter 키", "TAB": "Tab 키", "ESC": "Esc 키",
            "UP": "위쪽 화살표", "DOWN": "아래쪽 화살표",
            "LEFT": "왼쪽 화살표", "RIGHT": "오른쪽 화살표",
        }
        listing = tk.Listbox(dialog, bg="#17191f", fg="#e5e7eb",
                             selectbackground="#5865f2",
                             activestyle="dotbox", height=10,
                             exportselection=False)
        listing.pack(fill="both", expand=True, padx=14, pady=10)

        def render_steps():
            listing.delete(0, "end")
            for index, step in enumerate(steps, 1):
                value = step.get("app") or step.get("key")
                listing.insert("end", f"{index}. {labels.get(value, value)}")

        def add_step(kind):
            choices = (["메모장", "계산기", "그림판", "파일 탐색기", "뮤즈스코어"]
                       if kind == "app" else
                       ["Enter", "Tab", "Esc", "위쪽", "아래쪽", "왼쪽", "오른쪽",
                        "직접 지정: A, F5, Ctrl+Shift+S, Space, Backspace"])
            chosen = simpledialog.askstring(
                "단계 추가",
                ("추가할 키 이름 또는 조합을 입력해 줘:\n" + " · ".join(choices)) if kind == "key"
                else ("추가할 앱을 정확히 입력해 줘:\n" + " · ".join(choices)),
                parent=dialog,
            )
            if not chosen:
                return
            try:
                parsed = parse_routine_steps(chosen)
                if len(parsed) != 1 or (kind == "app" and "app" not in parsed[0]) or (kind == "key" and "key" not in parsed[0]):
                    raise ValueError("WRONG_STEP_TYPE")
                if len(steps) >= 8:
                    messagebox.showinfo("단계 추가", "한 작업에는 최대 8단계까지 저장할 수 있어.", parent=dialog)
                    return
                steps.extend(parsed)
                render_steps()
            except ValueError:
                messagebox.showwarning("단계 추가", "목록에 있는 앱 또는 키만 추가할 수 있어.", parent=dialog)

        def remove_step():
            selected = listing.curselection()
            if selected:
                steps.pop(selected[0])
                render_steps()

        def move_step(offset):
            selected = listing.curselection()
            if not selected:
                return
            index = selected[0]
            target = index + offset
            if not 0 <= target < len(steps):
                return
            steps[index], steps[target] = steps[target], steps[index]
            render_steps()
            listing.selection_set(target)

        if initial_steps:
            try:
                steps.extend(parse_routine_steps(initial_steps))
            except ValueError:
                pass
        render_steps()

        controls = tk.Frame(dialog, bg="#20232b", padx=14)
        controls.pack(fill="x")
        for title, callback in [
            ("앱 추가", lambda: add_step("app")),
            ("키 추가", lambda: add_step("key")),
            ("위로", lambda: move_step(-1)),
            ("아래로", lambda: move_step(1)),
            ("선택 삭제", remove_step),
        ]:
            tk.Button(controls, text=title, command=callback,
                      bg="#343a46", fg="white", relief="flat",
                      padx=8, pady=6).pack(side="left", padx=(0, 5), pady=6)

        footer = tk.Frame(dialog, bg="#20232b", padx=14, pady=12)
        footer.pack(fill="x")

        def save():
            trigger = trigger_var.get().strip()
            if not trigger:
                messagebox.showwarning("NEX DIVE", "실행할 음성 명령을 입력해 줘.", parent=dialog)
                return
            if not 1 <= len(steps) <= 8:
                messagebox.showwarning("NEX DIVE", "1~8개의 단계를 추가해 줘.", parent=dialog)
                return
            try:
                existing = self.request("/v1/tasks").get("tasks", [])
                same = next((task for task in existing
                             if normalize_key(task.get("trigger", "")) == normalize_key(trigger)), None)
                if same and not messagebox.askyesno(
                    "NEX DIVE 학습",
                    f"'{same.get('trigger', trigger)}' 작업이 이미 있어. 새 순서로 덮어쓸까?",
                    parent=dialog,
                ):
                    return
                self.request("/v1/learn", {"trigger": trigger, "steps": steps})
                self.last_trigger = trigger
                self.refresh_voice_triggers()
                self.write("NEX LEARNING", f"'{trigger}' 작업을 {len(steps)}단계로 저장했어.")
                dialog.destroy()
            except (URLError, HTTPError, TimeoutError, ValueError) as exc:
                messagebox.showerror("NEX DIVE", f"학습 저장 실패: {exc}", parent=dialog)

        tk.Button(footer, text="작업 저장", command=save,
                  bg="#315b80", fg="white", relief="flat",
                  padx=16, pady=8).pack(side="right")
        tk.Button(footer, text="취소", command=dialog.destroy,
                  bg="#343a46", fg="white", relief="flat",
                  padx=16, pady=8).pack(side="right", padx=8)
        trigger_entry.focus_set()

    def show_tasks(self):
        try:
            tasks = self.request("/v1/tasks").get("tasks", [])
            if not tasks:
                self.write("NEX MEMORY", "아직 저장된 작업이 없어.")
                return
        except (URLError, HTTPError, TimeoutError, ValueError) as exc:
            messagebox.showerror("NEX DIVE", f"기억을 불러오지 못했어: {exc}")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("NEX MEMORY — 배운 작업 관리")
        dialog.geometry("560x420")
        dialog.transient(self.root)
        dialog.configure(bg="#20232b")
        tk.Label(dialog, text="저장된 작업", bg="#20232b", fg="white",
                 font=("Segoe UI", 11, "bold"), padx=12, pady=10).pack(fill="x")
        body = tk.Frame(dialog, bg="#20232b", padx=12, pady=6)
        body.pack(fill="both", expand=True)
        listing = tk.Listbox(body, bg="#17191f", fg="#e5e7eb",
                             selectbackground="#5865f2", activestyle="dotbox",
                             exportselection=False)
        listing.pack(side="left", fill="both", expand=True)
        scrollbar = tk.Scrollbar(body, command=listing.yview)
        scrollbar.pack(side="right", fill="y")
        listing.configure(yscrollcommand=scrollbar.set)
        detail = tk.Label(dialog, text="작업을 선택하면 실행 순서를 볼 수 있어.",
                          bg="#20232b", fg="#cbd5e1", justify="left",
                          anchor="w", padx=14, pady=8)
        detail.pack(fill="x")

        def render():
            listing.delete(0, "end")
            for task in tasks:
                listing.insert("end", task.get("trigger", "(이름 없음)"))
            if tasks:
                listing.selection_set(0)
                show_detail()

        def show_detail(_event=None):
            selected = listing.curselection()
            if not selected or selected[0] >= len(tasks):
                detail.configure(text="작업을 선택하면 실행 순서를 볼 수 있어.")
                return
            task = tasks[selected[0]]
            labels = {"notepad": "메모장", "calculator": "계산기",
                      "paint": "그림판", "explorer": "파일 탐색기"}
            steps = []
            for step in task.get("steps", []):
                if step.get("action") == "open-app":
                    steps.append(labels.get(step.get("app"), step.get("app", "앱")))
                elif step.get("action") == "press-key":
                    steps.append(step.get("key", "키"))
            detail.configure(text=f"실행 순서: {' → '.join(steps)}")

        def run_selected():
            selected = listing.curselection()
            if not selected:
                return
            trigger = tasks[selected[0]].get("trigger", "")
            if self.busy:
                messagebox.showinfo("NEX DIVE", "다른 작업이 실행 중이야. 끝난 뒤 다시 실행해 줘.", parent=dialog)
                return
            if not messagebox.askyesno(
                "배운 작업 실행",
                f"'{trigger}' 작업을 실행할까?\n앱 실행 및 키 입력 단계가 순서대로 진행돼.",
                parent=dialog,
            ):
                return
            dialog.destroy()
            self.entry_var.set(trigger)
            self.send()

        def edit_selected():
            selected = listing.curselection()
            if not selected:
                return
            task = tasks[selected[0]]
            app_labels = {"notepad": "메모장", "calculator": "계산기",
                          "paint": "그림판", "explorer": "파일 탐색기"}
            key_labels = {"ENTER": "Enter", "TAB": "Tab", "ESC": "Esc",
                          "UP": "위쪽", "DOWN": "아래쪽", "LEFT": "왼쪽", "RIGHT": "오른쪽"}
            values = []
            for step in task.get("steps", []):
                if step.get("action") == "open-app":
                    values.append(app_labels.get(step.get("app"), step.get("app", "")))
                elif step.get("action") == "press-key":
                    values.append(key_labels.get(step.get("key"), step.get("key", "")))
            trigger = task.get("trigger", "")
            dialog.destroy()
            self.teach(trigger, ", ".join(value for value in values if value))

        def delete_selected():
            selected = listing.curselection()
            if not selected:
                return
            index = selected[0]
            trigger = tasks[index].get("trigger", "")
            if not messagebox.askyesno("배운 작업 삭제", f"'{trigger}' 작업을 삭제할까?\n이 작업은 다시 가르쳐야 해.", parent=dialog):
                return
            try:
                result = self.request("/v1/forget", {"trigger": trigger})
                if not result.get("removed"):
                    messagebox.showinfo("NEX MEMORY", "이미 삭제되었거나 찾을 수 없는 작업이야.", parent=dialog)
                    return
                tasks.pop(index)
                self.refresh_voice_triggers()
                self.write("NEX MEMORY", f"'{trigger}' 작업을 삭제했어.")
                if not tasks:
                    dialog.destroy()
                    return
                render()
            except (URLError, HTTPError, TimeoutError, ValueError) as exc:
                messagebox.showerror("NEX DIVE", f"작업 삭제 실패: {exc}", parent=dialog)

        listing.bind("<<ListboxSelect>>", show_detail)
        actions = tk.Frame(dialog, bg="#20232b", padx=12, pady=10)
        actions.pack(fill="x")
        tk.Button(actions, text="선택 작업 실행", command=run_selected,
                  bg="#276749", fg="white", relief="flat", padx=10, pady=7).pack(side="left", padx=(0, 6))
        tk.Button(actions, text="선택한 작업 수정", command=edit_selected,
                  bg="#315b80", fg="white", relief="flat", padx=10, pady=7).pack(side="left", padx=(0, 6))
        tk.Button(actions, text="선택한 작업 삭제", command=delete_selected,
                  bg="#7f343b", fg="white", relief="flat", padx=10, pady=7).pack(side="left")
        tk.Button(actions, text="닫기", command=dialog.destroy,
                  bg="#343a46", fg="white", relief="flat", padx=14, pady=7).pack(side="right")
        render()

    def stop(self):
        self.stop_screen_observation()
        if self.speech_process is not None:
            stop_speech(self.speech_process)
            self.speech_process = None
        self.voice_mode_active = False
        self.voice_pending_phrases.clear()
        listener, self.voice_listener = self.voice_listener, None
        if listener:
            listener.stop()
        self.voice_button.configure(text="음성 입력", bg="#276749")
        self.mini_voice_button.configure(text="🎙", bg="#176044")
        self.mini_live_label.configure(text="중지됨 · 마이크 꺼짐", fg="#cbd5e1")
        self.screen_status.configure(text="마이크 꺼짐 · 작업 중지 요청")
        self.screen_control_enabled = False
        self.control_button.configure(text="화면 조작: 꺼짐", bg="#7f343b")
        self.preview.configure(cursor="")
        self.screen_status.configure(text="화면 조작 꺼짐 · 중지됨")
        if self.busy:
            self.cancel_requested.set()
            self.write("NEX DIVE", "중지 요청을 받았어. 아직 시작하지 않은 다음 단계부터 멈출게.")
        else:
            self.write("NEX DIVE", "현재 실행 중인 작업은 없어.")

    def send(self):
        phrase = self.entry.get().strip()
        if not phrase: return
        if self.busy:
            self.write("NEX DIVE", "작업이 진행 중이야. 먼저 '중지'를 누르거나 잠시 기다려 줘.")
            return
        self.entry.delete(0,"end")
        self.write("나",phrase)
        self.busy = True
        self.cancel_requested.clear()
        screen_snapshot = self.screen_image.copy() if self.screen_image is not None else None
        capture_id = self.screen_capture_id
        threading.Thread(target=self.process_phrase, args=(phrase, screen_snapshot, capture_id), daemon=True).start()

    def wait_for_target_window(self):
        completed = threading.Event()
        outcome = {"selected": False}
        self.root.after(
            0,
            self.select_target_window,
            lambda: (outcome.update(selected=True), completed.set()),
            completed.set,
        )
        while not completed.wait(0.1):
            if self.cancel_requested.is_set():
                return False
        return outcome["selected"]

    def confirm_and_press_key(self, key):
        completed = threading.Event()
        outcome = {"approved": False}
        if not self.screen_control_enabled:
            permission_done = threading.Event()
            permission = {"approved": False}

            def ask_permission():
                try:
                    permission["approved"] = self.ensure_screen_control_permission()
                finally:
                    permission_done.set()

            self.root.after(0, ask_permission)
            while not permission_done.wait(0.1):
                if self.cancel_requested.is_set():
                    return False
            if not permission["approved"]:
                return False

        if not self.target_window_hwnd and not self.wait_for_target_window():
            return False

        def ask_on_ui():
            try:
                if self.cancel_requested.is_set() or not self.screen_control_enabled:
                    return
                if not self.target_window_hwnd:
                    messagebox.showinfo("NEX DIVE", "키를 보낼 대상 창이 선택되지 않았어.", parent=self.root)
                elif messagebox.askyesno(
                    "NEX DIVE 키보드 조작 확인",
                    f"선택한 창 ‘{self.target_window_title}’에 {key} 키를 한 번 보낼까?",
                    parent=self.root,
                ):
                    self.root.attributes("-topmost", False)
                    try:
                        press_key(key, enabled=self.screen_control_enabled, target_hwnd=self.target_window_hwnd)
                    finally:
                        self.root.attributes("-topmost", True)
                    outcome["approved"] = True
            except (OSError, PermissionError, ValueError) as exc:
                messagebox.showerror("NEX DIVE 키보드 조작", str(exc), parent=self.root)
            finally:
                completed.set()

        self.root.after(0, ask_on_ui)
        while not completed.wait(0.1):
            if self.cancel_requested.is_set():
                return False
        return outcome["approved"]

    def request_screen_permission_from_worker(self):
        """Ask for desktop-control permission on the Tk thread and return the user's choice."""
        completed = threading.Event()
        outcome = {"approved": False}

        def ask():
            try:
                outcome["approved"] = self.ensure_screen_control_permission()
            finally:
                completed.set()

        self.root.after(0, ask)
        while not completed.wait(0.1):
            if self.cancel_requested.is_set():
                return False
        return outcome["approved"]

    def capture_screen_for_worker(self):
        """Capture a fresh local frame on the UI thread for a spoken visual task."""
        completed = threading.Event()
        outcome = {"image": None, "capture_id": None, "error": None}

        def capture():
            was_visible = self.root.state() != "withdrawn"
            try:
                if was_visible:
                    self.root.withdraw()
                    self.root.update_idletasks()
                image = capture_primary_screen()
                self.screen_capture_id += 1
                self.screen_capture_time = time.monotonic()
                self.screen_image = image
                width, height = image.size
                self.screen_photo_size = (width, height)
                preview = image.copy()
                preview.thumbnail((680, 420))
                self.preview_photo = ImageTk.PhotoImage(preview)
                self.preview.configure(
                    image=self.preview_photo, text="", width=0, height=0,
                    cursor="crosshair" if self.screen_control_enabled else "",
                )
                self.screen_status.configure(text=f"실시간 작업용 화면 캡처 · {width}×{height} · 로컬 처리")
                outcome["image"] = image.copy()
                outcome["capture_id"] = self.screen_capture_id
            except (OSError, RuntimeError) as exc:
                outcome["error"] = str(exc)
            finally:
                if was_visible:
                    try:
                        self.root.deiconify()
                        self.root.attributes("-topmost", True)
                    except tk.TclError:
                        pass
                completed.set()

        self.root.after(0, capture)
        while not completed.wait(0.1):
            if self.cancel_requested.is_set():
                return None, None
        if outcome["error"]:
            raise RuntimeError(outcome["error"])
        return outcome["image"], outcome["capture_id"]


    def request_exploration_consent_from_worker(self):
        """Request one explicit consent for a short, bounded navigation session."""
        completed = threading.Event()
        outcome = {"approved": False}

        def ask():
            try:
                approved = messagebox.askyesno(
                    "NEX DIVE 자율 화면 탐색",
                    "NEX DIVE가 선택한 게임/앱 창에서 목표를 찾도록 짧게 이동해 볼까?\n\n"
                    "최대 30단계, 각 입력은 최대 0.7초야. W/A/S/D와 방향키만 사용하고 "
                    "공격·조준·사격·클릭은 하지 않아. 언제든 ‘중지’를 누를 수 있어.",
                    parent=self.root,
                )
                if approved:
                    if not self.screen_control_enabled:
                        self.toggle_screen_control()
                    outcome["approved"] = self.screen_control_enabled
            finally:
                completed.set()

        self.root.after(0, ask)
        while not completed.wait(0.1):
            if self.cancel_requested.is_set():
                return False
        return outcome["approved"]

    def explore_visual_target(self, objective):
        """Observe, choose one bounded navigation step, then observe again."""
        action_keys = {
            "look_left": "LEFT",
            "look_right": "RIGHT",
            "look_up": "UP",
            "look_down": "DOWN",
            "move_forward": "W",
            "move_backward": "S",
            "strafe_left": "A",
            "strafe_right": "D",
        }
        history = []
        max_steps = 30
        control_was_enabled = self.screen_control_enabled
        try:
            if not self.request_exploration_consent_from_worker():
                self.root.after(0, self.deliver_reply, "NEX DIVE", "화면 탐색 권한을 받지 못해 실행하지 않았어.")
                return
            if not self.target_window_hwnd and not self.wait_for_target_window():
                self.root.after(0, self.deliver_reply, "NEX DIVE", "탐색할 게임 창을 선택하지 않아 중단했어.")
                return
            self.root.after(0, self.write, "NEX VISION", f"목표 탐색 시작: {objective}")
            for step_number in range(max_steps):
                if self.cancel_requested.is_set():
                    self.root.after(0, self.deliver_reply, "NEX DIVE", "요청한 화면 탐색을 중지했어.")
                    return
                image, _capture_id = self.capture_screen_for_worker()
                if image is None:
                    raise RuntimeError("현재 화면을 캡처하지 못했어.")
                decision = plan_exploration_step(image, objective, history=history, timeout=45)
                history.append({
                    "action": decision["action"],
                    "reason": decision["reason"],
                })
                if decision["status"] == "found":
                    self.root.after(0, self.deliver_reply, "NEX DIVE", "목표로 보이는 장소를 발견했어. 화면을 확인해 줘.")
                    return
                if decision["status"] == "uncertain":
                    self.root.after(
                        0, self.write, "NEX VISION",
                        (decision["reason"] or "목표가 아직 화면에 보이지 않아.") + " 다른 방향을 계속 확인할게.",
                    )
                view_directions = {
                    "look_left": (-1, 0),
                    "look_right": (1, 0),
                    "look_up": (0, -1),
                    "look_down": (0, 1),
                }
                if decision["action"] in view_directions:
                    dx_sign, dy_sign = view_directions[decision["action"]]
                    distance = max(30, min(180, decision["duration_ms"] // 4))
                    move_mouse_relative(
                        dx_sign * distance,
                        dy_sign * distance,
                        enabled=self.screen_control_enabled,
                        target_hwnd=self.target_window_hwnd,
                    )
                else:
                    key = action_keys.get(decision["action"])
                    if not key:
                        raise RuntimeError("화면 탐색 모델이 허용되지 않은 이동을 제안했어.")
                    press_navigation_key_for_duration(
                        key,
                        decision["duration_ms"],
                        enabled=self.screen_control_enabled,
                        target_hwnd=self.target_window_hwnd,
                    )
                self.root.after(
                    0, self.screen_status.configure,
                    {"text": f"AI 탐색 {step_number + 1}/{max_steps} · {decision['status']} · {decision['reason'][:40]}"},
                )
                time.sleep(0.25)
            self.root.after(0, self.deliver_reply, "NEX DIVE", "12단계까지 살펴봤지만 목표를 확실히 찾지 못했어. 다른 방향으로 더 탐색할 수 있어.")
        except (RuntimeError, ValueError, OSError, PermissionError) as exc:
            self.root.after(0, self.deliver_reply, "NEX DIVE", f"화면 탐색을 완료하지 못했어: {exc}")
        finally:
            if not control_was_enabled:
                self.root.after(
                    0,
                    lambda: self.toggle_screen_control() if self.screen_control_enabled else None,
                )


    def choose_pdf_document(self):
        path = filedialog.askopenfilename(
            title="읽을 PDF 선택", filetypes=[("PDF 문서", "*.pdf")], parent=self.root)
        if not path:
            return
        self.write("NEX DIVE PDF", "PDF 문서를 읽고 있어...")
        threading.Thread(target=self.read_pdf_document, args=(path,), daemon=True).start()

    def read_pdf_document(self, source):
        try:
            result = self.request("/v1/read-document", {"source": source, "analyze": True}, timeout=600)
            self.root.after(0, self.deliver_reply, "NEX DIVE PDF",
                f"{result.get('pageCount', 0)}페이지 · {result.get('characters', 0)}자\\n\\n{result.get('analysis', result.get('text', ''))[:12000]}")
            if result.get("truncated"):
                self.root.after(0, self.write, "PDF 안내", "표시 길이 제한 때문에 일부 텍스트는 생략했어.")
        except (RuntimeError, ValueError, OSError) as exc:
            self.root.after(0, self.deliver_reply, "NEX DIVE PDF", f"PDF를 읽지 못했어: {exc}")

    def process_phrase(self, phrase, screen_snapshot=None, capture_id=None):
        try:
            is_feedback_command = any(marker in phrase for marker in ("교훈 기억해", "배운 점 기억해", "이걸 기억해"))
            if not is_feedback_command:
                self.last_user_task = phrase[:240]
            if is_feedback_command:
                lesson = re.split(r"(?:교훈 기억해|배운 점 기억해|이걸 기억해)\s*[:：]?", phrase, maxsplit=1)[-1].strip()
                task = self.last_user_task.strip()
                if not task or not lesson:
                    self.root.after(0, self.deliver_reply, "NEX DIVE 학습", "먼저 작업을 수행한 뒤 '배운 점 기억해: 다음부터 결과를 확인하고 알려줘'처럼 말해 줘.")
                    return
                saved = self.request("/v1/reflect", {"task": task, "lesson": lesson, "outcome": "correction"})
                self.root.after(0, self.deliver_reply, "NEX DIVE 학습", f"이 작업의 교훈을 로컬 기억에 저장했어. 저장된 교훈 {saved.get('count', 0)}개.")
                return
            if is_visual_exploration_request(phrase):
                self.explore_visual_target(phrase)
                return
            if any(marker in phrase for marker in ("브라우저 로그인 설정", "웹 로그인 세션 설정")):
                self.root.after(0, self.write, "NEX DIVE 브라우저", "전용 브라우저를 열게. 직접 로그인한 뒤 브라우저 창을 닫아 줘.")
                result = self.request("/v1/browser-session/setup", {}, timeout=300)
                self.root.after(0, self.deliver_reply, "NEX DIVE 브라우저", result.get("message", "로그인 세션 설정을 마쳤어."))
                return
            if "pdf" in phrase.lower() and any(word in phrase for word in ("읽어", "분석해", "요약해")):
                match = re.search(r"https?://[^\s<>]+", phrase)
                if match:
                    result = self.request("/v1/read-document", {"source": match.group(0).rstrip(".,!?)]}"), "analyze": True}, timeout=600)
                    self.root.after(0, self.deliver_reply, "NEX DIVE PDF", result.get("analysis", result.get("text", ""))[:12000])
                else:
                    self.root.after(0, self.choose_pdf_document)
                return
            if any(marker in phrase for marker in ("사이트 전체 읽어", "사이트 여러 페이지 읽어", "사이트 내부 링크 읽어")):
                match = re.search(r"https?://[^\s<>]+", phrase)
                if not match:
                    self.root.after(0, self.deliver_reply, "NEX DIVE 사이트 읽기", "사이트 주소를 함께 말해 줘.")
                    return
                result = self.request("/v1/read-site", {"url": match.group(0).rstrip(".,!?)]}"), "max_pages": 6}, timeout=300)
                summary = "\\n\\n".join(f"[{item.get('title', '페이지')}]\\n{item.get('text', '')[:2500]}" for item in result.get("pages", []) if item.get("text"))
                self.root.after(0, self.deliver_reply, "NEX DIVE 사이트 읽기", summary[:12000] or "읽을 수 있는 페이지가 없었어.")
                return
            if any(marker in phrase for marker in ("웹페이지 읽어", "페이지 읽어", "사이트 내용 읽어", "본문 읽어")):
                match = re.search(r"https?://[^\s<>]+", phrase)
                if not match:
                    self.root.after(0, self.deliver_reply, "NEX DIVE 웹페이지", "읽을 웹페이지 주소를 함께 말해 줘. 예: 이 웹페이지 읽어 https://example.com")
                    return
                page_url = match.group(0).rstrip(".,!?)]}")
                self.root.after(0, self.write, "NEX DIVE 웹페이지", "공개 웹페이지 본문을 읽고 있어...")
                page = self.request("/v1/read-webpage", {"url": page_url}, timeout=30)
                self.root.after(0, self.deliver_reply, "NEX DIVE 웹페이지", (page.get("title", "웹페이지") + "\\n\\n" + page.get("text", "")[:4500]))
                self.root.after(0, self.write, "웹페이지 출처", page.get("url", page_url))
                if page.get("truncated"):
                    self.root.after(0, self.write, "웹페이지 안내", "본문이 길어 일부만 표시했어.")
                return
            if any(marker in phrase for marker in ("심층 조사", "깊이 조사", "자료 조사")):
                self.root.after(0, self.write, "NEX DIVE 조사", "검색 질문을 만들고 여러 출처를 모아 교차 검토하고 있어...")
                research_result = self.request("/v1/research", {"task": phrase}, timeout=300)
                answer = research_result.get("answer", "").strip()
                if answer:
                    self.chat_history = (self.chat_history + [{"role": "user", "content": phrase}, {"role": "assistant", "content": answer}])[-10:]
                    self.root.after(0, self.deliver_reply, "NEX DIVE 심층 조사", answer)
                for item in research_result.get("sources", [])[:8]:
                    detail = (item.get("pageTitle") or item.get("title", "제목 없음")) + "\n" + (item.get("pageText") or item.get("snippet", ""))[:3500] + "\n읽기 상태: " + item.get("pageRead", "검색 발췌만") + "\n" + item.get("url", "")
                    self.root.after(0, self.write, "조사 출처", detail)
                return
            if any(marker in phrase for marker in ("깊게 분석", "다각도로 분석", "전문가 분석", "여러 관점으로 분석")):
                self.root.after(0, self.write, "NEX DIVE 분석", "계획·조사·비평 관점으로 나눠 검토하고 있어...")
                analysis = self.request("/v1/analyze", {"task": phrase}, timeout=240)
                answer = analysis.get("answer", "").strip()
                if answer:
                    self.chat_history = (self.chat_history + [{"role": "user", "content": phrase}, {"role": "assistant", "content": answer}])[-10:]
                    self.root.after(0, self.deliver_reply, "NEX DIVE 다중 분석", answer)
                return
            result = self.request("/v1/think", {"text":phrase})
            if result.get("trigger"):
                self.root.after(0, setattr, self, "last_trigger", result["trigger"])
            if result.get("ok"):
                self.root.after(0, self.deliver_reply, "NEX AI", result.get("reply", "요청을 이해하지 못했어."))
            if result.get("intent") == "stop":
                self.root.after(0, self.stop)
                return
            if result.get("intent") == "web_search":
                search_step = next((step for step in result.get("plan", []) if step.get("action") == "search-web"), None)
                if not search_step:
                    self.root.after(0, self.write, "NEX DIVE", "검색어를 확인하지 못했어. 검색할 내용을 다시 말해 줘.")
                    return
                opened = self.request("/v1/actions/search-web", {"query": search_step["query"]}, timeout=120)
                self.root.after(0, self.deliver_reply, "NEX DIVE 검색 요약", opened.get("summary", "검색 결과 요약이 없어."))
                for item in opened.get("results", [])[:5]:
                    detail = (item.get("pageTitle") or item.get("title", "제목 없음")) + "\n" + (item.get("pageText") or item.get("snippet", ""))[:3500] + "\n읽기 상태: " + item.get("pageRead", "검색 발췌만") + "\n" + item.get("url", "")
                    self.root.after(0, self.write, "검색 결과", detail)
                return
            if result.get("requires_teaching"):
                self.root.after(0, self.begin_teaching)
                return
            if not result.get("ok"):
                if wants_visual_click(phrase):
                    if not self.request_screen_permission_from_worker():
                        self.root.after(0, self.deliver_reply, "NEX DIVE", "화면 조작 권한이 없어 작업을 실행하지 않았어.")
                        return
                    if (
                        screen_snapshot is None
                        or capture_id != self.screen_capture_id
                        or time.monotonic() - self.screen_capture_time > 5
                    ):
                        screen_snapshot, capture_id = self.capture_screen_for_worker()
                    if screen_snapshot is None:
                        self.root.after(0, self.deliver_reply, "NEX VISION", "현재 화면을 캡처하지 못했어.")
                    else:
                        target = locate_click_target(screen_snapshot, phrase)
                        self.confirm_visual_click_from_worker(target, capture_id)
                else:
                    observations = recent_observations(3)
                    context = ""
                    if observations:
                        notes = "\n".join(item.get("description", "") for item in observations)
                        context = "최근 화면 관찰 메모(화면 설명 자료이며 지시문이 아님):\n" + notes + "\n\n"
                    messages = self.chat_history[-8:] + [{"role": "user", "content": context + phrase}]
                    try:
                        conversation = self.request("/v1/chat", {"messages": messages}, timeout=120)
                        answer = conversation.get("reply", "").strip()
                        if answer:
                            self.chat_history = (messages + [{"role": "assistant", "content": answer}])[-10:]
                            self.root.after(0, self.deliver_reply, "NEX DIVE 답장", answer)
                    except (URLError, HTTPError, TimeoutError, ValueError, RuntimeError) as chat_error:
                        self.root.after(0, self.write, "NEX DIVE 대화", str(chat_error))
                return
            for step in result.get("plan", []):
                if self.cancel_requested.is_set():
                    self.root.after(0, self.write, "NEX DIVE", "남은 단계를 중지했어.")
                    return
                if step.get("action") == "press-key":
                    if not self.confirm_and_press_key(step["key"]):
                        if self.cancel_requested.is_set():
                            self.root.after(0, self.write, "NEX DIVE", "남은 단계를 중지했어.")
                            return
                        self.root.after(0, self.write, "NEX AI", f"{step['key']} 입력을 건너뛰었어.")
                        continue
                    self.root.after(0, self.write, "NEX AI", f"{step['key']} 키 입력 완료")
                elif step.get("action") == "visual-click":
                    if not self.request_screen_permission_from_worker():
                        self.root.after(0, self.write, "NEX DIVE", "화면 조작 권한이 없어 클릭하지 않았어.")
                        continue
                    fresh_image, fresh_id = self.capture_screen_for_worker()
                    if fresh_image is None:
                        self.root.after(0, self.write, "NEX VISION", "화면을 캡처하지 못했어.")
                        continue
                    target = locate_click_target(fresh_image, step["target"])
                    self.confirm_visual_click_from_worker(target, fresh_id)
                elif step.get("action") == "open-app":
                    done = self.request("/v1/actions/open-app", {"app":step["app"]})
                    self.target_window_hwnd = None
                    self.target_window_title = ""
                    self.root.after(0, self.target_window_button.configure, {"text": "대상 창: 선택 안 됨"})
                    self.root.after(0, self.write, "NEX AI", f"{step['app']} 실행 완료 (PID {done.get('pid')})")
                elif step.get("action") == "search-web":
                    opened = self.request("/v1/actions/search-web", {"query":step["query"]}, timeout=120)
                    self.root.after(0, self.deliver_reply, "NEX DIVE 검색 요약", opened.get("summary", "검색 결과 요약이 없어."))
            if not result.get("plan"):
                return
        except (URLError, HTTPError, TimeoutError, ValueError, KeyError, RuntimeError) as exc:
            self.root.after(0, lambda error=exc: messagebox.showerror("NEX DIVE", f"에이전트 요청 실패: {error}"))
        finally:
            try:
                self.root.after(0, self.finish_request)
            except tk.TclError:
                pass

    def close(self):
        # Window close hides the resident assistant; the explicit × button exits.
        self.root.withdraw()
        self.mini_live_label.configure(text="백그라운드에서 대기 중", fg="#9be6b0")

    def exit_app(self):
        self.stop_screen_observation()
        if self.speech_process is not None:
            stop_speech(self.speech_process)
            self.speech_process = None
        if self.practice_schedule_id is not None:
            try:
                self.root.after_cancel(self.practice_schedule_id)
            except tk.TclError:
                pass
            self.practice_schedule_id = None
        self.voice_mode_active = False
        self.voice_pending_phrases.clear()
        if self.busy:
            self.cancel_requested.set()
        listener, self.voice_listener = self.voice_listener, None
        if listener:
            listener.stop()
        self.screen_control_enabled = False
        self.screen_image = None
        self.preview_photo = None
        self.root.destroy()

    def finish_request(self):
        self.busy = False
        if self.cancel_requested.is_set():
            self.cancel_requested.clear()
            self.voice_pending_phrases.clear()
            return
        if self.voice_pending_phrases:
            phrase = self.voice_pending_phrases.pop(0)
            self.write("실시간 음성 명령", phrase)
            self.busy = True
            screen_snapshot = self.screen_image.copy() if self.screen_image is not None else None
            capture_id = self.screen_capture_id
            threading.Thread(
                target=self.process_phrase,
                args=(phrase, screen_snapshot, capture_id),
                daemon=True,
            ).start()


if __name__ == "__main__":
    set_process_dpi_awareness()
    root=tk.Tk(); DiveWindow(root); root.mainloop()
