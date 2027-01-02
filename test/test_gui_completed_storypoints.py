"""Tests for the GUI's completed story points dialog and the Plan menu action that opens it."""

import os
import subprocess
import sys
from unittest.mock import MagicMock, patch

import pytest

# The Windows ARM job installs the project without the GUI extra.
pytest.importorskip("PySide6.QtWidgets")


def _can_create_qapp() -> bool:
    """Check whether QApplication can be created without aborting the process."""
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import os; os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen'); "
                "from PySide6.QtWidgets import QApplication; QApplication([])",
            ],
            timeout=10,
            capture_output=True,
        )
        return result.returncode == 0
    except Exception:
        return False


_gui_available = _can_create_qapp()
pytestmark = pytest.mark.skipif(not _gui_available, reason="Cannot create QApplication")

if _gui_available:
    if "QT_QPA_PLATFORM" not in os.environ and not os.environ.get("DISPLAY"):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6 import QtCore, QtWidgets

from campaign_master.content import executing, planning


@pytest.fixture(scope="module")
def qapp():
    """Module-scoped QApplication for all GUI tests."""
    if "QT_QPA_PLATFORM" not in os.environ and not os.environ.get("DISPLAY"):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv)
    yield app


def _id(prefix: str, numeric: int) -> planning.ID:
    return planning.ID(prefix=prefix, numeric=numeric)


@pytest.fixture
def plan():
    return planning.CampaignPlan(
        obj_id=_id("CampPlan", 1),
        title="Curse",
        storypoints=[
            planning.Point(obj_id=_id("P", 1), name="The Ambush"),
            planning.Point(obj_id=_id("P", 2), name="The Mill"),
        ],
    )


@pytest.fixture
def execution():
    return executing.CampaignExecution(
        obj_id=_id("EX", 4),
        campaign_plan_id=_id("CampPlan", 1),
        title="Session One",
        session_date="2026-01-10",
        entries=[
            executing.ExecutionEntry(
                entity_id=_id("P", 1),
                entity_type="Point",
                status=executing.ExecutionStatus.COMPLETED,
                refined_notes="The bandits fled.",
            ),
        ],
    )


class TestCompletedStorypointsDialog:
    def test_lists_points_with_their_sessions(self, qapp, plan, execution):
        from campaign_master.gui.dialogs import CompletedStorypointsDialog

        completed = executing.completed_storypoints(plan, [execution])
        dialog = CompletedStorypointsDialog(plan, completed)

        assert dialog.summary_label.text() == "Curse: 1 of 2 story points completed"
        assert not dialog.tree.isHidden()
        assert dialog.empty_label.isHidden()
        assert dialog.tree.topLevelItemCount() == 1

        point_item = dialog.tree.topLevelItem(0)
        assert point_item.text(0) == f"The Ambush ({_id('P', 1)})"
        assert point_item.text(2) == "Completed in 1 session"
        assert point_item.childCount() == 1

        session_item = point_item.child(0)
        assert session_item.text(0) == f"Session One ({_id('EX', 4)})"
        assert session_item.text(1) == "2026-01-10"
        assert session_item.text(2) == "The bandits fled."

    def test_untitled_undated_session_and_unnamed_point(self, qapp):
        from campaign_master.gui.dialogs.completed_storypoints import (
            NO_DATE_TEXT,
            UNNAMED_POINT_TEXT,
            UNTITLED_SESSION_TEXT,
            CompletedStorypointsDialog,
        )

        plan = planning.CampaignPlan(obj_id=_id("CampPlan", 1), storypoints=[planning.Point(obj_id=_id("P", 7))])
        execution = executing.CampaignExecution(
            obj_id=_id("EX", 2),
            campaign_plan_id=plan.obj_id,
            entries=[executing.ExecutionEntry(entity_id=_id("P", 7), status=executing.ExecutionStatus.COMPLETED)],
        )
        dialog = CompletedStorypointsDialog(plan, executing.completed_storypoints(plan, [execution]))

        point_item = dialog.tree.topLevelItem(0)
        assert point_item.text(0) == f"{UNNAMED_POINT_TEXT} ({_id('P', 7)})"
        assert point_item.child(0).text(0) == f"{UNTITLED_SESSION_TEXT} ({_id('EX', 2)})"
        assert point_item.child(0).text(1) == NO_DATE_TEXT
        assert dialog.summary_label.text() == "Untitled Campaign: 1 of 1 story points completed"

    def test_titles_and_notes_are_not_read_as_markup(self, qapp, plan, execution):
        from campaign_master.gui.dialogs import CompletedStorypointsDialog

        plan.title = "<b>Curse</b>"
        execution.entries[0].refined_notes = "Found <i>the</i> key\nand left"
        dialog = CompletedStorypointsDialog(plan, executing.completed_storypoints(plan, [execution]))

        assert dialog.summary_label.textFormat() == QtCore.Qt.TextFormat.PlainText
        session_item = dialog.tree.topLevelItem(0).child(0)
        assert session_item.text(2) == "Found <i>the</i> key\nand left"
        assert "Found &lt;i&gt;the&lt;/i&gt; key\nand left" in session_item.toolTip(2)

    def test_session_without_notes_has_no_tooltip(self, qapp, plan, execution):
        from campaign_master.gui.dialogs import CompletedStorypointsDialog

        execution.entries[0].refined_notes = ""
        dialog = CompletedStorypointsDialog(plan, executing.completed_storypoints(plan, [execution]))
        assert dialog.tree.topLevelItem(0).child(0).toolTip(2) == ""

    def test_none_completed(self, qapp, plan):
        from campaign_master.gui.dialogs.completed_storypoints import NONE_COMPLETED_TEXT, CompletedStorypointsDialog

        dialog = CompletedStorypointsDialog(plan, [])
        assert dialog.tree.isHidden()
        assert not dialog.empty_label.isHidden()
        assert dialog.empty_label.text() == NONE_COMPLETED_TEXT
        assert dialog.summary_label.text() == "Curse: 0 of 2 story points completed"

    def test_plan_without_story_points(self, qapp):
        from campaign_master.gui.dialogs.completed_storypoints import NO_STORYPOINTS_TEXT, CompletedStorypointsDialog

        plan = planning.CampaignPlan(obj_id=_id("CampPlan", 3), title="Empty")
        dialog = CompletedStorypointsDialog(plan, [])
        assert dialog.empty_label.text() == NO_STORYPOINTS_TEXT


