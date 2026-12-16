import unittest
from pathlib import Path


class TestActionYml(unittest.TestCase):
    def test_publish_step_includes_workflow_dispatch(self) -> None:
        text = (Path(__file__).resolve().parent / "action.yml").read_text(encoding="utf-8")
        submit = text.split("Submit the pull request review")[1].split(
            "Handle a review command"
        )[0]
        self.assertIn("github.event_name == 'workflow_dispatch'", submit)
        self.assertIn("github.sha", submit)


if __name__ == "__main__":
    unittest.main()
