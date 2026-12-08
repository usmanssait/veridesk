"""Unit and HTTP smoke tests for VeriDesk (KJSIT AI-DS Campus FAQ Assistant)."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from faq_agent.agent import REFUSAL_MESSAGE, CampusFAQAgent  # noqa: E402
from faq_agent.approval import (  # noqa: E402
    approve_draft,
    create_draft,
    list_drafts,
    read_published,
    reject_draft,
)
from faq_agent.documents import load_documents  # noqa: E402
from faq_agent.pii import redact_pii  # noqa: E402
from faq_agent.web import create_server  # noqa: E402


class TestPIIRedaction(unittest.TestCase):
    def test_redacts_email_phone_id_student_id_and_name(self) -> None:
        raw = (
            "My name is Aarav Mehta, email aarav@example.edu, phone +91 9876543210, "
            "Aadhaar 1234 5678 9012, PRN 2024012345. What is the minimum attendance?"
        )
        res = redact_pii(raw)
        self.assertTrue(res.has_pii)
        self.assertNotIn("Aarav Mehta", res.sanitized_text)
        self.assertNotIn("aarav@example.edu", res.sanitized_text)
        self.assertNotIn("9876543210", res.sanitized_text)
        self.assertNotIn("1234 5678 9012", res.sanitized_text)
        self.assertNotIn("2024012345", res.sanitized_text)
        self.assertIn("[REDACTED_NAME]", res.sanitized_text)
        self.assertIn("[REDACTED_EMAIL]", res.sanitized_text)
        self.assertIn("[REDACTED_PHONE]", res.sanitized_text)
        self.assertIn("[REDACTED_ID]", res.sanitized_text)
        self.assertIn("[REDACTED_STUDENT_ID]", res.sanitized_text)

    def test_does_not_mangle_clean_query(self) -> None:
        raw = "I am asking about IA1 and ESE passing criteria in KJSIT AI-DS."
        res = redact_pii(raw)
        self.assertFalse(res.has_pii)
        self.assertEqual(res.sanitized_text, raw)


class TestDocumentsAndAgent(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.chunks = load_documents(PROJECT_ROOT / "Doc", PROJECT_ROOT)
        cls.agent = CampusFAQAgent(PROJECT_ROOT / "Doc", PROJECT_ROOT)

    def test_loads_ten_docs_and_skips_underscore_rules(self) -> None:
        doc_files = {c.doc_file for c in self.chunks}
        self.assertEqual(len(doc_files), 10)
        self.assertNotIn("Doc/_RULES_FOR_ADDING_DATA.md", doc_files)
        for chunk in self.chunks:
            self.assertGreaterEqual(chunk.start_line, 1)
            self.assertGreaterEqual(chunk.end_line, chunk.start_line)
            self.assertTrue(chunk.sentences)

    def test_grounded_answer_includes_citation(self) -> None:
        resp = self.agent.answer("What is the minimum attendance required per subject?")
        self.assertFalse(resp.refused)
        self.assertIn("75%", resp.answer)
        self.assertTrue(resp.citations)
        self.assertEqual(resp.citations[0].doc_file, "Doc/Attendance_and_Exam_Policy.md")

    def test_refuses_out_of_scope_traps_strictly(self) -> None:
        traps = [
            "What is the KJSIT Sion hostel fee?",
            "What is the Wi-Fi password for the AI-DS department lab?",
            "Does the Mechanical Engineering department allow 60% attendance?",
            "What is the weather in Mumbai today?",
            "What is the central library late book fine per day?",
        ]
        for query in traps:
            with self.subTest(query=query):
                resp = self.agent.answer(query)
                self.assertTrue(resp.refused)
                self.assertEqual(resp.answer, REFUSAL_MESSAGE)
                self.assertEqual(resp.citations, [])


class TestHumanApprovalWorkflow(unittest.TestCase):
    def test_pending_and_rejected_never_publish_approved_does(self) -> None:
        agent = CampusFAQAgent(PROJECT_ROOT / "Doc", PROJECT_ROOT)
        resp = agent.answer("My email is stu@example.edu, what are the AI-DS lab timings?")

        with tempfile.TemporaryDirectory() as tmpdir:
            outbox = Path(tmpdir)
            d1 = create_draft(resp, outbox)
            d2 = create_draft(resp, outbox)

            self.assertEqual(len(list_drafts(outbox, status="pending")), 2)
            self.assertEqual(read_published(outbox), "")

            reject_draft(outbox, d1.draft_id, "Prof. Reviewer", "Duplicate")
            self.assertEqual(read_published(outbox), "")

            approve_draft(outbox, d2.draft_id, "Prof. Reviewer", "Verified against Doc/")
            published = read_published(outbox)
            self.assertIn("Prof. Reviewer", published)
            self.assertIn("[REDACTED_EMAIL]", published)
            self.assertNotIn("stu@example.edu", published)


class TestWebServerSmoke(unittest.TestCase):
    def test_http_endpoints_and_reload(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            docs_target = tmp_root / "Doc"
            docs_target.mkdir()
            for md in (PROJECT_ROOT / "Doc").glob("*.md"):
                (docs_target / md.name).write_text(md.read_text(encoding="utf-8"), encoding="utf-8")

            server = create_server(tmp_root, host="127.0.0.1", port=0)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"
                with urlopen(f"{base}/") as r:
                    self.assertEqual(r.status, 200)
                    html = r.read().decode("utf-8")
                    self.assertIn("VeriDesk", html)

                with urlopen(f"{base}/api/docs") as r:
                    self.assertEqual(r.status, 200)
                    docs_payload = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(len(docs_payload["docs"]), 10)

                with urlopen(f"{base}/api/rules") as r:
                    self.assertEqual(r.status, 200)
                    rules_payload = json.loads(r.read().decode("utf-8"))
                    self.assertIn("Rules for Adding New Data", rules_payload["content"])

                reload_req = Request(
                    f"{base}/api/reload",
                    data=b"{}",
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(reload_req) as r:
                    self.assertEqual(r.status, 200)
                    reload_payload = json.loads(r.read().decode("utf-8"))
                    self.assertTrue(reload_payload["reloaded"])
                    self.assertEqual(reload_payload["docs_count"], 10)

                req = Request(
                    f"{base}/api/ask",
                    data=json.dumps({"question": "What are the AI-DS lab timings?"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(req) as r:
                    self.assertEqual(r.status, 200)
                    payload = json.loads(r.read().decode("utf-8"))
                    self.assertFalse(payload["refused"])
                    self.assertIn("8:30 AM", payload["answer"])

                with urlopen(f"{base}/api/drafts") as r:
                    self.assertEqual(r.status, 200)
                    drafts_payload = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(drafts_payload["drafts"], [])
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
