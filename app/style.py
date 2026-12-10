"""Application-wide visual theme for PDFForge (Qt Style Sheets)."""

APP_STYLESHEET = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    color: #1f2933;
}

QMainWindow {
    background: #e8eef4;
}

QWidget#centralRoot {
    background: #e8eef4;
}

QWidget#sideRail {
    background: #1a2744;
    border-radius: 14px;
}

QLabel#brandTitle {
    color: #ffffff;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 0.5px;
}

QLabel#brandSubtitle {
    color: #9db0d0;
    font-size: 12px;
}

QListWidget#navList {
    background: transparent;
    border: none;
    outline: none;
    padding: 4px 8px 12px 8px;
    color: #d7e0f0;
}

QListWidget#navList::item {
    margin: 4px 0;
    padding: 12px 14px;
    border-radius: 10px;
    color: #c5d0e6;
}

QListWidget#navList::item:hover {
    background: rgba(255, 255, 255, 0.08);
    color: #ffffff;
}

QListWidget#navList::item:selected {
    background: #2f9e8a;
    color: #ffffff;
    font-weight: 600;
}

QFrame#contentPanel {
    background: #ffffff;
    border: 1px solid #d5dde8;
    border-radius: 14px;
}

QLabel#pageTitle {
    font-size: 22px;
    font-weight: 700;
    color: #152238;
}

QLabel#pageHint {
    color: #6b7c93;
    font-size: 12px;
    padding-bottom: 4px;
}

QLabel#fieldLabel {
    color: #3d4f66;
    font-weight: 600;
}

QLineEdit, QComboBox {
    background: #f7f9fc;
    border: 1px solid #cfd8e6;
    border-radius: 8px;
    padding: 8px 10px;
    min-height: 20px;
    selection-background-color: #d7e3f4;
    selection-color: #1f2933;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #5b7ea6;
    background: #ffffff;
}

QComboBox#formCombo {
    min-height: 22px;
    padding: 8px 36px 8px 12px;
    background: #f7f9fc;
    border: 1px solid #cfd8e6;
    border-radius: 10px;
    color: #1f2933;
    font-weight: 600;
}

QComboBox#formCombo:hover {
    border: 1px solid #9bb0c9;
    background: #ffffff;
}

QComboBox#formCombo:on {
    border: 1px solid #5b7ea6;
    background: #ffffff;
}

QComboBox#formCombo::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 32px;
    border: none;
    border-left: 1px solid #d5dde8;
    background: #eef3f8;
    border-top-right-radius: 10px;
    border-bottom-right-radius: 10px;
}

QComboBox#formCombo::down-arrow {
    width: 0;
    height: 0;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #4a607a;
    margin-right: 10px;
}

QComboBox#formCombo QAbstractItemView {
    background: #ffffff;
    border: 1px solid #cfd8e6;
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: #e7f5f1;
    selection-color: #1b6b5a;
}

QComboBox::drop-down {
    border: none;
    width: 28px;
}

QComboBox QAbstractItemView {
    background: #ffffff;
    border: 1px solid #cfd8e6;
    selection-background-color: #e7f5f1;
    selection-color: #1b6b5a;
    outline: none;
}

QPushButton {
    background: #edf2f7;
    border: 1px solid #cfd8e6;
    border-radius: 8px;
    padding: 8px 14px;
    color: #243447;
    font-weight: 600;
}

QPushButton:hover {
    background: #e2eaf3;
}

QPushButton:pressed {
    background: #d5e0ec;
}

QPushButton:disabled {
    color: #9aa8b8;
    background: #f1f4f8;
}

QPushButton#primaryButton {
    background: #2f9e8a;
    border: 1px solid #278574;
    color: #ffffff;
    padding: 10px 18px;
    font-size: 14px;
}

QPushButton#primaryButton:hover {
    background: #278a78;
}

QPushButton#primaryButton:pressed {
    background: #217566;
}

QPushButton#primaryButton:disabled {
    background: #a7d5cb;
    border-color: #a7d5cb;
    color: #f4fffc;
}

QPushButton#secondaryButton {
    background: #ffffff;
    border: 1px solid #2f9e8a;
    color: #217566;
}

QPushButton#secondaryButton:hover {
    background: #eefaf7;
}

QLabel#statusLabel {
    background: #f4f7fb;
    border: 1px solid #dbe3ef;
    border-radius: 10px;
    padding: 12px 14px;
    color: #3d4f66;
    min-height: 24px;
}

