from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pyqtgraph.opengl as gl
import trimesh
from PySide6 import QtCore, QtGui, QtWidgets


ColorKey = Tuple[int, int, int, int]


@dataclass
class ColorRow:
    color: ColorKey
    line_edit: QtWidgets.QLineEdit


@dataclass
class BlockOptions:
    enabled: bool
    size: Tuple[float, float, float]
    space_step: float


class ColorMapPanel(QtWidgets.QScrollArea):
    """Panel with all colors found in a model and text controls near each color."""

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)

        self._root = QtWidgets.QWidget()
        self._layout = QtWidgets.QVBoxLayout(self._root)
        self._layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(6)
        self.setWidget(self._root)

        self.rows: List[ColorRow] = []

    def clear_rows(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.rows.clear()

    def set_colors(self, colors: List[ColorKey]) -> None:
        self.clear_rows()

        for color in colors:
            row_widget = QtWidgets.QWidget()
            row_layout = QtWidgets.QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(8)

            swatch = QtWidgets.QFrame()
            swatch.setFixedSize(30, 30)
            swatch.setFrameShape(QtWidgets.QFrame.Shape.Box)
            swatch.setStyleSheet(
                "background-color: rgba(%d, %d, %d, %d); border: 1px solid #5a5a5a;"
                % color
            )

            hex_label = QtWidgets.QLabel(
                f"#{color[0]:02X}{color[1]:02X}{color[2]:02X} / A:{color[3]}"
            )

            line_edit = QtWidgets.QLineEdit()
            line_edit.setPlaceholderText("Введите строку")

            row_layout.addWidget(swatch)
            row_layout.addWidget(hex_label)
            row_layout.addWidget(line_edit, 1)

            self._layout.addWidget(row_widget)
            self.rows.append(ColorRow(color=color, line_edit=line_edit))

    def get_mapping(self) -> Dict[ColorKey, str]:
        return {row.color: row.line_edit.text() for row in self.rows}


class ControlPanel(QtWidgets.QGroupBox):
    generator_requested = QtCore.Signal(dict)
    solve_requested = QtCore.Signal(dict)
    stop_requested = QtCore.Signal()
    block_options_changed = QtCore.Signal(dict)

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__("Управление", parent)

        self._layout = QtWidgets.QVBoxLayout(self)

        self.btn_generate = QtWidgets.QPushButton("Запустить генератор")
        self.btn_solve = QtWidgets.QPushButton("Запустить решение")
        self.btn_stop = QtWidgets.QPushButton("Остановить решение")

        self._layout.addWidget(self.btn_generate)
        self._layout.addWidget(self.btn_solve)
        self._layout.addWidget(self.btn_stop)

        block_group = QtWidgets.QGroupBox("Параллелепипед")
        block_layout = QtWidgets.QGridLayout(block_group)

        self.draw_block_checkbox = QtWidgets.QCheckBox("Отрисовывать блок")
        self.draw_block_checkbox.setChecked(True)

        self.size_x = QtWidgets.QDoubleSpinBox()
        self.size_y = QtWidgets.QDoubleSpinBox()
        self.size_z = QtWidgets.QDoubleSpinBox()
        self.space_step = QtWidgets.QDoubleSpinBox()

        for spin in (self.size_x, self.size_y, self.size_z):
            spin.setRange(0.001, 1e6)
            spin.setDecimals(3)
            spin.setSingleStep(0.1)
        self.space_step.setRange(0.0001, 1e6)
        self.space_step.setDecimals(4)
        self.space_step.setSingleStep(0.1)
        self.space_step.setValue(1.0)

        block_layout.addWidget(self.draw_block_checkbox, 0, 0, 1, 2)
        block_layout.addWidget(QtWidgets.QLabel("Размер X"), 1, 0)
        block_layout.addWidget(self.size_x, 1, 1)
        block_layout.addWidget(QtWidgets.QLabel("Размер Y"), 2, 0)
        block_layout.addWidget(self.size_y, 2, 1)
        block_layout.addWidget(QtWidgets.QLabel("Размер Z"), 3, 0)
        block_layout.addWidget(self.size_z, 3, 1)
        block_layout.addWidget(QtWidgets.QLabel("SpaceStep"), 4, 0)
        block_layout.addWidget(self.space_step, 4, 1)

        self._layout.addWidget(block_group)

        self.btn_generate.clicked.connect(self._on_generate)
        self.btn_solve.clicked.connect(self._on_solve)
        self.btn_stop.clicked.connect(self.stop_requested.emit)

        self.draw_block_checkbox.toggled.connect(self._emit_block_options)
        self.size_x.valueChanged.connect(self._emit_block_options)
        self.size_y.valueChanged.connect(self._emit_block_options)
        self.size_z.valueChanged.connect(self._emit_block_options)
        self.space_step.valueChanged.connect(self._emit_block_options)

        self.mapping_provider: Callable[[], Dict[ColorKey, str]] = lambda: {}

    def set_block_defaults(self, size_xyz: Tuple[float, float, float]) -> None:
        for spin, value in zip((self.size_x, self.size_y, self.size_z), size_xyz):
            with QtCore.QSignalBlocker(spin):
                spin.setValue(float(max(value, 0.001)))
        self._emit_block_options()

    def current_block_options(self) -> BlockOptions:
        return BlockOptions(
            enabled=self.draw_block_checkbox.isChecked(),
            size=(self.size_x.value(), self.size_y.value(), self.size_z.value()),
            space_step=self.space_step.value(),
        )

    def _emit_block_options(self) -> None:
        state = self.current_block_options()
        self.block_options_changed.emit(
            {"enabled": state.enabled, "size": state.size, "space_step": state.space_step}
        )

    def _on_generate(self) -> None:
        self.generator_requested.emit(self.mapping_provider())

    def _on_solve(self) -> None:
        self.solve_requested.emit(self.mapping_provider())


def build_box_segments(center: np.ndarray, size: np.ndarray) -> np.ndarray:
    hx, hy, hz = size / 2.0
    cx, cy, cz = center

    corners = np.array(
        [
            [cx - hx, cy - hy, cz - hz],
            [cx + hx, cy - hy, cz - hz],
            [cx + hx, cy + hy, cz - hz],
            [cx - hx, cy + hy, cz - hz],
            [cx - hx, cy - hy, cz + hz],
            [cx + hx, cy - hy, cz + hz],
            [cx + hx, cy + hy, cz + hz],
            [cx - hx, cy + hy, cz + hz],
        ],
        dtype=np.float32,
    )

    edges = [
        (0, 1), (1, 2), (2, 3), (3, 0),
        (4, 5), (5, 6), (6, 7), (7, 4),
        (0, 4), (1, 5), (2, 6), (3, 7),
    ]

    segments = []
    for a, b in edges:
        segments.extend([corners[a], corners[b]])
    return np.asarray(segments, dtype=np.float32)


class MeshViewer(QtWidgets.QWidget):
    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.view = gl.GLViewWidget()
        self.view.setCameraPosition(distance=5)
        self.view.opts["center"] = QtGui.QVector3D(0, 0, 0)

        self.axis = gl.GLAxisItem()
        self.axis.setSize(1.0, 1.0, 1.0)
        self.view.addItem(self.axis)

        grid = gl.GLGridItem()
        grid.setSize(5, 5)
        grid.setSpacing(1, 1)
        self.view.addItem(grid)

        layout.addWidget(self.view)
        self.mesh_item: Optional[gl.GLMeshItem] = None
        self.box_item: Optional[gl.GLLinePlotItem] = None

    def set_mesh(
        self,
        vertices: np.ndarray,
        faces: np.ndarray,
        face_colors: np.ndarray,
    ) -> None:
        if self.mesh_item:
            self.view.removeItem(self.mesh_item)

        self.mesh_item = gl.GLMeshItem(
            vertexes=vertices,
            faces=faces,
            faceColors=face_colors,
            drawEdges=True,
            smooth=False,
        )
        self.view.addItem(self.mesh_item)

    def set_box(self, center: np.ndarray, size_xyz: np.ndarray, visible: bool) -> None:
        if self.box_item:
            self.view.removeItem(self.box_item)
            self.box_item = None

        if not visible:
            return

        points = build_box_segments(center=center, size=size_xyz)
        self.box_item = gl.GLLinePlotItem(
            pos=points,
            color=(1.0, 0.2, 0.2, 1.0),
            width=2.0,
            mode="lines",
            antialias=True,
        )
        self.view.addItem(self.box_item)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Facet Color Tool")
        self.resize(1300, 800)

        self.current_center = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        self.current_size = np.array([1.0, 1.0, 1.0], dtype=np.float32)

        central = QtWidgets.QWidget()
        root_layout = QtWidgets.QHBoxLayout(central)
        self.setCentralWidget(central)

        self.viewer = MeshViewer()
        root_layout.addWidget(self.viewer, 3)

        right = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right)
        root_layout.addWidget(right, 2)

        self.btn_open = QtWidgets.QPushButton("Открыть файл")
        right_layout.addWidget(self.btn_open)

        self.colors_panel = ColorMapPanel()
        right_layout.addWidget(QtWidgets.QLabel("Цвета из файла:"))
        right_layout.addWidget(self.colors_panel, 1)

        self.control_panel = ControlPanel()
        right_layout.addWidget(self.control_panel)

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(180)
        right_layout.addWidget(QtWidgets.QLabel("Журнал событий:"))
        right_layout.addWidget(self.log)

        self.btn_open.clicked.connect(self.open_model)
        self.control_panel.mapping_provider = self.colors_panel.get_mapping

        self.control_panel.generator_requested.connect(self.on_generator_requested)
        self.control_panel.solve_requested.connect(self.on_solve_requested)
        self.control_panel.stop_requested.connect(self.on_stop_requested)
        self.control_panel.block_options_changed.connect(self.on_block_options_changed)

        self.control_panel.set_block_defaults((1.0, 1.0, 1.0))

    def append_log(self, text: str) -> None:
        self.log.appendPlainText(text)

    def on_generator_requested(self, mapping: Dict[ColorKey, str]) -> None:
        self.append_log(f"[generator] called with {len(mapping)} colors")

    def on_solve_requested(self, mapping: Dict[ColorKey, str]) -> None:
        self.append_log(f"[solve] called with {len(mapping)} colors")

    def on_stop_requested(self) -> None:
        self.append_log("[stop] called")

    def on_block_options_changed(self, payload: dict) -> None:
        size = np.array(payload["size"], dtype=np.float32)
        enabled = bool(payload["enabled"])
        space_step = float(payload["space_step"])
        self.current_size = size
        self.viewer.set_box(self.current_center, size, enabled)
        self.append_log(
            f"[block] enabled={enabled} size={tuple(float(v) for v in size)} space_step={space_step}"
        )

    def open_model(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Выберите модель",
            "",
            "3D files (*.obj *.wrl *.vrml *.ply *.stl);;All files (*.*)",
        )
        if not path:
            return

        try:
            vertices, faces, face_colors, unique_colors, bounds = load_facet_model(path)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Ошибка загрузки", str(exc))
            return

        self.viewer.set_mesh(vertices, faces, face_colors)
        self.colors_panel.set_colors(unique_colors)

        bounds_min, bounds_max = bounds
        self.current_center = (bounds_min + bounds_max) / 2.0
        default_size = np.maximum(bounds_max - bounds_min, np.array([0.001, 0.001, 0.001]))
        self.current_size = default_size.astype(np.float32)
        self.control_panel.set_block_defaults(tuple(float(v) for v in self.current_size))

        self.append_log(f"Loaded: {path}")


