"""Tests for GUI widgets: ExecutionEntryEdit, CampaignExecutionEdit, and the coordinates of LocationEdit."""

import os
import subprocess
import sys
from unittest import TestCase
from unittest.mock import MagicMock, patch

import pytest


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
    # Only set env and import Qt when we know it works
    if "QT_QPA_PLATFORM" not in os.environ and not os.environ.get("DISPLAY"):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6 import QtCore, QtWidgets

from campaign_master.content import executing, planning


@pytest.fixture(scope="module")
def qapp():
    """Module-scoped QApplication for all GUI tests."""
    # Use offscreen platform on headless environments (e.g. CI)
    if "QT_QPA_PLATFORM" not in os.environ and not os.environ.get("DISPLAY"):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv)
    yield app


@pytest.fixture
def entry():
    """Create a sample ExecutionEntry."""
    return executing.ExecutionEntry(
        entity_id=planning.ID(prefix="C", numeric=1),
        entity_type="Character",
        status=executing.ExecutionStatus.IN_PROGRESS,
        raw_notes="Found the goblin",
        refined_notes="A goblin was encountered in the cave",
    )


@pytest.fixture
def execution():
    """Create a sample CampaignExecution."""
    return executing.CampaignExecution(
        obj_id=planning.ID(prefix="EX", numeric=1),
        campaign_plan_id=planning.ID(prefix="CampPlan", numeric=0),
        title="Session One",
        session_date="2025-01-15",
        raw_session_notes="The party entered the dungeon.",
        refined_session_notes="",
        refinement_mode=executing.RefinementMode.NARRATIVE,
        entries=[
            executing.ExecutionEntry(
                entity_id=planning.ID(prefix="C", numeric=1),
                entity_type="Character",
                status=executing.ExecutionStatus.NOT_ENCOUNTERED,
                raw_notes="",
                refined_notes="",
            ),
            executing.ExecutionEntry(
                entity_id=planning.ID(prefix="L", numeric=2),
                entity_type="Location",
                status=executing.ExecutionStatus.COMPLETED,
                raw_notes="Party visited",
                refined_notes="The party explored the area",
            ),
        ],
    )


class TestExecutionEntryEdit:
    """Tests for the ExecutionEntryEdit widget."""

    def test_create_with_no_entry(self, qapp):
        """Widget should be created with default empty state."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit()
        assert widget.entity_id_label.text() == ""
        assert widget.entity_type_label.text() == ""
        assert widget.raw_notes.toPlainText() == ""
        assert widget.refined_notes.toPlainText() == ""

    def test_create_with_entry(self, qapp, entry):
        """Widget should display entry data when initialized with an entry."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)
        assert widget.entity_id_label.text() == str(entry.entity_id)
        assert widget.entity_type_label.text() == "Character"
        assert widget.raw_notes.toPlainText() == "Found the goblin"
        assert widget.refined_notes.toPlainText() == "A goblin was encountered in the cave"

    def test_entity_id_is_readonly(self, qapp, entry):
        """Entity ID field should be read-only."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)
        assert widget.entity_id_label.isReadOnly()

    def test_refined_notes_is_readonly(self, qapp, entry):
        """Refined notes field should be read-only."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)
        assert widget.refined_notes.isReadOnly()

    def test_status_combo_values(self, qapp, entry):
        """Status combo should contain all ExecutionStatus values."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)
        status_values = [widget.status_combo.itemData(i) for i in range(widget.status_combo.count())]
        for status in executing.ExecutionStatus:
            assert status.value in status_values

    def test_status_combo_reflects_entry(self, qapp, entry):
        """Status combo should show the entry's current status."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)
        assert widget.status_combo.currentData() == executing.ExecutionStatus.IN_PROGRESS.value

    def test_export_entry(self, qapp, entry):
        """export_entry should return an ExecutionEntry matching the widget state."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)
        exported = widget.export_entry()

        assert exported.entity_id == entry.entity_id
        assert exported.entity_type == "Character"
        assert exported.status == executing.ExecutionStatus.IN_PROGRESS
        assert exported.raw_notes == "Found the goblin"
        assert exported.refined_notes == "A goblin was encountered in the cave"

    def test_export_after_edit(self, qapp, entry):
        """export_entry should reflect changes made by the user."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)

        # Simulate user edits
        widget.raw_notes.setPlainText("Updated notes")
        widget.status_combo.setCurrentIndex(widget.status_combo.findData(executing.ExecutionStatus.COMPLETED.value))

        exported = widget.export_entry()
        assert exported.raw_notes == "Updated notes"
        assert exported.status == executing.ExecutionStatus.COMPLETED

    def test_export_with_invalid_id(self, qapp):
        """export_entry should handle invalid entity ID gracefully."""
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit()
        widget.entity_id_label.setText("invalid-id-format")
        exported = widget.export_entry()
        assert exported.entity_id.prefix == "MISC"
        assert exported.entity_id.numeric == 0