QLabel#statusLabel[state="success"] {
    background: #e8f7f2;
    border: 1px solid #b7e2d6;
    color: #1b6b5a;
}

QLabel#statusLabel[state="error"] {
    background: #fdeeee;
    border: 1px solid #f0c4c4;
    color: #9b2c2c;
}

QLabel#statusLabel[state="busy"] {
    background: #eef3fa;
    border: 1px solid #c9d7ea;
    color: #355275;
}

QMessageBox {
    background: #ffffff;
}

QDialog#appTipDialog {
    background: #ffffff;
    border: 1px solid #d5dde8;
}

QDialog#appTipDialog QLabel#tipMessage {
    color: #3d4f66;
    font-size: 14px;
    background: #f7f9fc;
    border: 1px solid #e3eaf3;
    border-radius: 10px;
    padding: 14px 16px;
}

QDialog#appTipDialog QPushButton#primaryButton {
    min-height: 18px;
}

QDialog#taskDetailDialog {
    background: #ffffff;
}

QDialog#taskDetailDialog QScrollArea#detailScroll {
    background: transparent;
    border: none;
}

QDialog#taskDetailDialog QWidget#detailBody {
    background: transparent;
}

QDialog#taskDetailDialog QFrame#detailCard {
    background: #f7f9fc;
    border: 1px solid #e3eaf3;
    border-radius: 12px;
}

QDialog#taskDetailDialog QLabel#detailFieldLabel {
    color: #6b7c93;
    font-size: 12px;
    font-weight: 600;
    padding-top: 2px;
}

QDialog#taskDetailDialog QLabel#detailFieldValue {
    color: #152238;
    font-size: 13px;
    background: transparent;
}

QDialog#taskDetailDialog QFrame#detailPathPanel {
    background: #f4f7fb;
    border: 1px solid #e3eaf3;
    border-radius: 12px;
}

QDialog#taskDetailDialog QLabel#detailPathHeading {
    color: #4a607a;
    font-size: 12px;
    font-weight: 700;
}

QDialog#taskDetailDialog QLabel#detailPathValue {
    color: #355275;
    font-size: 12px;
    line-height: 1.35;
    background: transparent;
}

QDialog#taskDetailDialog QPushButton#primaryButton {
    min-height: 18px;
}

QFrame#runningTaskBar {
    background: #eefaf7;
    border: 1px solid #b7e2d6;
    border-radius: 10px;
}

QLabel#runningTaskSummary {
    color: #1b6b5a;
    font-weight: 600;
}

QTableWidget#taskTable {
    background: #ffffff;
    border: 1px solid #e3eaf3;
    border-radius: 12px;
    gridline-color: #eef2f7;
    outline: none;
    selection-background-color: #e7f5f1;
    selection-color: #152238;
    alternate-background-color: #f8fafc;
}

QTableWidget#taskTable::item {
    padding: 8px 10px;
    border: none;
}

QTableWidget#taskTable::item:selected {
    background: #e7f5f1;
    color: #152238;
}

QHeaderView#taskTableHeader::section {
    background: #f4f7fb;
    color: #4a607a;
    font-weight: 700;
    font-size: 12px;
    border: none;
    border-bottom: 1px solid #e3eaf3;
    border-right: 1px solid #eef2f7;
    padding: 10px 12px;
}

QHeaderView#taskTableHeader::section:last {
    border-right: none;
}

QPushButton#tableActionButton {
    background: #ffffff;
    border: 1px solid #2f9e8a;
    color: #217566;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#tableActionButton:hover {
    background: #eefaf7;
}

QPushButton#tableActionButton[danger="true"] {
    border: 1px solid #d98989;
    color: #9b2c2c;
}

QPushButton#tableActionButton[danger="true"]:hover {
    background: #fdeeee;
}

QPushButton#pagerButton {
    background: #f7f9fc;
    border: 1px solid #d5dde8;
    color: #3d4f66;
    border-radius: 8px;
    padding: 6px 14px;
    min-width: 72px;
}

QPushButton#pagerButton:hover {
    background: #eef3f8;
    border-color: #9bb0c9;
}

QPushButton#pagerButton:disabled {
    color: #9aa8b8;
    background: #f1f4f8;
    border-color: #e3eaf3;
}

QLabel#pageLabel {
    color: #4a607a;
    font-weight: 600;
    padding: 0 8px;
}
"""