class _StubEditor(QtWidgets.QWidget):
    """Stands in for the plan and session editors: an empty form with nothing to save."""

    def has_unsaved_changes(self) -> bool:
        return False


class TestCompletedStorypointsAction:
    @patch("campaign_master.gui.main_window.content_api")
    def test_disabled_until_a_plan_is_open(self, mock_api, qapp):
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.main_window import CampaignMasterWindow

        window = CampaignMasterWindow()
        assert not window.completed_storypoints_action.isEnabled()

    @patch("campaign_master.gui.main_window.CampaignExecutionEdit", _StubEditor)
    @patch("campaign_master.gui.main_window.CampaignPlanEdit", _StubEditor)
    @patch("campaign_master.gui.main_window.content_api")
    def test_enabled_for_a_plan_and_disabled_for_a_session(self, mock_api, qapp):
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.main_window import CampaignMasterWindow

        window = CampaignMasterWindow()
        window.new_campaign()
        assert window.completed_storypoints_action.isEnabled()

        window.new_execution()
        assert not window.completed_storypoints_action.isEnabled()

    @patch("campaign_master.gui.main_window.content_api")
    def test_without_a_plan_says_so(self, mock_api, qapp):
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.main_window import CampaignMasterWindow

        window = CampaignMasterWindow()
        window.current_editor = None
        with patch.object(QtWidgets.QMessageBox, "information") as mock_info, patch(
            "campaign_master.gui.main_window.CompletedStorypointsDialog"
        ) as mock_dialog:
            window.show_completed_storypoints()

        mock_info.assert_called_once()
        mock_dialog.assert_not_called()

    @patch("campaign_master.gui.main_window.content_api")
    def test_opens_dialog_for_the_open_plan(self, mock_api, qapp, plan, execution):
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.main_window import CampaignMasterWindow
        from campaign_master.gui.widgets.planning import CampaignPlanEdit

        window = CampaignMasterWindow()
        editor = MagicMock(spec=CampaignPlanEdit)
        editor.export_content.return_value = plan
        window.current_editor = editor
        mock_api.retrieve_objects.return_value = [execution]

        with patch("campaign_master.gui.main_window.CompletedStorypointsDialog") as mock_dialog:
            window.show_completed_storypoints()

        mock_api.retrieve_objects.assert_called_with(executing.CampaignExecution, proto_user_id=0)
        shown_plan, shown_completed = mock_dialog.call_args.args[:2]
        assert shown_plan is plan
        assert shown_completed == executing.completed_storypoints(plan, [execution])
        mock_dialog.return_value.exec.assert_called_once()

    @patch("campaign_master.gui.main_window.content_api")
    def test_load_error_is_reported(self, mock_api, qapp, plan):
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.main_window import CampaignMasterWindow
        from campaign_master.gui.widgets.planning import CampaignPlanEdit

        window = CampaignMasterWindow()
        editor = MagicMock(spec=CampaignPlanEdit)
        editor.export_content.return_value = plan
        window.current_editor = editor
        mock_api.retrieve_objects.side_effect = RuntimeError("database is locked")

        with patch.object(QtWidgets.QMessageBox, "critical") as mock_critical, patch(
            "campaign_master.gui.main_window.CompletedStorypointsDialog"
        ) as mock_dialog:
            window.show_completed_storypoints()

        mock_critical.assert_called_once()
        assert "database is locked" in mock_critical.call_args.args[2]
        mock_dialog.assert_not_called()
