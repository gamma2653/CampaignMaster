"""
AI-enabled text input widgets with inline ghost text completion support.

Provides AILineEdit and AITextEdit widgets that automatically show AI-powered
ghost text completion 600ms after the user stops typing. Press Enter to accept,
Escape or any other key to dismiss.
"""

from typing import Any

from PySide6 import QtCore, QtGui, QtWidgets

from campaign_master.ai import AICompletionService, CompletionResponse
from campaign_master.ai.service import StreamingCompletionWorker
from campaign_master.util import get_basic_logger

logger = get_basic_logger(__name__)

STREAM_ERROR_MARK = "[Error: "
"""How the providers report an error in the middle of a stream: as text, which must not be offered to the user."""


def _abandon(worker: StreamingCompletionWorker, chunk_slot, finished_slot) -> None:
    """Cancel a request and stop listening to it: it ends only with its next chunk."""
    worker.cancel()
    for signal_name, slot in (("chunk_received", chunk_slot), ("finished", finished_slot)):
        try:
            getattr(worker, signal_name).disconnect(slot)
        except (RuntimeError, TypeError):
            pass  # The worker has already ended and been deleted


class AILineEdit(QtWidgets.QLineEdit):
    """
    QLineEdit with inline AI ghost text completion.

    After 600ms of inactivity, an AI completion appears as faint ghost text
    after the cursor. Press Enter to accept, Escape or any other key to dismiss.
    """

    completionRequested = QtCore.Signal()
    completionReceived = QtCore.Signal(str)

    def __init__(
        self,
        text: str = "",
        field_name: str = "",
        entity_type: str = "",
        entity_context_func=None,
        placeholder: str = "",
        parent=None,
    ):
        """
        Initialize the AI-enabled line edit.

        Args:
            text: Initial text content
            field_name: Name of the field (for AI context)
            entity_type: Type of entity being edited (for AI context)
            entity_context_func: Callable that returns entity data dict
            placeholder: Placeholder text shown when field is empty
            parent: Parent widget
        """
        super().__init__(text, parent)
        self.field_name = field_name
        self.entity_type = entity_type
        self._entity_context_func = entity_context_func
        self._loading = False
        self._active_worker: StreamingCompletionWorker | None = None

        self._ghost_text: str = ""
        self._ghost_full_text: str = ""
        self._modifying_ghost: bool = False

        self._debounce_timer = QtCore.QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(600)
        self._debounce_timer.timeout.connect(self.trigger_completion)

        self.textChanged.connect(self._on_text_changed)

        if placeholder:
            self.setPlaceholderText(placeholder)

    def keyPressEvent(self, event: QtGui.QKeyEvent):
        """Handle ghost text acceptance/dismissal and normal key input."""
        if self._ghost_text:
            # Accepted or dismissed, the rest of the completion is not wanted any more
            self._cancel_request()
            if event.key() in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter, QtCore.Qt.Key.Key_Tab):
                self._accept_ghost()
                return
            elif event.key() == QtCore.Qt.Key.Key_Escape:
                self._clear_ghost()
                return
            else:
                self._clear_ghost()
        super().keyPressEvent(event)

    def focusOutEvent(self, event: QtGui.QFocusEvent):
        """Clear ghost text and stop debounce timer when focus is lost."""
        self._clear_ghost()
        self._cancel_request()
        super().focusOutEvent(event)

    def _cancel_request(self):
        """Stop the debounce timer and any request in progress; what it still sends is ignored."""
        self._debounce_timer.stop()
        if self._active_worker is not None:
            _abandon(self._active_worker, self._on_chunk_received, self._on_completion_received)
            self._active_worker = None
        if self._loading:
            self._loading = False
            self.setCursor(QtCore.Qt.CursorShape.IBeamCursor)

    def _cursor_at_end(self) -> bool:
        """Whether the user is typing at the end, the only place a completion fits."""
        return self.cursorPosition() == len(self.text()) and not self.hasSelectedText()

    def _on_text_changed(self):
        """Restart debounce timer on text change; clear any existing ghost."""
        if self._modifying_ghost or not self.hasFocus():
            return
        self._cancel_request()
        self._ghost_text = ""
        self._ghost_full_text = ""
        self.update()
        if len(self.text()) >= 3:
            self._debounce_timer.start()

    def trigger_completion(self):
        """Request AI completion for current text."""
        logger.debug("Requesting AI completion for field '%s'", self.field_name)
        service = AICompletionService.instance()

        if not service.is_enabled():
            return

        if self._loading or not self._cursor_at_end():
            return

        self._loading = True
        self.setCursor(QtCore.Qt.CursorShape.WaitCursor)

        entity_ctx = {}
        if self._entity_context_func:
            try:
                entity_ctx = self._entity_context_func()
            except Exception:
                logger.exception("Error obtaining entity context")

        context: dict[str, Any] = {
            "campaign": entity_ctx.get("campaign", {}),
            "entity": {
                "obj_id": entity_ctx.get("obj_id", {}),
                "field": self.field_name,
                "current_value": self.text(),
            },
        }

        self.completionRequested.emit()

        logger.debug("Sending completion request to AI service")
        self._active_worker = service.complete_async_streaming(
            prompt=self.text(),
            context=context,
            chunk_callback=self._on_chunk_received,
            finished_callback=self._on_completion_received,
        )

    def _on_chunk_received(self, accumulated_text: str):
        """Update ghost text incrementally at word boundaries."""
        if self._active_worker is None or not self.hasFocus():
            return
        if STREAM_ERROR_MARK in accumulated_text:
            logger.warning("Completion error: %s", accumulated_text)
            self._cancel_request()
            self._clear_ghost()
            return
        # Reset wait cursor on first arriving chunk
        if self._loading:
            self._loading = False
            self.setCursor(QtCore.Qt.CursorShape.IBeamCursor)
        self._show_ghost(accumulated_text)

    def _on_completion_received(self, response: CompletionResponse | None):
        """Handle completion response from AI service."""
        logger.debug("AI completion response received")
        if self._active_worker is None:
            return  # The end of a request that was cancelled
        self._active_worker = None
        # Always reset loading state (may already be reset by first chunk)
        if self._loading:
            self._loading = False
            self.setCursor(QtCore.Qt.CursorShape.IBeamCursor)

        if not self.hasFocus():
            return

        if not response or response.finish_reason in ("error", "cancelled"):
            if response and response.finish_reason == "error" and response.error_message:
                logger.warning("Completion error: %s", response.error_message)
            return

        # Streaming already populated ghost text; emit signal with full text
        if response.text.strip():
            self.completionReceived.emit(response.text)

    def _show_ghost(self, text: str):
        """Display ghost text suffix after the text, unless the user has moved the cursor away from its end."""
        if not self._cursor_at_end():
            self._clear_ghost()
            return
        current = self.text()
        if text.startswith(current):
            ghost_suffix = text[len(current) :]
        else:
            ghost_suffix = (" " + text) if current else text
        self._ghost_full_text = text
        self._ghost_text = ghost_suffix
        self.update()

    def _clear_ghost(self):
        """Remove ghost text without affecting real content."""
        self._ghost_text = ""
        self._ghost_full_text = ""
        self.update()

    def _accept_ghost(self):
        """Accept the ghost text and commit it as real content."""
        if not self._ghost_full_text:
            return
        current = self.text()
        full = self._ghost_full_text
        new_text = full if full.startswith(current) else (current + " " + full).strip()
        self._modifying_ghost = True
        try:
            self.setText(new_text.strip())
            self.setCursorPosition(len(self.text()))
        finally:
            self._modifying_ghost = False
        self._clear_ghost()

    def paintEvent(self, event: QtGui.QPaintEvent):
        """Paint the widget, then overlay ghost text after the real content."""
        super().paintEvent(event)
        if not self._ghost_text:
            return
        if self.cursorPosition() != len(self.text()):
            return
        painter = QtGui.QPainter(self)
        painter.setFont(self.font())
        color = self.palette().color(QtGui.QPalette.ColorRole.Text)
        color.setAlphaF(0.40)
        painter.setPen(color)
        rect = self.cursorRect()
        fm = QtGui.QFontMetrics(self.font())
        cr = self.contentsRect()
        text_y = cr.top() + (cr.height() - fm.height()) // 2 + fm.ascent()
        painter.drawText(QtCore.QPoint(rect.x(), text_y), self._ghost_text)
        painter.end()


