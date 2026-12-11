import sys
import backend
from pathlib import Path
from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class SquadUpdateWorker(QObject):
    status = pyqtSignal(str)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(
        self,
        game_version: str,
        data_file: Path,
        output_dir: Path | None,
    ) -> None:
        super().__init__()
        self.game_version = game_version
        self.data_file = data_file
        self.output_dir = output_dir

    @pyqtSlot()
    def run(self) -> None:
        try:
            output_path = backend.update_squads(
                game_version=self.game_version,
                data_file=self.data_file,
                output_dir=self.output_dir,
                on_status=self.status.emit,
            )
            self.finished.emit(str(output_path))
        except Exception as exc:
            self.error.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._thread: QThread | None = None
        self._worker: SquadUpdateWorker | None = None

        self.setWindowTitle("FC Squad Updater")
        self.resize(480, 220)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # 1. Game version selection
        layout.addWidget(QLabel("Game version:"))
        self.version_combo = QComboBox()
        self.version_combo.addItems(["FC 27"])
        self.version_combo.setCurrentText("FC 27")
        layout.addWidget(self.version_combo)

        # 2. DATA file selection
        layout.addWidget(QLabel("Select the DATA file:"))
        self.data_file_input = QLineEdit()
        self.data_file_input.setPlaceholderText("No file selected...")
        self.data_file_input.setReadOnly(True)
        self.browse_file_btn = QPushButton("Select File...")
        self.browse_file_btn.clicked.connect(self.open_file_dialog)

        file_row = QHBoxLayout()
        file_row.addWidget(self.data_file_input, stretch=1)
        file_row.addWidget(self.browse_file_btn)
        layout.addLayout(file_row)

        # 3. Optional output folder selection
        layout.addWidget(QLabel("Output folder (optional):"))
        self.output_dir_input = QLineEdit()
        self.output_dir_input.setPlaceholderText(
            "Same folder as DATA (backs up original to orig-DATA)"
        )
        self.output_dir_input.setReadOnly(True)
        self.browse_dir_btn = QPushButton("Select Folder...")
        self.browse_dir_btn.clicked.connect(self.open_directory_dialog)

        dir_row = QHBoxLayout()
        dir_row.addWidget(self.output_dir_input, stretch=1)
        dir_row.addWidget(self.browse_dir_btn)
        layout.addLayout(dir_row)

        # Align both browse buttons to the same width so the text fields line up
        btn_width = max(
            self.browse_file_btn.sizeHint().width(),
            self.browse_dir_btn.sizeHint().width(),
        )
        self.browse_file_btn.setFixedWidth(btn_width)
        self.browse_dir_btn.setFixedWidth(btn_width)

        # 4. Run button and status output
        self.generate_btn = QPushButton("Update Squad File")
        self.generate_btn.clicked.connect(self.start_update)
        self.status_label = QLabel("Waiting for the DATA file...")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.generate_btn)
        layout.addWidget(self.status_label)

    @pyqtSlot()
    def start_update(self) -> None:
        if self._thread is not None:
            return

        data_text = self.data_file_input.text().strip()
        if not data_text:
            self.status_label.setText("Error: Please select a DATA file first.")
            return

        output_text = self.output_dir_input.text().strip()
        output_dir = Path(output_text) if output_text else None

        self._set_controls_enabled(False)
        self.status_label.setText("Starting...")

        self._thread = QThread()
        self._worker = SquadUpdateWorker(
            game_version=self.version_combo.currentText(),
            data_file=Path(data_text),
            output_dir=output_dir,
        )
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.status.connect(self.status_label.setText)
        self._worker.finished.connect(self._on_success)
        self._worker.error.connect(self._on_error)

        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.error.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._on_thread_finished)

        self._thread.start()

    def _set_controls_enabled(self, enabled: bool) -> None:
        self.generate_btn.setEnabled(enabled)
        self.version_combo.setEnabled(enabled)
        self.browse_file_btn.setEnabled(enabled)
        self.browse_dir_btn.setEnabled(enabled)

    @pyqtSlot(str)
    def _on_success(self, output_path: str) -> None:
        self.status_label.setText(f"Done. Saved to {output_path}")

    @pyqtSlot(str)
    def _on_error(self, message: str) -> None:
        self.status_label.setText(f"Error: {message}")

    @pyqtSlot()
    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None
        self._set_controls_enabled(True)

    @pyqtSlot()
    def open_directory_dialog(self) -> None:
        directory_name = QFileDialog.getExistingDirectory(
            self, "Select Output Folder", ""
        )
        if directory_name:
            self.output_dir_input.setText(directory_name)

    @pyqtSlot()
    def open_file_dialog(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Select DATA File", "", "All Files (*)"
        )
        if file_name:
            self.data_file_input.setText(file_name)


def main() -> None:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()