import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

from learning import LearningStore
from practice import PracticeStore


class AgentApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        import agent
        self.agent = agent
        self.store = LearningStore(str(Path(self.tmp.name) / "tasks.json"))
        self.store_patch = patch.object(agent, "store", self.store)
        self.store_patch.start()
        self.practice_store = PracticeStore(str(Path(self.tmp.name) / "practice.json"))
        self.practice_patch = patch.object(agent, "practice_store", self.practice_store)
        self.practice_patch.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), agent.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.store_patch.stop()
        self.practice_patch.stop()
        self.tmp.cleanup()

    def request_json(self, path, payload=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            self.url + path,
            data=data,
            headers={
                "Host": "127.0.0.1:8765",
                "Content-Type": "application/json",
            },
        )
        with urlopen(request, timeout=3) as response:
            return json.loads(response.read().decode("utf-8"))

    def test_local_image_analysis_endpoint(self):
        fake = {"ok": True, "kind": "image", "file": "sample.png", "analysis": "이미지 설명"}
        with patch.object(self.agent, "analyze_image_file", return_value=fake) as analyzer:
            result = self.request_json("/v1/analyze-image", {"path": "sample.png"})
        self.assertEqual(result["analysis"], "이미지 설명")
        analyzer.assert_called_once_with("sample.png")

    def test_local_video_analysis_endpoint(self):
        fake = {"ok": True, "kind": "video", "file": "sample.mp4", "analysis": "영상 요약"}
        with patch.object(self.agent, "analyze_video_file", return_value=fake) as analyzer:
            result = self.request_json("/v1/analyze-video", {"path": "sample.mp4"})
        self.assertEqual(result["analysis"], "영상 요약")
        analyzer.assert_called_once_with("sample.mp4")

    def test_read_document_endpoint_extracts_pdf_text(self):
        fake = {"ok": True, "source": "sample.pdf", "pageCount": 1, "text": "PDF 본문"}
        with patch.object(self.agent, "read_pdf_file", return_value=fake) as reader:
            result = self.request_json("/v1/read-document", {"source": "sample.pdf"})
        self.assertEqual(result["text"], "PDF 본문")
        reader.assert_called_once_with("sample.pdf")

    def test_read_document_endpoint_can_analyze_pdf(self):
        fake = {"ok": True, "analysis": "종합 분석", "analyzedChunks": 2}
        with patch.object(self.agent, "analyze_pdf", return_value=fake) as analyzer:
            result = self.request_json("/v1/read-document", {"source": "sample.pdf", "analyze": True})
        self.assertEqual(result["analysis"], "종합 분석")
        analyzer.assert_called_once_with("sample.pdf")

    def test_read_document_endpoint_rejects_empty_source(self):
        with self.assertRaises(HTTPError) as caught:
            self.request_json("/v1/read-document", {"source": " "})
        self.assertEqual(caught.exception.code, 400)

    def test_read_site_endpoint_returns_multi_page_result(self):
        fake = {"ok": True, "pagesRead": 2, "pages": [{"url": "https://example.com", "text": "첫 페이지"}, {"url": "https://example.com/about", "text": "둘째 페이지"}]}
        with patch.object(self.agent, "read_site_pages", return_value=fake) as reader:
            result = self.request_json("/v1/read-site", {"url": "https://example.com", "max_pages": 2})
        self.assertEqual(result["pagesRead"], 2)
        reader.assert_called_once_with("https://example.com", max_pages=2)

    def test_read_webpage_endpoint_returns_extracted_text(self):
        fake = {"ok": True, "url": "https://example.com", "title": "Example", "text": "Page body"}
        with patch.object(self.agent, "read_webpage", return_value=fake) as reader:
            result = self.request_json("/v1/read-webpage", {"url": "https://example.com"})
        self.assertEqual(result["text"], "Page body")
        reader.assert_called_once_with("https://example.com")

    def test_iterative_research_endpoint(self):
        fake = {"ok": True, "mode": "iterative-web-research", "queries": ["검색 질문"], "sources": [{"title": "출처", "url": "https://example.com"}], "answer": "조사 결과"}
        with patch.object(self.agent, "research", return_value=fake) as research:
            result = self.request_json("/v1/research", {"task": "주제 조사"})
        self.assertEqual(result["mode"], "iterative-web-research")
        self.assertEqual(result["answer"], "조사 결과")
        research.assert_called_once_with("주제 조사")

    def test_multi_perspective_analysis_endpoint(self):
        fake = {"ok": True, "mode": "local-multi-perspective", "provider": "nex-dive-local", "perspectives": {"planner": "계획", "researcher": "조사", "critic": "비평"}, "answer": "종합 결과", "model_calls": 4}
        with patch.object(self.agent, "analyze_task", return_value=fake) as analyze:
            result = self.request_json("/v1/analyze", {"task": "프로젝트 분석", "evidence": "기초 자료"})
        self.assertEqual(result["mode"], "local-multi-perspective")
        self.assertEqual(result["answer"], "종합 결과")
        analyze.assert_called_once_with("프로젝트 분석", "기초 자료")

    def test_search_web_endpoint_fetches_and_summarizes_results(self):
        fake_results = [{"title":"Python tutorial","snippet":"Beginner guide","url":"https://example.com/python"}]
        with patch.object(self.agent.webbrowser, "open_new_tab", return_value=True) as opened, \
             patch.object(self.agent, "fetch_search_results", return_value=fake_results), \
             patch.object(self.agent, "summarize_search_results", return_value="초보용 파이썬 안내 요약"):
            result = self.request_json("/v1/actions/search-web", {"query": "파이썬 초보 강좌"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["action"], "search-web")
        self.assertEqual(result["query"], "파이썬 초보 강좌")
        self.assertIn("q=%ED%8C%8C%EC%9D%B4%EC%8D%AC", opened.call_args.args[0])
        self.assertEqual(result["summary"], "초보용 파이썬 안내 요약")
        self.assertEqual(result["results"], fake_results)

    def test_search_web_returns_snippets_when_local_summary_model_is_unavailable(self):
        fake_results = [{"title":"T","snippet":"S","url":"https://example.com"}]
        with patch.object(self.agent.webbrowser, "open_new_tab", return_value=True), \
             patch.object(self.agent, "fetch_search_results", return_value=fake_results), \
             patch.object(self.agent, "summarize_search_results", side_effect=RuntimeError("Ollama offline")):
            result = self.request_json("/v1/actions/search-web", {"query": "테스트 검색"})
        self.assertEqual(result["summaryProvider"], "snippets-only")
        self.assertIn("검색 발췌", result["summary"])
    def test_search_web_endpoint_rejects_empty_query(self):
        with self.assertRaises(HTTPError) as caught:
            self.request_json("/v1/actions/search-web", {"query": ""})
        self.assertEqual(caught.exception.code, 400)

    def test_code_plan_endpoint_returns_reviewable_proposal(self):
        fake = {
            "ok": True, "mode": "proposal-only", "provider": "nex-dive-local",
            "summary": "작업 큐 구현",
            "plan": ["큐 구현"],
            "files": [{"path": "workspace/job_queue.py", "content": "class JobQueue: pass"}],
            "tests": ["중복 방지"], "risks": [],
            "execution": "not_started",
        }
        with patch.object(self.agent, "propose_code", return_value=fake) as proposer:
            result = self.request_json("/v1/code/plan", {"task": "비동기 작업 큐를 구현해"})
        self.assertEqual(result["mode"], "proposal-only")
        self.assertEqual(result["files"][0]["path"], "workspace/job_queue.py")
        proposer.assert_called_once_with("비동기 작업 큐를 구현해")

    def test_code_plan_endpoint_rejects_invalid_task(self):
        with patch.object(self.agent, "propose_code", side_effect=ValueError("작업 설명 오류")):
            with self.assertRaises(HTTPError) as caught:
                self.request_json("/v1/code/plan", {"task": ""})
        self.assertEqual(caught.exception.code, 400)

    def test_local_chat_endpoint_returns_model_reply(self):
        with patch.object(self.agent, "chat_reply", return_value="안녕! 무엇을 도와줄까?"):
            result = self.request_json("/v1/chat", {"messages": [{"role": "user", "content": "안녕"}]})
        self.assertTrue(result["ok"])
        self.assertEqual(result["reply"], "안녕! 무엇을 도와줄까?")
        self.assertEqual(result["provider"], "nex-dive-local")

    def test_learn_list_and_forget_endpoint_flow(self):
        learned = self.request_json(
            "/v1/learn",
            {"trigger": "작업공간 준비", "steps": [{"app": "notepad"}]},
        )
        self.assertTrue(learned["ok"])
        listed = self.request_json("/v1/tasks")
        self.assertEqual(len(listed["tasks"]), 1)

        forgotten = self.request_json("/v1/forget", {"trigger": "작업 공간 준비"})
        self.assertTrue(forgotten["ok"])
        self.assertTrue(forgotten["removed"])
        self.assertEqual(self.request_json("/v1/tasks")["tasks"], [])

    def test_forget_endpoint_rejects_external_origin(self):
        request = Request(
            self.url + "/v1/forget",
            data=json.dumps({"trigger": "작업"}).encode("utf-8"),
            headers={
                "Host": "127.0.0.1:8765",
                "Origin": "https://attacker.example",
                "Content-Type": "application/json",
            },
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 403)

    def test_forget_endpoint_rejects_invalid_trigger(self):
        request = Request(
            self.url + "/v1/forget",
            data=json.dumps({"trigger": ""}).encode("utf-8"),
            headers={
                "Host": "127.0.0.1:8765",
                "Content-Type": "application/json",
            },
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 400)

    def test_diagnostics_endpoint_reports_local_model_routes(self):
        fake = {"ok": True, "mode": "local-only", "model_server_count": 1, "routes": {"default": {"available": False}}}
        with patch.object(self.agent, "collect_diagnostics", return_value=fake):
            result = self.request_json("/v1/diagnostics")
        self.assertTrue(result["ok"])
        self.assertEqual(result["model_server_count"], 1)

    def test_health_reports_current_agent_version(self):
        request = Request(self.url + "/health", headers={"Host": "127.0.0.1:8765"})
        with urlopen(request, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["version"], "1.6.0")

    def test_learned_routine_is_returned_as_ordered_think_plan(self):
        self.request_json(
            "/v1/learn",
            {
                "trigger": "작업공간 준비",
                "steps": [
                    {"app": "notepad"},
                    {"key": "ENTER"},
                    {"app": "calculator"},
                ],
            },
        )
        result = self.request_json("/v1/think", {"text": "작업 공간 준비해 줘"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["intent"], "reuse_learned_task")
        self.assertEqual(
            [(step["action"], step.get("app") or step.get("key")) for step in result["plan"]],
            [("open-app", "notepad"), ("press-key", "ENTER"), ("open-app", "calculator")],
        )
        self.assertEqual(result["execution"], "not_started")

    def test_forget_unknown_routine_is_safe_noop(self):
        result = self.request_json("/v1/forget", {"trigger": "없는 작업"})
        self.assertTrue(result["ok"])
        self.assertFalse(result["removed"])

    def test_user_taught_routine_is_added_to_local_training_dataset(self):
        self.request_json(
            "/v1/learn",
            {"trigger": "작업용 창 준비", "steps": [{"app": "notepad"}, {"key": "CTRL+SHIFT+S"}]},
        )
        status = self.request_json("/v1/practice/status")
        self.assertEqual(status["examples"], 1)
        self.assertEqual(self.practice_store.list_examples()[0]["steps"][-1]["key"], "CTRL+SHIFT+S")

    def test_reteaching_an_existing_routine_is_recorded_as_user_correction(self):
        self.request_json(
            "/v1/learn",
            {"trigger": "내 작업 수정", "steps": [{"app": "notepad"}]},
        )
        corrected = self.request_json(
            "/v1/learn",
            {"trigger": "내 작업 수정", "steps": [{"app": "calculator"}]},
        )
        self.assertEqual(corrected["trainingSource"], "user_corrected")
        example = self.practice_store.match_exact("내 작업 수정")
        self.assertEqual(example["source"], "user_corrected")
        self.assertEqual(example["steps"][0]["app"], "calculator")

    def test_forgetting_a_routine_also_removes_its_training_example(self):
        self.request_json(
            "/v1/learn",
            {"trigger": "삭제할 학습 작업", "steps": [{"key": "F5"}]},
        )
        result = self.request_json("/v1/forget", {"trigger": "삭제할 학습 작업"})
        self.assertTrue(result["removed"])
        self.assertTrue(result["trainingExampleRemoved"])
        self.assertEqual(self.request_json("/v1/practice/status")["examples"], 0)

    def test_training_examples_endpoint_lists_saved_examples(self):
        self.request_json(
            "/v1/learn",
            {"trigger": "창 정리", "steps": [{"key": "F5"}]},
        )
        response = self.request_json("/v1/practice/examples")
        self.assertEqual(len(response["examples"]), 1)
        self.assertEqual(response["examples"][0]["text"], "창 정리")

    def test_exact_training_example_can_be_reused_for_a_new_phrase(self):
        self.practice_store.record_user_example(
            "사용자만 아는 키 명령",
            [{"action": "press-key", "key": "CTRL+SHIFT+S"}],
            source="self_practice_verified",
        )
        result = self.request_json("/v1/think", {"text": "사용자만 아는 키 명령"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["intent"], "press_key")
        self.assertEqual(result["plan"][0]["key"], "CTRL+SHIFT+S")
        self.assertEqual(result["execution"], "not_started")

    def test_self_practice_runs_in_sandbox_and_reports_results(self):
        response = self.request_json("/v1/practice/run", {})
        self.assertTrue(response["ok"])
        report = response["report"]
        self.assertEqual(report["mode"], "sandbox-only")
        self.assertGreaterEqual(report["total"], 10)
        self.assertEqual(report["failed"], 0)
        self.assertEqual(self.request_json("/v1/practice/status")["runs"], 1)

    def test_self_practice_examples_are_reused_for_future_commands(self):
        self.request_json("/v1/practice/run", {})
        result = self.request_json("/v1/think", {"text": "메모장 오픈해 줘"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["intent"], "open_app")
        self.assertEqual(result["plan"][0]["app"], "notepad")
        self.assertEqual(result["execution"], "not_started")


if __name__ == "__main__":
    unittest.main()
