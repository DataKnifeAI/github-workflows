import unittest
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".github/workflows/sayagaki-review.yml"
ASSOCIATION = (
    'contains(fromJSON(\'["OWNER","MEMBER","COLLABORATOR"]\'), '
    "github.event.comment.author_association)"
)


class SayagakiReviewWorkflow(unittest.TestCase):
    def test_comment_jobs_require_write_association(self) -> None:
        text = WF.read_text(encoding="utf-8")
        self.assertEqual(text.count(ASSOCIATION), 2)
        self.assertIn("github.event_name == 'issue_comment'", text)
        self.assertIn("github.event_name == 'pull_request_review_comment'", text)
        self.assertIn(
            "github.event.pull_request.head.repo.full_name == github.repository",
            text,
        )


if __name__ == "__main__":
    unittest.main()