class TestCampaignExecutionEdit:
    """Tests for the CampaignExecutionEdit widget."""

    @patch("campaign_master.gui.widgets.planning.content_api")
    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_create_with_no_execution(self, mock_exec_api, mock_plan_api, qapp):
        """Widget should create without errors when no execution is provided."""
        mock_exec_api.retrieve_objects.return_value = []
        mock_plan_api.generate_id.return_value = planning.ID(prefix="EX", numeric=0)
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit()
        assert widget.title_edit.text() == ""
        assert widget.session_date.text() == ""

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_create_with_execution(self, mock_api, qapp, execution):
        """Widget should populate fields from execution data."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)
        assert widget.title_edit.text() == "Session One"
        assert widget.session_date.text() == "2025-01-15"
        assert widget.raw_session_notes.toPlainText() == "The party entered the dungeon."
        assert widget.refined_session_notes.toPlainText() == ""

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_loads_existing_entries(self, mock_api, qapp, execution):
        """Widget should create entry widgets for each entry in the execution."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)
        assert len(widget.entry_widgets) == 2

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_refinement_mode_combo(self, mock_api, qapp, execution):
        """Refinement mode combo should reflect execution data."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)
        assert widget.refinement_mode.currentData() == "narrative"

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_export_content(self, mock_api, qapp, execution):
        """export_content should return a CampaignExecution with all form data."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)
        exported = widget.export_content()

        assert exported.title == "Session One"
        assert exported.session_date == "2025-01-15"
        assert exported.raw_session_notes == "The party entered the dungeon."
        assert exported.refinement_mode == executing.RefinementMode.NARRATIVE
        assert len(exported.entries) == 2

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_export_after_title_edit(self, mock_api, qapp, execution):
        """export_content should reflect user edits to the title."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)
        widget.title_edit.setText("Edited Title")
        exported = widget.export_content()
        assert exported.title == "Edited Title"

    @patch("campaign_master.gui.widgets.planning.content_api")
    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_import_content(self, mock_exec_api, mock_plan_api, qapp):
        """import_content should update all form fields from a CampaignExecution."""
        mock_exec_api.retrieve_objects.return_value = []
        mock_plan_api.generate_id.return_value = planning.ID(prefix="EX", numeric=0)
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit()
        assert widget.title_edit.text() == ""

        new_execution = executing.CampaignExecution(
            obj_id=planning.ID(prefix="EX", numeric=5),
            campaign_plan_id=planning.ID(prefix="CampPlan", numeric=0),
            title="Imported Session",
            session_date="2025-12-25",
            raw_session_notes="Imported notes",
            refined_session_notes="Refined imported",
            refinement_mode=executing.RefinementMode.STRUCTURED,
            entries=[
                executing.ExecutionEntry(
                    entity_id=planning.ID(prefix="I", numeric=3),
                    entity_type="Item",
                    status=executing.ExecutionStatus.SKIPPED,
                ),
            ],
        )

        widget.import_content(new_execution)
        assert widget.title_edit.text() == "Imported Session"
        assert widget.session_date.text() == "2025-12-25"
        assert widget.raw_session_notes.toPlainText() == "Imported notes"
        assert widget.refined_session_notes.toPlainText() == "Refined imported"
        assert widget.refinement_mode.currentData() == "structured"
        assert len(widget.entry_widgets) == 1

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_import_clears_previous_entries(self, mock_api, qapp, execution):
        """import_content should remove old entries before adding new ones."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)
        assert len(widget.entry_widgets) == 2

        empty_execution = executing.CampaignExecution(
            obj_id=planning.ID(prefix="EX", numeric=2),
            entries=[],
        )
        widget.import_content(empty_execution)
        assert len(widget.entry_widgets) == 0

    @patch("campaign_master.gui.widgets.planning.content_api")
    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_populate_without_plan_shows_warning(self, mock_exec_api, mock_plan_api, qapp):
        """Populate entries should show warning when no plan is selected."""
        mock_exec_api.retrieve_objects.return_value = []
        mock_plan_api.generate_id.return_value = planning.ID(prefix="EX", numeric=0)
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit()

        with patch.object(QtWidgets.QMessageBox, "warning") as mock_warn:
            widget._populate_entries_from_plan()
            mock_warn.assert_called_once()

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_refine_without_ai_shows_warning(self, mock_api, qapp, execution):
        """Refine notes should show warning when AI is not configured."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)

        mock_service = MagicMock()
        mock_service.is_enabled.return_value = False
        mock_service.get_current_provider.return_value = None

        with patch(
            "campaign_master.gui.widgets.executing.AICompletionService.instance",
            return_value=mock_service,
        ):
            with patch.object(QtWidgets.QMessageBox, "warning") as mock_warn:
                widget._refine_session_notes()
                mock_warn.assert_called_once()

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_refine_with_ai_updates_notes(self, mock_api, qapp, execution):
        """Successful AI refinement should update the refined notes field."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)

        mock_response = MagicMock()
        mock_response.text = "Refined by AI"

        mock_service = MagicMock()
        mock_service.is_enabled.return_value = True
        mock_service.get_current_provider.return_value = MagicMock()
        mock_service.complete.return_value = mock_response

        with patch(
            "campaign_master.gui.widgets.executing.AICompletionService.instance",
            return_value=mock_service,
        ):
            widget._refine_session_notes()

        assert widget.refined_session_notes.toPlainText() == "Refined by AI"

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_ui_elements_exist(self, mock_api, qapp, execution):
        """Widget should have all expected UI elements."""
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)

        assert widget.title_edit is not None
        assert widget.session_date is not None
        assert widget.plan_select is not None
        assert widget.raw_session_notes is not None
        assert widget.refined_session_notes is not None
        assert widget.refinement_mode is not None
        assert widget.refine_button is not None
        assert widget.populate_button is not None
        assert widget.auto_extract_button is not None
        assert widget.save_button is not None

    @patch("campaign_master.gui.widgets.planning.content_api")
    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_session_date_placeholder(self, mock_exec_api, mock_plan_api, qapp):
        """Session date field should have YYYY-MM-DD placeholder."""
        mock_exec_api.retrieve_objects.return_value = []
        mock_plan_api.generate_id.return_value = planning.ID(prefix="EX", numeric=0)
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit()
        assert widget.session_date.placeholderText() == "YYYY-MM-DD"


