import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow
from app.style import APP_STYLESHEET
from app.paths import asset_path
from pdf.pymupdf_service import PyMuPdfService


def main() -> None:
    # Required on Windows when packaged / spawn multiprocessing children.
    import multiprocessing

    multiprocessing.freeze_support()

    app = QApplication(sys.argv)
    app.setApplicationName("PDFForge")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    icon_path = asset_path("assets", "app.ico")
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    pdf_service = PyMuPdfService()
    window = MainWindow(pdf_service=pdf_service)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