class AITextEdit(QtWidgets.QTextEdit):
    """
    QTextEdit with inline AI ghost text completion.

    After 600ms of inactivity, an AI completion appears as faint ghost text
    inserted at the end of the document. Press Enter to accept, Escape or any
    other key to dismiss. toPlainText() always returns text without the ghost
    suffix so callers always receive clean content.

    This widget is sized larger than standard text edits for multi-line content.
    """

    completionRequested = QtCore.Signal()
    completionReceived = QtCore.Signal(str)

    def __init__(
        self,
        text: str = "",
        field_name: str = "",
        entity_type: str = "",
        entity_context_func=None,
        placeholder: str = "",
        parent=None,
    ):
        """
        Initialize the AI-enabled text edit.

        Args:
            text: Initial text content
            field_name: Name of the field (for AI context)
            entity_type: Type of entity being edited (for AI context)
            entity_context_func: Callable that returns entity data dict
            placeholder: Placeholder text shown when field is empty
            parent: Parent widget
        """
        super().__init__(parent)
        self.field_name = field_name
        self.entity_type = entity_type
        self._entity_context_func = entity_context_func
        self._loading = False
        self._active_worker: StreamingCompletionWorker | None = None

        self._ghost_text: str = ""
        self._ghost_start_pos: int = -1
        self._ghost_length: int = 0  # In document positions, which differ from len() for emoji
        self._ghost_inserted: str = ""  # The ghost as the document returns it when selected
        self._modifying_ghost: bool = False

        # Not through the constructor, which reads its text as HTML: line breaks and anything like a tag are lost
        self.setPlainText(text)

        self._debounce_timer = QtCore.QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(600)
        self._debounce_timer.timeout.connect(self.trigger_completion)

        self.textChanged.connect(self._on_text_changed)

        # Ensure text areas start at a usable height and can grow
        self.setMinimumHeight(80)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        if placeholder:
            self.setPlaceholderText(placeholder)

    def toPlainText(self) -> str:
        """Return plain text content, stripping any ghost suffix."""
        full = super().toPlainText()
        if self._ghost_text and full.endswith(self._ghost_text):
            return full[: -len(self._ghost_text)]
        return full

    def keyPressEvent(self, event: QtGui.QKeyEvent):
        """Handle ghost text acceptance/dismissal and normal key input."""
        if self._ghost_text:
            # Accepted or dismissed, the rest of the completion is not wanted any more
            self._cancel_request()
            if event.key() in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter):
                self._accept_ghost()
                return
            elif event.key() == QtCore.Qt.Key.Key_Escape:
                self._clear_ghost()
                return
            else:
                self._clear_ghost()
        super().keyPressEvent(event)

    def focusOutEvent(self, event: QtGui.QFocusEvent):
        """Clear ghost text and stop debounce timer when focus is lost."""
        self._clear_ghost()
        self._cancel_request()
        super().focusOutEvent(event)

    def _cancel_request(self):
        """Stop the debounce timer and any request in progress; what it still sends is ignored."""
        self._debounce_timer.stop()
        if self._active_worker is not None:
            _abandon(self._active_worker, self._on_chunk_received, self._on_completion_received)
            self._active_worker = None
        if self._loading:
            self._loading = False
            self.viewport().setCursor(QtCore.Qt.CursorShape.IBeamCursor)

    def _cursor_at_end(self) -> bool:
        """Whether the user is typing at the end, the only place a completion fits. Ask while no ghost is shown."""
        cursor = self.textCursor()
        return cursor.atEnd() and not cursor.hasSelection()

    def _on_text_changed(self):
        """Restart debounce timer on text change; clear any existing ghost."""
        if self._modifying_ghost or not self.hasFocus():
            return
        self._cancel_request()
        if self._ghost_text:
            self._clear_ghost()
        if len(super().toPlainText()) >= 3:
            self._debounce_timer.start()

    def trigger_completion(self):
        """Request AI completion for current text."""
        service = AICompletionService.instance()

        if not service.is_enabled():
            return

        if self._loading or not self._cursor_at_end():
            return

        self._loading = True
        self.viewport().setCursor(QtCore.Qt.CursorShape.WaitCursor)

        entity_ctx = {}
        if self._entity_context_func:
            try:
                entity_ctx = self._entity_context_func()
            except Exception:
                logger.exception("Error obtaining entity context")

        context: dict[str, Any] = {
            "campaign": entity_ctx.get("campaign", {}),
            "entity": {
                "obj_id": entity_ctx.get("obj_id", {}),
                "field": self.field_name,
                "current_value": self.toPlainText(),
            },
        }

        self.completionRequested.emit()

        logger.debug("Sending completion request to AI service")
        self._active_worker = service.complete_async_streaming(
            prompt=self.toPlainText(),
            context=context,
            chunk_callback=self._on_chunk_received,
            finished_callback=self._on_completion_received,
        )

    def _on_chunk_received(self, accumulated_text: str):
        """Update ghost text incrementally at word boundaries."""
        if self._active_worker is None or not self.hasFocus():
            return
        if STREAM_ERROR_MARK in accumulated_text:
            logger.warning("Completion error: %s", accumulated_text)
            self._cancel_request()
            self._clear_ghost()
            return
        # Reset wait cursor on first arriving chunk
        if self._loading:
            self._loading = False
            self.viewport().setCursor(QtCore.Qt.CursorShape.IBeamCursor)
        self._show_ghost(accumulated_text)

    def _on_completion_received(self, response: CompletionResponse | None):
        """Handle completion response from AI service."""
        logger.debug("AI completion response received")
        if self._active_worker is None:
            return  # The end of a request that was cancelled
        self._active_worker = None
        # Always reset loading state (may already be reset by first chunk)
        if self._loading:
            self._loading = False
            self.viewport().setCursor(QtCore.Qt.CursorShape.IBeamCursor)

        if not self.hasFocus():
            return

        if not response or response.finish_reason in ("error", "cancelled"):
            if response and response.finish_reason == "error" and response.error_message:
                logger.warning("Completion error: %s", response.error_message)
            return
        logger.debug("AI completion finished with reason: %s", response.finish_reason)

        # Streaming already populated ghost text; emit signal with full text
        if response.text.strip():
            self.completionReceived.emit(response.text)

    def _show_ghost(self, text: str):
        """Insert ghost text at the end in a dim color, unless the user has moved the cursor away from there."""
        if self._ghost_text:
            self._clear_ghost()
        if not self._cursor_at_end():
            return
        current = super().toPlainText()
        ghost_suffix = text[len(current) :] if text.startswith(current) else (" " + text if current else text)
        if not ghost_suffix:
            return
        self._modifying_ghost = True
        try:
            cursor = self.textCursor()
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
            self._ghost_start_pos = cursor.position()
            fmt = QtGui.QTextCharFormat()
            color = self.palette().color(QtGui.QPalette.ColorRole.Text)
            color.setAlphaF(0.40)
            fmt.setForeground(QtGui.QBrush(color))
            cursor.insertText(ghost_suffix, fmt)
            # As toPlainText() will return it: a no-break space comes back as a space, "\r\n" as "\n"
            self._ghost_text = super().toPlainText()[len(current) :]
            self._ghost_length = cursor.position() - self._ghost_start_pos
            cursor.setPosition(self._ghost_start_pos, QtGui.QTextCursor.MoveMode.KeepAnchor)
            self._ghost_inserted = cursor.selectedText()
            cursor.setPosition(self._ghost_start_pos)
            self.setTextCursor(cursor)
        finally:
            self._modifying_ghost = False

    def _clear_ghost(self):
        """
        Remove ghost text from the document without affecting real content.

        Text can arrive without a key press (dropped, pasted with the middle button, from an input method). It
        lands before the ghost, which then is at the end of the document, or after it. Nothing is removed when
        the ghost is in neither place.
        """
        if not self._ghost_text or self._ghost_start_pos < 0:
            self._ghost_text = ""
            self._ghost_start_pos = -1
            return
        self._modifying_ghost = True
        try:
            cursor = QtGui.QTextCursor(self.document())
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
            last_start = cursor.position() - self._ghost_length
            for start in (self._ghost_start_pos, last_start):
                if not 0 <= start <= last_start:
                    continue
                cursor.setPosition(start)
                cursor.setPosition(start + self._ghost_length, QtGui.QTextCursor.MoveMode.KeepAnchor)
                if cursor.selectedText() == self._ghost_inserted:
                    cursor.removeSelectedText()
                    break
        finally:
            self._ghost_text = ""
            self._ghost_start_pos = -1
            self._modifying_ghost = False

    def _accept_ghost(self):
        """Accept the ghost text by reformatting it with the default character format."""
        if not self._ghost_text or self._ghost_start_pos < 0:
            return
        self._modifying_ghost = True
        try:
            cursor = QtGui.QTextCursor(self.document())
            cursor.setPosition(self._ghost_start_pos)
            cursor.movePosition(
                QtGui.QTextCursor.MoveOperation.End,
                QtGui.QTextCursor.MoveMode.KeepAnchor,
            )
            ghost = self._ghost_text
            cursor.removeSelectedText()
            cursor.insertText(ghost, QtGui.QTextCharFormat())
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
            self.setTextCursor(cursor)
        finally:
            self._ghost_text = ""
            self._ghost_start_pos = -1
            self._modifying_ghost = False