class TestLocationEdit:
    """Saving a location without coordinates deletes the stored ones, so a typo must not be read as none."""

    def _widget(self, coords=(10.5, 20.5)):
        from campaign_master.gui.widgets.planning import LocationEdit

        return LocationEdit(planning.Location(obj_id=planning.ID(prefix="L", numeric=1), name="Keep", coords=coords))

    def _type(self, widget, latitude: str, longitude: str, altitude: str):
        widget._latitude.setText(latitude)
        widget._longitude.setText(longitude)
        widget._altitude.setText(altitude)

    @pytest.mark.parametrize("coords", [None, (0.0, 0.0), (10.5, 20.5), (1.0, 2.0, 3.0)])
    def test_untouched_coords_are_exported_unchanged(self, qapp, coords):
        widget = self._widget(coords)
        assert widget.form_problem() is None
        assert widget.export_content().coords == coords

    def test_emptied_fields_clear_the_coords(self, qapp):
        widget = self._widget()
        self._type(widget, "", " ", "")
        assert widget.form_problem() is None
        assert widget.export_content().coords is None

    @pytest.mark.parametrize(
        ("typed", "named"),
        [
            (("abc", "20.5", ""), "Latitude"),
            (("10.5", "20,5", ""), "Longitude"),
            (("10.5", "20.5", "high"), "Altitude"),
            (("nan", "20.5", ""), "Latitude"),
            (("10.5", "inf", ""), "Longitude"),
            (("10.5", "", ""), "both"),
            (("", "20.5", ""), "both"),
            (("", "", "3"), "both"),
            (("90.5", "20.5", ""), "Latitude must be between"),
            (("10.5", "-181", ""), "Longitude must be between"),
        ],
    )
    def test_unreadable_coords_are_a_problem_not_none(self, qapp, typed, named):
        widget = self._widget()
        self._type(widget, *typed)

        problem = widget.form_problem()
        assert problem is not None
        assert named in problem
        with pytest.raises(ValueError):
            widget.export_content()

    def test_altitude_can_be_added_and_removed(self, qapp):
        widget = self._widget((10.5, 20.5))
        self._type(widget, "10.5", "20.5", "-3")
        assert widget.export_content().coords == (10.5, 20.5, -3.0)

        self._type(widget, "10.5", "20.5", "")
        assert widget.export_content().coords == (10.5, 20.5)

    def test_coords_at_the_limits_are_accepted(self, qapp):
        widget = self._widget()
        self._type(widget, "-90", "180", "")
        assert widget.form_problem() is None
        assert widget.export_content().coords == (-90.0, 180.0)

    def test_ok_keeps_the_dialog_open_until_the_coords_are_readable(self, qapp):
        from campaign_master.gui.widgets.planning import _create_edit_dialog

        parent = QtWidgets.QWidget()
        widget = self._widget()
        dialog = _create_edit_dialog(parent, "Edit Location", widget)
        accepted = []
        dialog.accepted.connect(lambda: accepted.append(True))
        button_box = dialog.findChild(QtWidgets.QDialogButtonBox)
        ok_button = button_box.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)

        widget._latitude.setText("abc")
        with patch.object(QtWidgets.QMessageBox, "warning") as mock_warn:
            ok_button.click()
            mock_warn.assert_called_once()
        assert accepted == []

        widget._latitude.setText("11.5")
        with patch.object(QtWidgets.QMessageBox, "warning") as mock_warn:
            ok_button.click()
            mock_warn.assert_not_called()
        assert accepted == [True]
        assert widget.export_content().coords == (11.5, 20.5)


