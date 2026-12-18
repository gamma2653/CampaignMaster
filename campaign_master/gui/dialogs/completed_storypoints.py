"""
Dialog showing a campaign plan's completed story points: the points a session linked to the
plan marked Completed, each with those sessions.
"""

from html import escape

from PySide6 import QtCore, QtWidgets

from campaign_master.content import executing, planning

UNNAMED_POINT_TEXT = "(unnamed story point)"
UNTITLED_SESSION_TEXT = "Untitled Session"
NO_DATE_TEXT = "(no date)"
NO_STORYPOINTS_TEXT = "This plan has no story points yet."
NONE_COMPLETED_TEXT = (
    "No story point in this plan has been marked Completed in a session yet.\n\n"
    "Mark story points in a session's Entity Tracking (Execution menu), with the session "
    "linked to this plan. A session can only be linked to a plan that has been saved."
)


def summary_text(plan: planning.CampaignPlan, completed: list[executing.CompletedStorypoint]) -> str:
    """The line above the list, e.g. "Curse: 1 of 3 story points completed"."""
    return f"{plan.title or 'Untitled Campaign'}: {len(completed)} of {len(plan.storypoints)} story points completed"


def sessions_text(count: int) -> str:
    """How many sessions completed a point, e.g. "Completed in 2 sessions"."""
    return f"Completed in {count} session" + ("" if count == 1 else "s")


def notes_tooltip(notes: str) -> str:
    """The notes as a tooltip: rich text, since Qt wraps no other kind, with the notes themselves escaped."""
    return f'<p style="white-space: pre-wrap">{escape(notes)}</p>' if notes else ""


class CompletedStorypointsDialog(QtWidgets.QDialog):
    """
    Lists the story points of a plan that a session linked to the plan marked Completed, in the
    plan's order, each with those sessions (see ``executing.completed_storypoints``).
    """

    def __init__(
        self,
        plan: planning.CampaignPlan,
        completed: list[executing.CompletedStorypoint],
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Completed Story Points")
        self.setMinimumWidth(600)
        self.setMinimumHeight(400)

        layout = QtWidgets.QVBoxLayout(self)

        self.summary_label = QtWidgets.QLabel(summary_text(plan, completed))
        # A plan's title is the user's own text, never markup.
        self.summary_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.summary_label)

        self.tree = QtWidgets.QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Story point / session", "Session date", "Notes"])
        self.tree.setWordWrap(True)
        for point in completed:
            point_item = QtWidgets.QTreeWidgetItem(
                [
                    f"{point.name or UNNAMED_POINT_TEXT} ({point.point_id})",
                    "",
                    sessions_text(len(point.completions)),
                ]
            )
            point_item.setData(0, QtCore.Qt.ItemDataRole.UserRole, str(point.point_id))
            for completion in point.completions:
                session_item = QtWidgets.QTreeWidgetItem(
                    [
                        f"{completion.title or UNTITLED_SESSION_TEXT} ({completion.execution_id})",
                        completion.session_date or NO_DATE_TEXT,
                        completion.notes,
                    ]
                )
                session_item.setToolTip(2, notes_tooltip(completion.notes))
                session_item.setData(0, QtCore.Qt.ItemDataRole.UserRole, str(completion.execution_id))
                point_item.addChild(session_item)
            self.tree.addTopLevelItem(point_item)
        self.tree.expandAll()
        self.tree.resizeColumnToContents(0)
        layout.addWidget(self.tree)

        self.empty_label = QtWidgets.QLabel(NO_STORYPOINTS_TEXT if not plan.storypoints else NONE_COMPLETED_TEXT)
        self.empty_label.setWordWrap(True)
        self.empty_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)

        self.tree.setVisible(bool(completed))
        self.empty_label.setVisible(not completed)

        button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
