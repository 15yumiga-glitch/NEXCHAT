"""Minimal always-on-top NEX DIVE desktop companion."""
import json, threading, tkinter as tk
from tkinter import messagebox, simpledialog
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
API = "http://127.0.0.1:8765"

class DiveWindow:
    def __init__(self, root):
        self.root = root; self.busy = False; self.last_trigger = ""; self.cancel_requested = threading.Event(); root.title("NEX DIVE"); root.geometry("360x430")
        root.attributes("-topmost", True); root.configure(bg="#17191f")
        head = tk.Frame(root, bg="#20232b", padx=12, pady=10); head.pack(fill="x")
        tk.Label(head, text="NEX DIVE", fg="white", bg="#20232b", font=("Segoe UI",12,"bold")).pack(side="left")
        tk.Label(head, text="LOCAL AGENT", fg="#9ca3af", bg="#20232b").pack(side="right")
        self.log = tk.Text(root, bg="#17191f", fg="#e5e7eb", insertbackground="white", relief="flat", wrap="word", padx=12, pady=12, state="disabled")
        self.log.pack(fill="both", expand=True)
        self.write("NEX DIVE", "글로 작업을 알려줘. 배운 작업은 다음부터 바로 실행할 수 있어.")
        bottom = tk.Frame(root, bg="#20232b", padx=10, pady=10); bottom.pack(fill="x")
        self.entry = tk.Entry(bottom, bg="#303541", fg="white", insertbackground="white", relief="flat")
        self.entry.pack(fill="x", ipady=9); self.entry.bind("<Return>", lambda _e: self.send())
        tools = tk.Frame(bottom, bg="#20232b"); tools.pack(fill="x", pady=(8,0))
        tk.Button(tools, text="가르치기", command=self.teach, bg="#343a46", fg="white", relief="flat", padx=8, pady=6).pack(side="left")
        tk.Button(tools, text="배운 작업", command=self.show_tasks, bg="#343a46", fg="white", relief="flat", padx=8, pady=6).pack(side="left", padx=4)
        tk.Button(tools, text="중지", command=self.stop, bg="#7f343b", fg="white", relief="flat", padx=9, pady=6).pack(side="left")
        tk.Button(tools, text="보내기", command=self.send, bg="#5865f2", fg="white", relief="flat", padx=10, pady=6).pack(side="right")
        self.write("안내", "현재는 텍스트 대화와 저장된 루틴 재사용을 지원해. 음성 대화는 아직 연결 전이야.")
    def write(self, who, text):
        self.log.configure(state="normal"); self.log.insert("end", f"{who}\n{text}\n\n"); self.log.see("end"); self.log.configure(state="disabled")
    def request(self, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(API+path, data=data, headers={"Content-Type":"application/json"} if data else {})
        with urlopen(req, timeout=8) as res: return json.loads(res.read().decode("utf-8"))
    def teach(self):
        trigger = simpledialog.askstring("NEX DIVE 학습", "어떤 말로 이 작업을 실행할까?\n예: 작업공간 준비해", initialvalue=self.last_trigger, parent=self.root)
        if not trigger: return
        raw = simpledialog.askstring("실행 순서", "실행할 앱을 순서대로 입력해 줘.\n예: 메모장, 계산기\n허용 앱: 메모장, 계산기, 그림판, 파일 탐색기", parent=self.root)
        if not raw: return
        aliases = {"메모장":"notepad", "계산기":"calculator", "그림판":"paint", "파일 탐색기":"explorer", "탐색기":"explorer"}
        apps = [aliases.get(item.strip().lower(), item.strip().lower()) for item in raw.split(",") if item.strip()]
        try:
            existing = self.request("/v1/tasks").get("tasks", [])
            same = next((task for task in existing if task.get("trigger", "").strip().casefold() == trigger.strip().casefold()), None)
            if same and not messagebox.askyesno("NEX DIVE 학습", f"'{trigger}' 작업이 이미 있어. 새 순서로 덮어쓸까?", parent=self.root):
                self.write("NEX LEARNING", "기존 작업을 유지했어.")
                return
            self.request("/v1/learn", {"trigger": trigger, "steps": [{"app": app} for app in apps]})
            self.last_trigger = trigger
            self.write("NEX LEARNING", f"'{trigger}' 작업을 저장했어. 다음부터 이 말로 불러올 수 있어.")
        except (URLError, HTTPError, TimeoutError, ValueError) as exc:
            messagebox.showerror("NEX DIVE", f"학습 저장 실패: {exc}")

    def show_tasks(self):
        try:
            result = self.request("/v1/tasks")
            tasks = result.get("tasks", [])
            if not tasks:
                self.write("NEX MEMORY", "아직 저장된 작업이 없어.")
                return
            summary = "\n".join(f"• {task.get('trigger')}: " + " → ".join(step.get("app", "") for step in task.get("steps", [])) for task in tasks)
            messagebox.showinfo("NEX MEMORY — 배운 작업", summary)
        except (URLError, HTTPError, TimeoutError, ValueError) as exc:
            messagebox.showerror("NEX DIVE", f"기억을 불러오지 못했어: {exc}")

    def stop(self):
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
        threading.Thread(target=self.process_phrase, args=(phrase,), daemon=True).start()

    def process_phrase(self, phrase):
        try:
            result = self.request("/v1/think", {"text":phrase})
            if result.get("trigger"):
                self.root.after(0, setattr, self, "last_trigger", result["trigger"])
            self.root.after(0, self.write, "NEX AI", result.get("reply", "요청을 이해하지 못했어."))
            if result.get("requires_teaching"):
                self.root.after(0, self.teach)
                return
            if not result.get("ok"): return
            for step in result.get("plan", []):
                if self.cancel_requested.is_set():
                    self.root.after(0, self.write, "NEX DIVE", "남은 단계를 중지했어.")
                    return
                done = self.request("/v1/actions/open-app", {"app":step["app"]})
                self.root.after(0, self.write, "NEX AI", f"{step['app']} 실행 완료 (PID {done.get('pid')})")
            if not result.get("plan"):
                return
        except (URLError, HTTPError, TimeoutError, ValueError, KeyError) as exc:
            self.root.after(0, lambda error=exc: messagebox.showerror("NEX DIVE", f"에이전트 요청 실패: {error}"))
        finally:
            self.root.after(0, self.finish_request)

    def finish_request(self):
        self.busy = False
        if self.cancel_requested.is_set():
            self.cancel_requested.clear()


if __name__ == "__main__":
    root=tk.Tk(); DiveWindow(root); root.mainloop()