def _named_plan() -> planning.CampaignPlan:
    """A plan with one named character and one unnamed location."""
    return planning.CampaignPlan(
        obj_id=planning.ID(prefix="CampPlan", numeric=1),
        title="Curse",
        characters=[planning.Character(obj_id=planning.ID(prefix="C", numeric=10), name="Hero")],
        locations=[planning.Location(obj_id=planning.ID(prefix="L", numeric=20))],
    )


class TestEntityNames:
    """Tracked entities are shown, and given to the AI, by their names in the linked plan."""

    def test_entry_shows_name(self, qapp, entry):
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry, entity_name="Grukk")
        assert widget.entity_name_label.text() == "Grukk"
        assert widget.extraction_name() == "Grukk"

    def test_entry_without_name(self, qapp, entry):
        from campaign_master.gui.widgets.executing import UNKNOWN_NAME_TEXT, ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry)
        assert widget.entity_name_label.text() == UNKNOWN_NAME_TEXT
        assert widget.extraction_name() == str(entry.entity_id)

    def test_name_does_not_change_export(self, qapp, entry):
        from campaign_master.gui.widgets.executing import ExecutionEntryEdit

        widget = ExecutionEntryEdit(entry, entity_name="Grukk")
        assert widget.export_entry().entity_id == entry.entity_id

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_populate_names_entries(self, mock_api, qapp):
        from campaign_master.gui.widgets.executing import UNKNOWN_NAME_TEXT, CampaignExecutionEdit

        plan = _named_plan()
        mock_api.retrieve_objects.return_value = [plan]
        mock_api.retrieve_object.return_value = plan
        execution = executing.CampaignExecution(
            obj_id=planning.ID(prefix="EX", numeric=1),
            campaign_plan_id=plan.obj_id,
        )

        widget = CampaignExecutionEdit(execution)
        widget._populate_entries_from_plan()

        names = {w.entity_id_label.text(): w.entity_name_label.text() for w in widget.entry_widgets}
        assert names == {
            str(planning.ID(prefix="C", numeric=10)): "Hero",
            str(planning.ID(prefix="L", numeric=20)): UNKNOWN_NAME_TEXT,
        }

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_existing_entries_named_on_open(self, mock_api, qapp):
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        plan = _named_plan()
        mock_api.retrieve_objects.return_value = [plan]
        mock_api.retrieve_object.return_value = plan
        execution = executing.CampaignExecution(
            obj_id=planning.ID(prefix="EX", numeric=1),
            campaign_plan_id=plan.obj_id,
            entries=[
                executing.ExecutionEntry(entity_id=planning.ID(prefix="C", numeric=10), entity_type="Character"),
            ],
        )

        widget = CampaignExecutionEdit(execution)
        assert widget.entry_widgets[0].entity_name_label.text() == "Hero"

    @patch("campaign_master.gui.widgets.planning.content_api")
    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_import_names_entries(self, mock_exec_api, mock_plan_api, qapp):
        from campaign_master.gui.widgets.executing import UNKNOWN_NAME_TEXT, CampaignExecutionEdit

        plan = _named_plan()
        mock_exec_api.retrieve_objects.return_value = [plan]
        mock_exec_api.retrieve_object.return_value = plan
        mock_plan_api.generate_id.return_value = planning.ID(prefix="EX", numeric=0)

        widget = CampaignExecutionEdit()
        widget.import_content(
            executing.CampaignExecution(
                obj_id=planning.ID(prefix="EX", numeric=3),
                campaign_plan_id=plan.obj_id,
                entries=[
                    executing.ExecutionEntry(entity_id=planning.ID(prefix="C", numeric=10), entity_type="Character"),
                    executing.ExecutionEntry(entity_id=planning.ID(prefix="C", numeric=99), entity_type="Character"),
                ],
            )
        )

        assert [w.entity_name_label.text() for w in widget.entry_widgets] == ["Hero", UNKNOWN_NAME_TEXT]
        assert [w.extraction_name() for w in widget.entry_widgets] == [
            "Hero",
            str(planning.ID(prefix="C", numeric=99)),
        ]

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_changing_plan_renames_entries(self, mock_api, qapp):
        from campaign_master.gui.widgets.executing import UNKNOWN_NAME_TEXT, CampaignExecutionEdit

        plan = _named_plan()
        mock_api.retrieve_objects.return_value = [plan]
        mock_api.retrieve_object.return_value = plan
        execution = executing.CampaignExecution(
            obj_id=planning.ID(prefix="EX", numeric=1),
            campaign_plan_id=planning.ID(prefix="CampPlan", numeric=0),
            entries=[
                executing.ExecutionEntry(entity_id=planning.ID(prefix="C", numeric=10), entity_type="Character"),
            ],
        )

        widget = CampaignExecutionEdit(execution)
        assert widget.entry_widgets[0].entity_name_label.text() == UNKNOWN_NAME_TEXT

        widget.plan_select.setCurrentIndex(widget.plan_select.findData(str(plan.obj_id)))
        assert widget.entry_widgets[0].entity_name_label.text() == "Hero"

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_unreadable_plan_leaves_names_unknown(self, mock_api, qapp):
        from campaign_master.gui.widgets.executing import UNKNOWN_NAME_TEXT, CampaignExecutionEdit

        plan = _named_plan()
        mock_api.retrieve_objects.return_value = [plan]
        mock_api.retrieve_object.side_effect = RuntimeError("database is locked")
        execution = executing.CampaignExecution(
            obj_id=planning.ID(prefix="EX", numeric=2),
            campaign_plan_id=plan.obj_id,
            entries=[
                executing.ExecutionEntry(entity_id=planning.ID(prefix="C", numeric=10), entity_type="Character"),
            ],
        )

        widget = CampaignExecutionEdit(execution)
        assert widget.entry_widgets[0].entity_name_label.text() == UNKNOWN_NAME_TEXT

    @patch("campaign_master.gui.widgets.executing.content_api")
    def test_extraction_uses_names(self, mock_api, qapp, execution):
        mock_api.retrieve_objects.return_value = []
        from campaign_master.gui.widgets.executing import CampaignExecutionEdit

        widget = CampaignExecutionEdit(execution)
        widget._apply_entity_names({str(planning.ID(prefix="C", numeric=1)): "Grukk"})

        mock_response = MagicMock()
        mock_response.text = "Notes"
        mock_service = MagicMock()
        mock_service.is_enabled.return_value = True
        mock_service.get_current_provider.return_value = MagicMock()
        mock_service.complete.return_value = mock_response

        with patch(
            "campaign_master.gui.widgets.executing.AICompletionService.instance",
            return_value=mock_service,
        ), patch("campaign_master.gui.widgets.executing.build_entity_extraction_prompt") as mock_build:
            widget._auto_extract_entity_notes()

        names = [call.kwargs["entity_name"] for call in mock_build.call_args_list]
        assert names == ["Grukk", str(planning.ID(prefix="L", numeric=2))]
