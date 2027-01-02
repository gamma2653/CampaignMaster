"""Tests that the desktop GUI's forms keep what was stored and typed, and that its controls work."""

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

from PySide6 import QtCore, QtGui, QtWidgets

from campaign_master.ai import CompletionResponse
from campaign_master.content import api as content_api
from campaign_master.content import executing, planning

StandardButton = QtWidgets.QMessageBox.StandardButton


@pytest.fixture(scope="module")
def qapp():
    """Module-scoped QApplication for all GUI tests."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv)
    yield app


def _id(prefix: str, numeric: int) -> planning.ID:
    return planning.ID(prefix=prefix, numeric=numeric)


class TestPlanningForms:
    def test_text_keeps_line_breaks_and_markup(self, qapp):
        from campaign_master.gui.widgets.planning import RuleEdit

        text = "First line\n\nUse <b>bold</b> & more"
        widget = RuleEdit(planning.Rule(obj_id=_id("R", 1), description=text))
        assert widget.export_content().description == text

    def test_point_keeps_its_objective(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import PointEdit

        content_api.create_object(planning.Objective)
        second = content_api.create_object(planning.Objective)
        point = planning.Point(obj_id=_id("P", 1), objective=second.obj_id)
        assert PointEdit(point).export_content().objective == second.obj_id

    def test_point_without_objective_stays_without(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import PointEdit

        content_api.create_object(planning.Objective)
        assert PointEdit(planning.Point(obj_id=_id("P", 1))).export_content().objective is None

    def test_objective_missing_from_the_list_is_kept(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import PointEdit

        content_api.create_object(planning.Objective)
        point = planning.Point(obj_id=_id("P", 1), objective=_id("O", 77))
        assert PointEdit(point).export_content().objective == _id("O", 77)

    def test_segment_without_points_stays_without(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import SegmentEdit

        content_api.create_object(planning.Point)
        exported = SegmentEdit(planning.Segment(obj_id=_id("S", 1))).export_content()
        assert exported.start.numeric == 0
        assert exported.end.numeric == 0

    def test_a_point_created_for_one_end_can_be_chosen_for_the_other(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import SegmentEdit

        existing = content_api.create_object(planning.Point)
        widget = SegmentEdit(planning.Segment(obj_id=_id("S", 1), end=existing.obj_id))
        with patch.object(QtWidgets.QDialog, "exec", lambda dialog: QtWidgets.QDialog.DialogCode.Accepted):
            widget.start.create_new_object()

        created = widget.start.get_selected_id()
        assert created is not None
        assert created != existing.obj_id
        assert widget.end.get_selected_id() == existing.obj_id
        assert widget.end.id_select.findData(str(created)) >= 0

    def test_add_id_dialog_can_be_accepted(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import IDListEdit

        item = content_api.create_object(planning.Item)
        widget = IDListEdit(planning.Item)

        def press_ok(dialog):
            buttons = dialog.findChild(QtWidgets.QDialogButtonBox)
            buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).click()
            return dialog.result()

        with patch.object(QtWidgets.QDialog, "exec", press_ok):
            widget.add_id()
            widget.add_id()  # The same item again is not listed twice
        assert widget.get_ids() == [item.obj_id]

    def test_negative_numbers_are_kept(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import CharacterEdit

        widget = CharacterEdit(planning.Character(obj_id=_id("C", 1), attributes={"str": -2}, skills={"swim": 0}))
        assert widget.form_problem() is None
        exported = widget.export_content()
        assert exported.attributes == {"str": -2}
        assert exported.skills == {"swim": 0}

    @pytest.mark.parametrize("typed", ["high", "", "1.5"])
    def test_text_in_place_of_a_number_is_a_problem(self, qapp, db_session, typed):
        from campaign_master.gui.widgets.planning import CharacterEdit

        widget = CharacterEdit(planning.Character(obj_id=_id("C", 1), attributes={"str": 3}))
        widget.attributes.table_widget.item(0, 1).setText(typed)
        problem = widget.form_problem()
        assert problem is not None
        assert "str" in problem

    def test_repeated_and_missing_names_are_problems(self, qapp):
        from campaign_master.gui.widgets.planning import MapEdit

        widget = MapEdit({"color": "red", "size": ""})
        assert widget.problem("Properties") is None
        assert widget.get_map() == {"color": "red", "size": ""}

        widget.table_widget.item(1, 0).setText("color")
        assert "color" in widget.problem("Properties")

        widget.table_widget.item(1, 0).setText("")
        widget.table_widget.item(1, 1).setText("large")
        assert "large" in widget.problem("Properties")

    def test_an_empty_row_is_ignored_and_can_be_removed(self, qapp):
        from campaign_master.gui.widgets.planning import MapEdit

        widget = MapEdit({"color": "red"})
        widget.add_entry()
        assert widget.problem("Properties") is None
        assert widget.get_map() == {"color": "red"}

        widget.table_widget.setCurrentCell(1, 0)
        widget.remove_entry()
        assert widget.table_widget.rowCount() == 1

    def test_removing_a_segment_does_not_change_the_arc_itself(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import ArcEdit

        arc = planning.Arc(obj_id=_id("A", 1), segments=[planning.Segment(obj_id=_id("S", 1))])
        widget = ArcEdit(arc)
        widget.segments.list_widget.item(0).setSelected(True)
        widget.segments.remove_object()

        assert widget.export_content().segments == []
        assert len(arc.segments) == 1  # What stays when the dialog is cancelled

    def test_an_edit_in_an_imported_campaign_is_kept(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import CampaignPlanEdit

        rule = planning.Rule(obj_id=_id("R", 5), description="Old")
        editor = CampaignPlanEdit(planning.CampaignPlan(obj_id=_id("CampPlan", 5), rules=[rule]))

        def edit_and_accept(dialog):
            from campaign_master.gui.widgets.planning import RuleEdit

            dialog.findChild(RuleEdit).description.setPlainText("New")
            return QtWidgets.QDialog.DialogCode.Accepted

        with patch.object(QtWidgets.QDialog, "exec", edit_and_accept):
            editor.rules.edit_object(editor.rules.list_widget.item(0))
        assert editor.export_content().rules[0].description == "New"

    def test_an_object_that_cannot_be_stored_stays_in_the_form(self, qapp, db_session):
        from campaign_master.gui.widgets.planning import ListEdit

        widget = ListEdit(planning.Rule)
        with patch.object(
            QtWidgets.QDialog, "exec", lambda dialog: QtWidgets.QDialog.DialogCode.Accepted
        ), patch.object(content_api, "_create_object", side_effect=RuntimeError("database is locked")), patch.object(
            QtWidgets.QMessageBox, "warning"
        ) as mock_warn:
            widget.add_object()

        assert "database is locked" in mock_warn.call_args.args[2]
        assert len(widget.get_objects()) == 1


class TestMainWindow:
    def _window(self):
        from campaign_master.gui.main_window import CampaignMasterWindow

        return CampaignMasterWindow()

    def _close(self, window) -> bool:
        event = QtGui.QCloseEvent()
        window.closeEvent(event)
        return event.isAccepted()

    def test_nothing_typed_is_not_asked_about(self, qapp, db_session):
        window = self._window()
        window.new_campaign()
        with patch.object(QtWidgets.QMessageBox, "question") as mock_question:
            assert self._close(window)
            window.new_execution()
        mock_question.assert_not_called()

    def test_cancel_keeps_the_open_campaign(self, qapp, db_session):
        window = self._window()
        window.new_campaign()
        editor = window.current_editor
        editor.title.setText("Curse")
        with patch.object(QtWidgets.QMessageBox, "question", return_value=StandardButton.Cancel):
            assert not self._close(window)
            window.new_campaign()
            window.new_execution()
        assert window.current_editor is editor

    def test_discard_replaces_the_open_campaign(self, qapp, db_session):
        window = self._window()
        window.new_campaign()
        editor = window.current_editor
        editor.title.setText("Curse")
        with patch.object(QtWidgets.QMessageBox, "question", return_value=StandardButton.Discard):
            window.new_campaign()
        assert window.current_editor is not editor
        assert window.central_widget.indexOf(editor) == -1
        assert content_api.retrieve_objects(planning.CampaignPlan) == []

    def test_save_stores_and_goes_on(self, qapp, db_session):
        window = self._window()
        window.new_campaign()
        window.current_editor.title.setText("Curse")
        with patch.object(QtWidgets.QMessageBox, "question", return_value=StandardButton.Save), patch.object(
            QtWidgets.QMessageBox, "information"
        ):
            assert self._close(window)
        assert [plan.title for plan in content_api.retrieve_objects(planning.CampaignPlan)] == ["Curse"]
        assert not window.current_editor.has_unsaved_changes()

    def test_a_failed_save_does_not_close(self, qapp, db_session):
        window = self._window()
        window.new_campaign()
        window.current_editor.title.setText("Curse")
        with patch.object(QtWidgets.QMessageBox, "question", return_value=StandardButton.Save), patch.object(
            QtWidgets.QMessageBox, "critical"
        ) as mock_critical, patch("campaign_master.gui.main_window.save_plan", side_effect=RuntimeError("locked")):
            assert not self._close(window)
        mock_critical.assert_called_once()
        assert window.current_editor.has_unsaved_changes()

    def test_export_then_import_and_save(self, qapp, db_session, tmp_path):
        window = self._window()
        window.new_campaign()
        window.current_editor.title.setText("Rückkehr")
        window.current_editor.mark_saved()
        path = tmp_path / "plan.json"
        with patch.object(QtWidgets.QMessageBox, "information"), patch.object(
            QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(path), "")
        ), patch.object(QtWidgets.QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            window.export_campaign()
            window.import_campaign()
            assert window.current_editor.title.text() == "Rückkehr"
            assert window.current_editor.has_unsaved_changes()
            assert window.save_campaign()
        assert [plan.title for plan in content_api.retrieve_objects(planning.CampaignPlan)] == ["Rückkehr"]

    def test_export_asks_before_replacing_a_file_it_was_not_given(self, qapp, db_session, tmp_path):
        window = self._window()
        window.new_campaign()
        existing = tmp_path / "plan.json"
        existing.write_text("mine", encoding="utf-8")
        with patch.object(
            QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(tmp_path / "plan"), "")
        ), patch.object(QtWidgets.QMessageBox, "question", return_value=StandardButton.No):
            window.export_campaign()
        assert existing.read_text(encoding="utf-8") == "mine"

    def test_sessions_are_saved_and_updated_but_not_exported(self, qapp, db_session):
        window = self._window()
        window.new_campaign()
        assert window.export_action.isEnabled()
        window.new_execution()
        assert not window.export_action.isEnabled()

        with patch.object(QtWidgets.QMessageBox, "information"):
            for title in ("One", "Two"):
                window.current_editor.title_edit.setText(title)
                assert window.save_campaign()
        assert [ex.title for ex in content_api.retrieve_objects(executing.CampaignExecution)] == ["Two"]


def _session(**fields) -> executing.CampaignExecution:
    return executing.CampaignExecution(obj_id=_id("EX", 1), raw_session_notes="They met Grukk.", **fields)


def _ai_service(**attributes) -> MagicMock:
    """A stand-in that has only the methods the real service has."""
    from campaign_master.ai.service import AICompletionService

    service = MagicMock(spec=AICompletionService)
    service.is_enabled.return_value = True
    service.configure_mock(**attributes)
    return service


class TestSessionForm:
    def _widget(self, **fields):
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        return CampaignExecutionEdit(_session(**fields))

    def _use(self, service):
        return patch("campaign_master.gui.widgets.executing.AICompletionService.instance", return_value=service)

    def test_link_to_a_plan_not_in_the_list_is_kept(self, qapp, db_session):
        widget = self._widget(campaign_plan_id=_id("CampPlan", 8))
        assert widget.export_content().campaign_plan_id == _id("CampPlan", 8)

    def test_entries_are_shown_in_order(self, qapp, db_session):
        entries = [executing.ExecutionEntry(entity_id=_id("C", n), entity_type="Character") for n in (1, 2, 3)]
        widget = self._widget(entries=entries)
        layout = widget.entries_container_layout
        shown = [layout.itemAt(i).widget() for i in range(3)]
        assert shown == widget.entry_widgets

    def test_refining_sends_the_notes_and_instructions(self, qapp, db_session):
        service = _ai_service(**{"complete.return_value": CompletionResponse("Refined", "stop")})
        widget = self._widget()
        with self._use(service):
            widget._refine_session_notes()

        assert widget.refined_session_notes.toPlainText() == "Refined"
        sent = service.complete.call_args.kwargs["context"]["entity"]["current_value"]
        assert "They met Grukk." in sent
        assert "session scribe" in sent

    def test_a_refinement_error_is_shown(self, qapp, db_session):
        response = CompletionResponse("", "error", error_message="bad key")
        service = _ai_service(**{"complete.return_value": response})
        widget = self._widget(refined_session_notes="Kept")
        with self._use(service), patch.object(QtWidgets.QMessageBox, "critical") as mock_critical:
            widget._refine_session_notes()
        assert "bad key" in mock_critical.call_args.args[2]
        assert widget.refined_session_notes.toPlainText() == "Kept"

    def test_extraction_goes_on_after_an_error_and_reports_it(self, qapp, db_session):
        entries = [executing.ExecutionEntry(entity_id=_id("C", n), entity_type="Character") for n in (1, 2)]
        widget = self._widget(entries=entries)
        service = _ai_service(**{
            "complete.side_effect": [
                CompletionResponse("", "error", error_message="timed out"),
                CompletionResponse("Was there", "stop"),
            ]
        })
        with self._use(service), patch.object(QtWidgets.QMessageBox, "warning") as mock_warn:
            widget._auto_extract_entity_notes()
        assert "timed out" in mock_warn.call_args.args[2]
        assert [w.refined_notes.toPlainText() for w in widget.entry_widgets] == ["", "Was there"]


class TestGhostText:
    @pytest.fixture(params=["AILineEdit", "AITextEdit"])
    def widget(self, request, qapp):
        from campaign_master.gui.widgets import ai_widgets

        widget = getattr(ai_widgets, request.param)("abc")
        widget.hasFocus = lambda: True  # An offscreen window never has the focus
        self._move_cursor(widget, 3)
        service = _ai_service()
        with patch.object(ai_widgets.AICompletionService, "instance", return_value=service):
            widget.service = service
            yield widget

    @staticmethod
    def _move_cursor(widget, position):
        if isinstance(widget, QtWidgets.QLineEdit):
            widget.setCursorPosition(position)
        else:
            cursor = widget.textCursor()
            cursor.setPosition(position)
            widget.setTextCursor(cursor)

    @staticmethod
    def _text(widget) -> str:
        return widget.text() if isinstance(widget, QtWidgets.QLineEdit) else widget.toPlainText()

    @staticmethod
    def _press(widget, key):
        widget.keyPressEvent(QtGui.QKeyEvent(QtCore.QEvent.Type.KeyPress, key, QtCore.Qt.KeyboardModifier.NoModifier))

    def test_accepting_ends_the_request(self, widget):
        widget.trigger_completion()
        widget._on_chunk_received("abc def")
        assert self._text(widget) == "abc"

        self._press(widget, QtCore.Qt.Key.Key_Return)
        widget._on_chunk_received("abc def ghi")
        assert self._text(widget) == "abc def"
        assert widget._ghost_text == ""
        widget.service.complete_async_streaming.return_value.cancel.assert_called_once()

    def test_escape_ends_the_request(self, widget):
        widget.trigger_completion()
        widget._on_chunk_received("abc def")
        self._press(widget, QtCore.Qt.Key.Key_Escape)
        widget._on_chunk_received("abc def ghi")
        assert widget._ghost_text == ""
        assert self._text(widget) == "abc"

    def test_no_request_while_the_cursor_is_inside_the_text(self, widget):
        self._move_cursor(widget, 1)
        widget.trigger_completion()
        widget.service.complete_async_streaming.assert_not_called()

    def test_a_chunk_does_not_move_the_cursor(self, widget):
        widget.trigger_completion()
        self._move_cursor(widget, 1)
        widget._on_chunk_received("abc def")
        assert widget._ghost_text == ""
        position = (
            widget.cursorPosition() if isinstance(widget, QtWidgets.QLineEdit) else widget.textCursor().position()
        )
        assert position == 1

    def test_text_inserted_without_a_key_press_is_kept(self, widget):
        """As when it is dropped, pasted with the middle button or comes from an input method."""
        widget.trigger_completion()
        widget._on_chunk_received("abc def")
        if isinstance(widget, QtWidgets.QLineEdit):
            widget.insert("XYZ")
        else:
            widget.insertPlainText("XYZ")
        assert widget._ghost_text == ""
        assert self._text(widget) == "abcXYZ"

    def test_a_suggestion_the_document_returns_differently_is_not_counted_as_text(self, widget):
        """Qt returns a no-break space as a space, and a Windows line break as a plain one."""
        widget.trigger_completion()
        widget._on_chunk_received("abc\u00a0def\r\nghi")
        assert widget._ghost_text != ""
        assert self._text(widget) == "abc"

        self._press(widget, QtCore.Qt.Key.Key_Escape)
        assert self._text(widget) == "abc"

    def test_a_provider_error_is_not_offered_as_text(self, widget):
        widget.trigger_completion()
        widget._on_chunk_received("[Error: 401 invalid key]")
        assert widget._ghost_text == ""


class TestAgentSettings:
    def _dialog(self, *agents: dict):
        from campaign_master.gui.dialogs import AgentSettingsDialog

        for fields in agents:
            agent = content_api.create_object(planning.AgentConfig)
            for field, value in {"provider_type": "anthropic", "model": "m", **fields}.items():
                setattr(agent, field, value)
            content_api.update_object(agent)
        return AgentSettingsDialog()

    def _stored(self) -> list[planning.AgentConfig]:
        return content_api.retrieve_objects(planning.AgentConfig)

    def test_changes_to_every_agent_are_saved(self, qapp, db_session):
        dialog = self._dialog({"name": "One", "is_default": True}, {"name": "Two"})
        dialog.agent_list.setCurrentRow(0)
        dialog.name_edit.setText("First")
        dialog.agent_list.setCurrentRow(1)
        dialog.default_checkbox.setChecked(True)
        dialog.agent_list.setCurrentRow(0)
        assert dialog.name_edit.text() == "First"
        assert not dialog.default_checkbox.isChecked()
        assert [a.name for a in self._stored()] == ["One", "Two"]  # Nothing before Save

        assert dialog.save_changes()
        assert [(a.name, a.is_default) for a in self._stored()] == [("First", False), ("Two", True)]

    def test_values_not_touched_are_not_changed(self, qapp, db_session):
        dialog = self._dialog({"name": "One", "max_tokens": 20000, "temperature": 0.725})
        dialog.agent_list.setCurrentRow(0)
        dialog.name_edit.setText("First")
        assert dialog.save_changes()
        stored = self._stored()[0]
        assert (stored.name, stored.max_tokens, stored.temperature) == ("First", 20000, 0.725)

    def test_a_missing_provider_is_shown_empty_and_can_be_chosen(self, qapp, db_session):
        dialog = self._dialog({"name": "One"}, {"name": "Two", "provider_type": ""})
        dialog.agent_list.setCurrentRow(0)
        dialog.agent_list.setCurrentRow(1)
        assert dialog.provider_combo.currentText() == ""

        dialog.provider_combo.setCurrentText("anthropic")
        dialog.model_combo.setCurrentText("m")
        assert dialog.save_changes()
        assert [a.provider_type for a in self._stored()] == ["anthropic", "anthropic"]

    def test_an_invalid_agent_is_shown_and_nothing_saved(self, qapp, db_session):
        dialog = self._dialog({"name": "One"}, {"name": "Two"})
        dialog.agent_list.setCurrentRow(0)
        dialog.name_edit.setText("")
        dialog.agent_list.setCurrentRow(1)
        dialog.name_edit.setText("Second")

        assert not dialog.save_changes()
        assert dialog.agent_list.currentRow() == 0
        assert "Name is required" in dialog.status_label.text()
        assert [a.name for a in self._stored()] == ["One", "Two"]

    def test_adding_and_removing_keep_other_changes(self, qapp, db_session):
        dialog = self._dialog({"name": "One"})
        dialog.agent_list.setCurrentRow(0)
        dialog.name_edit.setText("First")
        dialog.add_agent()
        assert dialog.name_edit.text() == "New Agent"
        assert dialog.model_combo.count() > 0
        with patch.object(QtWidgets.QMessageBox, "question", return_value=StandardButton.Yes):
            dialog.remove_agent()
        assert dialog.save_changes()
        assert [a.name for a in self._stored()] == ["First"]