def _normalize_to_rgba(colors: np.ndarray, count: int) -> np.ndarray:
    if colors.size == 0:
        return np.tile(np.array([[200, 200, 200, 255]], dtype=np.uint8), (count, 1))

    if colors.shape[1] == 3:
        alpha = np.full((colors.shape[0], 1), 255, dtype=colors.dtype)
        colors = np.concatenate([colors, alpha], axis=1)

    if colors.dtype != np.uint8:
        if np.issubdtype(colors.dtype, np.floating):
            colors = np.clip(colors * 255.0, 0, 255).astype(np.uint8)
        else:
            colors = np.clip(colors, 0, 255).astype(np.uint8)

    if colors.shape[0] == 1 and count > 1:
        colors = np.tile(colors, (count, 1))

    return colors


def load_facet_model(
    path: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, List[ColorKey], tuple[np.ndarray, np.ndarray]]:
    mesh = trimesh.load_mesh(path, force="mesh")
    if isinstance(mesh, trimesh.Scene):
        mesh = trimesh.util.concatenate(tuple(mesh.geometry.values()))

    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError("Не удалось загрузить полигональную сетку")

    vertices = np.asarray(mesh.vertices, dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.int32)
    if vertices.size == 0 or faces.size == 0:
        raise ValueError("Файл не содержит фасеточную геометрию")

    if hasattr(mesh.visual, "face_colors") and len(mesh.visual.face_colors) > 0:
        raw_colors = np.asarray(mesh.visual.face_colors)
        colors = _normalize_to_rgba(raw_colors, faces.shape[0])
    elif hasattr(mesh.visual, "vertex_colors") and len(mesh.visual.vertex_colors) > 0:
        vcols = _normalize_to_rgba(np.asarray(mesh.visual.vertex_colors), vertices.shape[0])
        colors = np.mean(vcols[faces], axis=1).astype(np.uint8)
    else:
        colors = _normalize_to_rgba(np.empty((0, 4), dtype=np.uint8), faces.shape[0])

    bounds_min = np.asarray(mesh.bounds[0], dtype=np.float32)
    bounds_max = np.asarray(mesh.bounds[1], dtype=np.float32)

    unique = [tuple(row.tolist()) for row in np.unique(colors, axis=0)]
    return vertices, faces, colors.astype(np.float32) / 255.0, unique, (bounds_min, bounds_max)


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
