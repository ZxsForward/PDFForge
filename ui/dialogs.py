from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class AppTipDialog(QDialog):
    """App-styled tip dialog used instead of stock QMessageBox."""

    def __init__(
        self,
        parent: QWidget | None,
        *,
        title: str,
        message: str,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("appTipDialog")
        self.setWindowTitle(title if title else "提示")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(360)

        # Match main window / application icon (title-bar top-left on Windows).
        app = QApplication.instance()
        if parent is not None and not parent.windowIcon().isNull():
            self.setWindowIcon(parent.windowIcon())
        elif app is not None and not app.windowIcon().isNull():
            self.setWindowIcon(app.windowIcon())
        else:
            self.setWindowIcon(QIcon())

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(16)

        message_label = QLabel(message)
        message_label.setObjectName("tipMessage")
        message_label.setWordWrap(True)

        ok_button = QPushButton("知道了")
        ok_button.setObjectName("primaryButton")
        ok_button.setDefault(True)
        ok_button.setMinimumWidth(96)
        ok_button.clicked.connect(self.accept)

        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(ok_button)

        root.addWidget(message_label)
        root.addLayout(actions)


def show_tip(parent: QWidget | None, message: str, title: str = "提示") -> None:
    dialog = AppTipDialog(parent, title=title, message=message)
    dialog.exec()


class AppConfirmDialog(QDialog):
    """App-styled yes/no dialog used instead of stock QMessageBox."""

    def __init__(
        self,
        parent: QWidget | None,
        *,
        title: str,
        message: str,
        yes_text: str = "确定",
        no_text: str = "取消",
    ) -> None:
        super().__init__(parent)
        self.setObjectName("appTipDialog")
        self.setWindowTitle(title if title else "提示")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(360)

        app = QApplication.instance()
        if parent is not None and not parent.windowIcon().isNull():
            self.setWindowIcon(parent.windowIcon())
        elif app is not None and not app.windowIcon().isNull():
            self.setWindowIcon(app.windowIcon())
        else:
            self.setWindowIcon(QIcon())

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(16)

        message_label = QLabel(message)
        message_label.setObjectName("tipMessage")
        message_label.setWordWrap(True)

        yes_button = QPushButton(yes_text)
        yes_button.setObjectName("primaryButton")
        yes_button.setDefault(True)
        yes_button.setMinimumWidth(96)
        yes_button.clicked.connect(self.accept)

        no_button = QPushButton(no_text)
        no_button.setObjectName("secondaryButton")
        no_button.setMinimumWidth(96)
        no_button.clicked.connect(self.reject)

        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(no_button)
        actions.addWidget(yes_button)

        root.addWidget(message_label)
        root.addLayout(actions)


def ask_confirm(
    parent: QWidget | None,
    message: str,
    title: str = "提示",
    *,
    yes_text: str = "确定",
    no_text: str = "取消",
) -> bool:
    dialog = AppConfirmDialog(
        parent,
        title=title,
        message=message,
        yes_text=yes_text,
        no_text=no_text,
    )
    return dialog.exec() == QDialog.DialogCode.Accepted
