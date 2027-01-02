"""
Main window for the Campaign Master GUI application.

Provides navigation, menu system, and manages the overall application structure.
"""

import sys
from pathlib import Path
from typing import cast

from PySide6 import QtCore, QtGui, QtWidgets

from campaign_master.ai import AICompletionService
from campaign_master.content import api as content_api
from campaign_master.content import executing, planning
from campaign_master.gui.dialogs import AgentSettingsDialog, CompletedStorypointsDialog
from campaign_master.gui.plan_storage import dump_plan, load_plan, save_plan
from campaign_master.gui.widgets.executing import CampaignExecutionEdit
from campaign_master.gui.widgets.planning import CampaignPlanEdit
from campaign_master.util import get_basic_logger

logger = get_basic_logger(__name__)


class CampaignMasterWindow(QtWidgets.QMainWindow):
    """Main application window with menu bar and navigation."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Campaign Master")
        self.setGeometry(100, 100, 1024, 768)

        # Set window/taskbar icon
        if getattr(sys, "frozen", False):
            base_path = Path(sys._MEIPASS)
        else:
            base_path = Path(__file__).resolve().parent.parent
        icon_path = base_path / "assets" / "images" / "icons" / "book2.ico"
        if icon_path.exists():
            self.setWindowIcon(QtGui.QIcon(str(icon_path)))

        # Central widget - stacked widget for switching views
        self.central_widget = QtWidgets.QStackedWidget()
        self.setCentralWidget(self.central_widget)

        # Track current editor
        self.current_editor = None

        # Setup UI components
        self.setup_actions()
        self.setup_menu_bar()
        self.setup_welcome_screen()

    def setup_actions(self):
        """Create actions for the menu."""
        # New campaign action
        self.new_action = QtGui.QAction("&New Campaign", self)
        self.new_action.setShortcut("Ctrl+N")
        self.new_action.triggered.connect(self.new_campaign)

        # Load campaign from database action
        self.load_action = QtGui.QAction("&Load Campaign from Database", self)
        self.load_action.setShortcut("Ctrl+O")
        self.load_action.triggered.connect(self.load_campaign)

        # Import campaign from JSON action
        self.import_action = QtGui.QAction("&Import Campaign from JSON...", self)
        self.import_action.setShortcut("Ctrl+I")
        self.import_action.triggered.connect(self.import_campaign)

        # Save to database action
        self.save_action = QtGui.QAction("&Save to Database", self)
        self.save_action.setShortcut("Ctrl+S")
        self.save_action.triggered.connect(self.save_campaign)
        self.save_action.setEnabled(False)  # Disabled until campaign opened

        # Export to JSON action
        self.export_action = QtGui.QAction("&Export to JSON...", self)
        self.export_action.setShortcut("Ctrl+Shift+S")
        self.export_action.triggered.connect(self.export_campaign)
        self.export_action.setEnabled(False)  # Disabled until campaign opened

        # Plan actions
        self.completed_storypoints_action = QtGui.QAction("&Completed Story Points...", self)
        self.completed_storypoints_action.setShortcut("Ctrl+Shift+P")
        self.completed_storypoints_action.triggered.connect(self.show_completed_storypoints)
        self.completed_storypoints_action.setEnabled(False)  # Disabled until campaign opened

        # Exit action
        self.exit_action = QtGui.QAction("E&xit", self)
        self.exit_action.setShortcut("Ctrl+Q")
        self.exit_action.triggered.connect(self.close)

        # Agent actions
        self.configure_agents_action = QtGui.QAction("&Configure Agents...", self)
        self.configure_agents_action.setShortcut("Ctrl+Shift+A")
        self.configure_agents_action.triggered.connect(self.show_agent_settings)

        # Execution actions
        self.new_execution_action = QtGui.QAction("New E&xecution", self)
        self.new_execution_action.setShortcut("Ctrl+Shift+N")
        self.new_execution_action.triggered.connect(self.new_execution)

        self.load_execution_action = QtGui.QAction("Load Execution from &Database", self)
        self.load_execution_action.setShortcut("Ctrl+Shift+O")
        self.load_execution_action.triggered.connect(self.load_execution)

        self.enable_ai_action = QtGui.QAction("&Enable AI Completions", self)
        self.enable_ai_action.setCheckable(True)
        self.enable_ai_action.setChecked(True)
        self.enable_ai_action.triggered.connect(self.toggle_ai_completions)

    def setup_menu_bar(self):
        """Create menu bar with File, Edit, Help menus."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("&File")
        file_menu.addAction(self.new_action)
        file_menu.addAction(self.load_action)
        file_menu.addAction(self.import_action)
        file_menu.addSeparator()
        file_menu.addAction(self.save_action)
        file_menu.addAction(self.export_action)

        file_menu.addSeparator()

        file_menu.addAction(self.exit_action)

        # Plan menu
        plan_menu = menubar.addMenu("&Plan")
        plan_menu.addAction(self.completed_storypoints_action)

        # Execution menu
        execution_menu = menubar.addMenu("E&xecution")
        execution_menu.addAction(self.new_execution_action)
        execution_menu.addAction(self.load_execution_action)

        # Edit menu
        edit_menu = menubar.addMenu("&Edit")
        # Future: Add edit operations

        # Agents menu
        agents_menu = menubar.addMenu("&Agents")
        agents_menu.addAction(self.configure_agents_action)
        agents_menu.addSeparator()

        # Default agent submenu (populated dynamically)
        self.default_agent_menu = agents_menu.addMenu("Set &Default Agent")
        self.update_default_agent_menu()

        agents_menu.addSeparator()
        agents_menu.addAction(self.enable_ai_action)

        # Help menu
        help_menu = menubar.addMenu("&Help")
        about_action = QtGui.QAction("&About", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def setup_welcome_screen(self):
        """Create welcome/landing screen."""
        welcome = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout()

        # Title
        title_label = QtWidgets.QLabel("Welcome to Campaign Master!")
        title_font = QtGui.QFont()
        title_font.setPointSize(24)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        layout.addSpacing(40)

        # Description
        desc_label = QtWidgets.QLabel(
            "A companion application for TTRPG game masters,\n"
            "supporting campaign planning and execution."
        )
        desc_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc_label)

        layout.addSpacing(40)

        # Buttons
        welcome_btn_style = """
            QPushButton {
                font-size: 16px;
                font-weight: 600;
            }
        """

        button_layout = QtWidgets.QHBoxLayout()
        button_layout.addStretch()

        new_btn = QtWidgets.QPushButton("Create New Campaign")
        new_btn.setMinimumWidth(200)
        new_btn.setMinimumHeight(40)
        new_btn.setStyleSheet(welcome_btn_style)
        new_btn.clicked.connect(self.new_campaign)
        button_layout.addWidget(new_btn)

        button_layout.addSpacing(20)

        load_btn = QtWidgets.QPushButton("Load from Database")
        load_btn.setMinimumWidth(200)
        load_btn.setMinimumHeight(40)
        load_btn.setStyleSheet(welcome_btn_style)
        load_btn.clicked.connect(self.load_campaign)
        button_layout.addWidget(load_btn)

        button_layout.addSpacing(20)

        import_btn = QtWidgets.QPushButton("Import from JSON")
        import_btn.setMinimumWidth(200)
        import_btn.setMinimumHeight(40)
        import_btn.setStyleSheet(welcome_btn_style)
        import_btn.clicked.connect(self.import_campaign)
        button_layout.addWidget(import_btn)

        button_layout.addStretch()
        layout.addLayout(button_layout)

        layout.addSpacing(20)

        # Keyboard shortcuts hint
        shortcuts_label = QtWidgets.QLabel(
            "Ctrl+N  New Campaign  |  Ctrl+O  Load from Database  |  " "Ctrl+I  Import from JSON"
        )
        shortcuts_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        shortcuts_label.setStyleSheet("color: #888888; font-size: 12px;")
        layout.addWidget(shortcuts_label)

        layout.addStretch()

        welcome.setLayout(layout)
        self.central_widget.addWidget(welcome)
        self.welcome_screen = welcome

    def _show_editor(self, editor: QtWidgets.QWidget, is_plan: bool):
        """Show an editor in place of the open one, which is thrown away: ask _may_discard_changes first."""
        previous = self.current_editor
        self.central_widget.addWidget(editor)
        self.central_widget.setCurrentWidget(editor)
        self.current_editor = editor
        if previous is not None:
            self.central_widget.removeWidget(previous)
            previous.deleteLater()

        self.save_action.setEnabled(True)
        # Only plans can be exported (and imported again) and have story points
        self.export_action.setEnabled(is_plan)
        self.completed_storypoints_action.setEnabled(is_plan)

    def _may_discard_changes(self) -> bool:
        """Whether the open editor may be closed: it has no unsaved changes, or the user saved or gave them up."""
        if self.current_editor is None or not self.current_editor.has_unsaved_changes():
            return True
        reply = QtWidgets.QMessageBox.question(
            self,
            "Unsaved Changes",
            "What is open has changes that are not saved. Save them first?",
            QtWidgets.QMessageBox.StandardButton.Save
            | QtWidgets.QMessageBox.StandardButton.Discard
            | QtWidgets.QMessageBox.StandardButton.Cancel,
            QtWidgets.QMessageBox.StandardButton.Save,
        )
        if reply == QtWidgets.QMessageBox.StandardButton.Save:
            return self.save_campaign()
        return reply == QtWidgets.QMessageBox.StandardButton.Discard

    def closeEvent(self, event: QtGui.QCloseEvent):
        """Ask about unsaved changes before the window closes."""
        if self._may_discard_changes():
            event.accept()
        else:
            event.ignore()

    def new_campaign(self):
        """Create new campaign plan."""
        if self._may_discard_changes():
            self._show_editor(CampaignPlanEdit(), is_plan=True)

    def import_campaign(self):
        """Import campaign from JSON file, as a new campaign that is not saved yet."""
        if not self._may_discard_changes():
            return
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Import Campaign", "", "JSON Files (*.json);;All Files (*)"
        )
        if not file_path:
            return

        try:
            # Exports are UTF-8; an editor may have added a byte order mark
            with open(file_path, "r", encoding="utf-8-sig") as f:
                campaign, dropped_links = load_plan(f.read())
            editor = CampaignPlanEdit(campaign)
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Error Importing Campaign",
                f"Failed to import campaign:\n{str(e)}",
            )
            return

        editor.mark_unsaved()
        self._show_editor(editor, is_plan=True)
        if dropped_links:
            QtWidgets.QMessageBox.information(
                self,
                "Links Left Out",
                f"Links left out: {dropped_links}.\n\n"
                "They lead to objects this file does not identify. Files exported by version 1.3.1 or earlier "
                "hold no IDs, so the links between their objects have to be set again.",
            )

    def load_campaign(self):
        """Load campaign from database."""
        # Asked before the list is read, so that it holds what is saved now
        if not self._may_discard_changes():
            return
        try:
            # Retrieve all campaigns from database
            campaigns = content_api.retrieve_objects(planning.CampaignPlan, proto_user_id=0)
            campaigns = cast(list[planning.CampaignPlan], campaigns)

            if not campaigns:
                QtWidgets.QMessageBox.information(
                    self,
                    "No Campaigns",
                    "No campaigns found in the database.\n\nCreate a new campaign or import one from a JSON file.",
                )
                return

            # Create dialog to select campaign
            dialog = QtWidgets.QDialog(self)
            dialog.setWindowTitle("Load Campaign from Database")
            dialog.setMinimumWidth(500)
            dialog.setMinimumHeight(400)

            layout = QtWidgets.QVBoxLayout()

            # Instructions
            label = QtWidgets.QLabel("Select a campaign to load:")
            layout.addWidget(label)

            # Campaign list
            list_widget = QtWidgets.QListWidget()
            for campaign in campaigns:
                item_text = f"{campaign.title or 'Untitled Campaign'} (ID: {campaign.obj_id})"
                if campaign.summary:
                    item_text += f"\n  {campaign.summary[:100]}{'...' if len(campaign.summary) > 100 else ''}"
                item = QtWidgets.QListWidgetItem(item_text)
                item.setData(QtCore.Qt.ItemDataRole.UserRole, campaign)
                list_widget.addItem(item)

            list_widget.setCurrentRow(0)
            layout.addWidget(list_widget)

            # Delete handler function
            def delete_selected_campaign():
                current_item = list_widget.currentItem()
                if not current_item:
                    return

                campaign = current_item.data(QtCore.Qt.ItemDataRole.UserRole)

                # Confirmation dialog
                reply = QtWidgets.QMessageBox.question(
                    dialog,
                    "Confirm Deletion",
                    f"Are you sure you want to delete '{campaign.title or 'Untitled Campaign'}'?\n\n"
                    "This action cannot be undone.",
                    QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                    QtWidgets.QMessageBox.StandardButton.No,
                )

                if reply == QtWidgets.QMessageBox.StandardButton.Yes:
                    try:
                        # Delete from database
                        content_api.delete_object(campaign.obj_id, proto_user_id=0)

                        # Remove from list
                        list_widget.takeItem(list_widget.row(current_item))

                        # Check if list is empty
                        if list_widget.count() == 0:
                            QtWidgets.QMessageBox.information(
                                dialog,
                                "No Campaigns",
                                "No campaigns found in the database.",
                            )
                            dialog.reject()

                    except Exception as e:
                        QtWidgets.QMessageBox.critical(
                            dialog,
                            "Delete Failed",
                            f"Failed to delete campaign: {str(e)}",
                        )

            # Update delete button state based on selection
            def update_delete_button():
                delete_button.setEnabled(list_widget.currentItem() is not None)

            # Buttons
            button_box = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel
            )
            delete_button = QtWidgets.QPushButton("Delete")
            button_box.addButton(delete_button, QtWidgets.QDialogButtonBox.ButtonRole.ActionRole)

            button_box.accepted.connect(dialog.accept)
            button_box.rejected.connect(dialog.reject)
            delete_button.clicked.connect(delete_selected_campaign)
            list_widget.itemSelectionChanged.connect(update_delete_button)

            layout.addWidget(button_box)

            dialog.setLayout(layout)

            # Show dialog and get result
            if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
                current_item = list_widget.currentItem()
                if current_item:
                    campaign = current_item.data(QtCore.Qt.ItemDataRole.UserRole)
                    self._show_editor(CampaignPlanEdit(campaign), is_plan=True)

        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Error Loading Campaign",
                f"Failed to load campaigns from database:\n{str(e)}",
            )

    def save_campaign(self) -> bool:
        """Save current campaign (or session) to database. Returns whether it was saved."""
        if self.current_editor is None:
            QtWidgets.QMessageBox.warning(self, "No Campaign", "No campaign is currently open.")
            return False

        # Route to execution save if current editor is an execution
        if isinstance(self.current_editor, CampaignExecutionEdit):
            return self.save_execution()

        try:
            created = save_plan(self.current_editor.export_content())
            self.current_editor.mark_saved()
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Error Saving Campaign",
                f"Failed to save campaign to database:\n{str(e)}",
            )
            return False

        QtWidgets.QMessageBox.information(
            self, "Save Successful", f"Campaign {'created in' if created else 'saved to'} database successfully."
        )
        return True

    def export_campaign(self):
        """Export current campaign to JSON file."""
        if not isinstance(self.current_editor, CampaignPlanEdit):
            QtWidgets.QMessageBox.warning(self, "No Campaign", "No campaign is currently open.")
            return

        file_path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export Campaign", "", "JSON Files (*.json)")

        if file_path:
            try:
                # Ensure .json extension. The file dialog asked only about the name as it was typed.
                if not file_path.lower().endswith(".json"):
                    file_path += ".json"
                    if Path(file_path).exists():
                        reply = QtWidgets.QMessageBox.question(
                            self, "Replace File", f"This file already exists. Replace it?\n{file_path}"
                        )
                        if reply != QtWidgets.QMessageBox.StandardButton.Yes:
                            return

                # Complete before the file is opened, so an error leaves an existing file as it is
                text = dump_plan(self.current_editor.export_content())
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(text)

                QtWidgets.QMessageBox.information(self, "Export Successful", f"Campaign exported to:\n{file_path}")

            except Exception as e:
                QtWidgets.QMessageBox.critical(
                    self,
                    "Error Exporting Campaign",
                    f"Failed to export campaign:\n{str(e)}",
                )

    def show_completed_storypoints(self):
        """Show the open plan's story points that a session linked to it marked Completed."""
        if not isinstance(self.current_editor, CampaignPlanEdit):
            QtWidgets.QMessageBox.information(
                self,
                "No Campaign",
                "Open a campaign plan to see its completed story points.",
            )
            return

        try:
            # The plan as it is in the editor, so names reflect unsaved edits.
            plan = self.current_editor.export_content()
            executions = content_api.retrieve_objects(executing.CampaignExecution, proto_user_id=0)
            executions = cast(list[executing.CampaignExecution], executions)
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Error Loading Sessions",
                f"Failed to load the sessions for this campaign:\n{str(e)}",
            )
            return

        dialog = CompletedStorypointsDialog(plan, executing.completed_storypoints(plan, executions), self)
        dialog.exec()

    def new_execution(self):
        """Create a new campaign execution."""
        if self._may_discard_changes():
            self._show_editor(CampaignExecutionEdit(), is_plan=False)

    def load_execution(self):
        """Load a campaign execution from database."""
        if not self._may_discard_changes():
            return
        try:
            executions = content_api.retrieve_objects(executing.CampaignExecution, proto_user_id=0)
            executions = cast(list[executing.CampaignExecution], executions)

            if not executions:
                QtWidgets.QMessageBox.information(
                    self,
                    "No Executions",
                    "No executions found in the database.\n\nCreate a new execution first.",
                )
                return

            dialog = QtWidgets.QDialog(self)
            dialog.setWindowTitle("Load Execution from Database")
            dialog.setMinimumWidth(500)
            dialog.setMinimumHeight(400)

            layout = QtWidgets.QVBoxLayout()
            label = QtWidgets.QLabel("Select an execution to load:")
            layout.addWidget(label)

            list_widget = QtWidgets.QListWidget()
            for ex in executions:
                item_text = f"{ex.title or 'Untitled Session'} (ID: {ex.obj_id})"
                if ex.session_date:
                    item_text += f" - {ex.session_date}"
                item = QtWidgets.QListWidgetItem(item_text)
                item.setData(QtCore.Qt.ItemDataRole.UserRole, ex)
                list_widget.addItem(item)

            list_widget.setCurrentRow(0)
            layout.addWidget(list_widget)

            button_box = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel
            )
            button_box.accepted.connect(dialog.accept)
            button_box.rejected.connect(dialog.reject)
            layout.addWidget(button_box)

            dialog.setLayout(layout)

            if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
                current_item = list_widget.currentItem()
                if current_item:
                    ex = current_item.data(QtCore.Qt.ItemDataRole.UserRole)
                    self._show_editor(CampaignExecutionEdit(ex), is_plan=False)

        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Error Loading Execution",
                f"Failed to load executions from database:\n{str(e)}",
            )

    def save_execution(self) -> bool:
        """Save the current execution to database. Returns whether it was saved."""
        if not isinstance(self.current_editor, CampaignExecutionEdit):
            return False

        try:
            execution = self.current_editor.export_content()

            if content_api.retrieve_object(execution.obj_id, proto_user_id=0) is not None:
                content_api.update_object(execution, proto_user_id=0)
                message = "Execution saved to database successfully."
            else:
                content_api.save_object(execution, proto_user_id=0)
                message = "Execution created in database successfully."
            self.current_editor.mark_saved()
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Error Saving Execution",
                f"Failed to save execution to database:\n{str(e)}",
            )
            return False

        QtWidgets.QMessageBox.information(self, "Save Successful", message)
        return True

    def show_about(self):
        """Show about dialog."""
        QtWidgets.QMessageBox.about(
            self,
            "About Campaign Master",
            "Campaign Master\n\n"
            "A companion application for TTRPG game masters.\n\n"
            "Supports campaign planning and execution in both\n"
            "GUI and web modes.",
        )

    def show_agent_settings(self):
        """Open the agent configuration dialog."""
        try:
            dialog = AgentSettingsDialog(self)
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Error Loading Agents", f"Failed to load the agents:\n{str(e)}")
            return
        dialog.exec()
        # Add and Remove take effect at once, so the agents may have changed even after Cancel
        AICompletionService.instance().load_default_agent()
        self.update_default_agent_menu()

    def toggle_ai_completions(self, enabled: bool):
        """Enable or disable AI completions."""
        AICompletionService.instance().set_enabled(enabled)

    def update_default_agent_menu(self):
        """Update the default agent submenu from database."""
        self.default_agent_menu.clear()

        try:
            agents = cast(
                list[planning.AgentConfig], content_api.retrieve_objects(planning.AgentConfig, proto_user_id=0)
            )

            if not any(agent.is_enabled for agent in agents):
                text = "(No agent is enabled)" if agents else "(No agents configured)"
                no_agents_action = QtGui.QAction(text, self)
                no_agents_action.setEnabled(False)
                self.default_agent_menu.addAction(no_agents_action)
                return

            action_group = QtGui.QActionGroup(self)
            action_group.setExclusive(True)

            for agent in agents:
                if agent.is_enabled:
                    action = QtGui.QAction(agent.name or "(unnamed)", self)
                    action.setCheckable(True)
                    action.setChecked(agent.is_default)
                    action.setData(str(agent.obj_id))
                    action.triggered.connect(
                        lambda checked, agent_id=str(agent.obj_id): self.set_default_agent(agent_id)
                    )
                    action_group.addAction(action)
                    self.default_agent_menu.addAction(action)

        except Exception as e:
            logger.warning("Could not list the agents: %s", e)
            error_action = QtGui.QAction("(Agents could not be read)", self)
            error_action.setEnabled(False)
            self.default_agent_menu.addAction(error_action)

    def set_default_agent(self, agent_id: str):
        """Set a specific agent as the default."""
        service = AICompletionService.instance()
        if not service.set_default_agent_by_id(agent_id):
            QtWidgets.QMessageBox.warning(
                self, "Default Agent", "This agent could not be used. It may have been removed or disabled."
            )
            self.update_default_agent_menu()
            return

        # Update is_default flags in database
        try:
            agents = content_api.retrieve_objects(planning.AgentConfig, proto_user_id=0)
            for agent in agents:
                agent = cast(planning.AgentConfig, agent)
                should_be_default = str(agent.obj_id) == agent_id
                if agent.is_default != should_be_default:
                    agent.is_default = should_be_default
                    content_api.update_object(agent, proto_user_id=0)
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Default Agent",
                f"The agent is used until you close the app, but could not be stored as the default:\n{str(e)}",
            )
