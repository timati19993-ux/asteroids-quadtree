"""Главное окно игры «Астероиды» с квадродеревом."""

from __future__ import annotations

import math

from PyQt6.QtCore import QElapsedTimer, QLocale, Qt, QTimer
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .canvas_widget import CanvasWidget
from .models import Ball, Bullet, Ship, SimulationConfig
from .physics import (
    SHIP_INVULNERABLE,
    create_scene,
    spawn_bullet,
    spawn_wave,
    step_scene,
    update_ship_motion,
)
from .tree import QuadTree


_FRAME_MS = 16
_TIME_STEP = 1.0 / 60.0
_SHIP_TURN_SPEED = 3.6
_INITIAL_LIVES = 3
_LEVEL_STEP = 5
_SPEED_GROWTH = 0.05


def _label(value: str, style: str = "") -> QLabel:
    """Создаёт метку с переносом строк и обычным текстом."""
    label = QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setObjectName(style)
    return label


class MainWindow(QMainWindow):
    """Управляет генерацией сцены, симуляцией, стрельбой, жизнями и уровнями."""

    def __init__(self) -> None:
        """Создаёт интерфейс и таймер анимации."""
        super().__init__()
        self.setWindowTitle("Астероиды — квадродерево")
        self.resize(1200, 790)
        self.setMinimumSize(950, 690)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._balls: list[Ball] = []
        self._bullets: list[Bullet] = []
        self._ship: Ship | None = None
        self._tree: QuadTree | None = None
        self._config: SimulationConfig | None = None
        self._world_width = 800.0
        self._world_height = 600.0
        self._running = False
        self._last_collisions = 0
        self._last_nodes = 0
        self._fps_timer = QElapsedTimer()
        self._fps_value = 0.0
        self._lives = _INITIAL_LIVES
        self._score = 0
        self._level = 1
        self._level_target = 0
        self._game_over = False
        self._keys: set[int] = set()

        self._timer = QTimer(self)
        self._timer.setInterval(_FRAME_MS)
        self._timer.timeout.connect(self._on_tick)

        self._count = self._int_field(1, 500, 30)
        self._radius_min = self._float_field(1.0, 200.0, 6.0)
        self._radius_max = self._float_field(1.0, 200.0, 18.0)
        self._width = self._int_field(200, 3000, 800)
        self._height = self._int_field(200, 3000, 600)
        self._speed_min = self._float_field(0.0, 2000.0, 40.0)
        self._speed_max = self._float_field(0.0, 2000.0, 160.0)

        self._show_tree = QCheckBox("Показывать границы дерева")
        self._show_tree.setChecked(True)
        self._show_tree.toggled.connect(self._on_show_tree)

        self._generate_button = QPushButton("Сгенерировать")
        self._generate_button.setObjectName("primary")
        self._start_button = QPushButton("Старт")
        self._reset_button = QPushButton("Сброс")

        self._status = _label("Нажмите «Сгенерировать», чтобы создать шары.", "status")
        self._result_name = _label("Сцена не создана", "resultName")
        self._result_stats = _label("", "muted")

        self._canvas = CanvasWidget(self)
        self._compose()
        self._connect()
        self._update_controls()
        self._show_result()

    @staticmethod
    def _int_field(minimum: int, maximum: int, value: int) -> QSpinBox:
        """Создаёт числовое поле для целых параметров."""
        field = QSpinBox()
        field.setRange(minimum, maximum)
        field.setValue(value)
        return field

    @staticmethod
    def _float_field(minimum: float, maximum: float, value: float) -> QDoubleSpinBox:
        """Создаёт числовое поле для вещественных параметров."""
        field = QDoubleSpinBox()
        field.setRange(minimum, maximum)
        field.setDecimals(1)
        field.setSingleStep(1.0)
        field.setValue(value)
        return field

    def _compose(self) -> None:
        """Размещает боковую панель рядом с холстом."""
        root = QWidget(self)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(330)
        panel = QVBoxLayout(sidebar)
        panel.setContentsMargins(22, 21, 22, 19)
        panel.setSpacing(9)

        panel.addWidget(_label("Астероиды", "title"))
        panel.addWidget(_label("Количество шаров", "field"))
        panel.addWidget(self._count)
        panel.addWidget(_label("Радиусы (мин / макс)", "field"))
        radius_row = QHBoxLayout()
        radius_row.addWidget(self._radius_min)
        radius_row.addWidget(self._radius_max)
        panel.addLayout(radius_row)
        panel.addWidget(_label("Размеры области (ширина / высота)", "field"))
        size_row = QHBoxLayout()
        size_row.addWidget(self._width)
        size_row.addWidget(self._height)
        panel.addLayout(size_row)
        panel.addWidget(_label("Скорости (мин / макс)", "field"))
        speed_row = QHBoxLayout()
        speed_row.addWidget(self._speed_min)
        speed_row.addWidget(self._speed_max)
        panel.addLayout(speed_row)

        panel.addSpacing(7)
        panel.addWidget(self._generate_button)
        buttons_row = QHBoxLayout()
        buttons_row.addWidget(self._start_button)
        buttons_row.addWidget(self._reset_button)
        panel.addLayout(buttons_row)
        panel.addWidget(self._show_tree)
        panel.addWidget(self._status)

        card = QFrame()
        card.setObjectName("result")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(13, 11, 13, 12)
        card_layout.addWidget(_label("Состояние", "field"))
        card_layout.addWidget(self._result_name)
        card_layout.addWidget(self._result_stats)
        panel.addWidget(card)
        panel.addStretch(1)
        panel.addWidget(_label(
            "Управление:\n"
            "← / → или A / D — поворот,\n"
            "↑ / W — тяга вперёд,\n"
            "↓ / S — тяга назад,\n"
            "Space — выстрел.\n"
            "Каждый уровень добавляет 5 астероидов\n"
            "к базовому количеству.",
            "muted",
        ))

        layout.addWidget(sidebar)
        layout.addWidget(self._canvas, 1)
        self.setCentralWidget(root)

    def _connect(self) -> None:
        """Подключает кнопки и переключатель отображения дерева."""
        self._generate_button.clicked.connect(self._generate)
        self._start_button.clicked.connect(self._toggle_run)
        self._reset_button.clicked.connect(self._reset)

    def _update_controls(self) -> None:
        """Блокирует поля параметров во время работы симуляции."""
        idle = not self._running
        for field in (
            self._count,
            self._radius_min,
            self._radius_max,
            self._width,
            self._height,
            self._speed_min,
            self._speed_max,
        ):
            field.setEnabled(idle)
        self._generate_button.setEnabled(idle)
        self._reset_button.setEnabled(True)
        self._start_button.setEnabled(bool(self._balls) and not self._game_over)
        self._start_button.setText("Пауза" if self._running else "Старт")

    def _read_config(self) -> SimulationConfig:
        """Считывает параметры генерации из полей интерфейса."""
        return SimulationConfig(
            count=int(self._count.value()),
            radius_min=float(self._radius_min.value()),
            radius_max=float(self._radius_max.value()),
            world_width=float(self._width.value()),
            world_height=float(self._height.value()),
            speed_min=float(self._speed_min.value()),
            speed_max=float(self._speed_max.value()),
        )

    def _generate(self) -> None:
        """Создаёт новую сцену по текущим параметрам."""
        try:
            config = self._read_config()
        except ValueError as error:
            self._status.setText(str(error))
            return
        self._running = False
        self._timer.stop()
        self._config = config
        self._world_width = config.world_width
        self._world_height = config.world_height
        self._balls, self._tree = create_scene(config)
        self._bullets = []
        self._ship = Ship(self._world_width / 2.0, self._world_height / 2.0)
        self._ship.invulnerable = SHIP_INVULNERABLE
        self._lives = _INITIAL_LIVES
        self._score = 0
        self._level = 1
        self._level_target = config.count
        self._game_over = False
        self._last_collisions = 0
        self._last_nodes = len(self._tree.collect_nodes())
        self._canvas.resize(int(self._world_width), int(self._world_height))
        self._status.setText(
            f"Уровень 1. Астероидов: {len(self._balls)}. Область "
            f"{int(self._world_width)}×{int(self._world_height)}."
        )
        self._update_controls()
        self._show_result()
        self._redraw()
        self.setFocus()

    def _toggle_run(self) -> None:
        """Запускает или приостанавливает симуляцию."""
        if not self._balls or self._game_over:
            return
        self._running = not self._running
        if self._running:
            self._fps_timer.start()
            self._timer.start()
            self.setFocus()
        else:
            self._timer.stop()
        self._update_controls()

    def _reset(self) -> None:
        """Останавливает симуляцию и очищает сцену."""
        self._running = False
        self._timer.stop()
        self._balls.clear()
        self._bullets.clear()
        self._ship = None
        self._tree = None
        self._config = None
        self._last_collisions = 0
        self._last_nodes = 0
        self._lives = _INITIAL_LIVES
        self._score = 0
        self._level = 1
        self._level_target = 0
        self._game_over = False
        self._keys.clear()
        self._status.setText("Сцена очищена.")
        self._update_controls()
        self._show_result()
        self._redraw()

    def _on_show_tree(self) -> None:
        """Перерисовывает сцену при изменении отображения границ дерева."""
        self._redraw()

    def keyPressEvent(self, event: QKeyEvent | None) -> None:  # pylint: disable=invalid-name
        """Обрабатывает нажатия клавиш: поворот, движение и выстрел."""
        super().keyPressEvent(event)
        if event is None:
            return
        key = event.key()
        if key in (Qt.Key.Key_Left, Qt.Key.Key_A):
            self._keys.add(key)
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_D):
            self._keys.add(key)
        elif key in (Qt.Key.Key_Up, Qt.Key.Key_W):
            self._keys.add(key)
        elif key in (Qt.Key.Key_Down, Qt.Key.Key_S):
            self._keys.add(key)
        elif key == Qt.Key.Key_Space and self._running and not self._game_over:
            if self._ship is not None:
                spawn_bullet(self._ship, self._bullets)

    def keyReleaseEvent(self, event: QKeyEvent | None) -> None:  # pylint: disable=invalid-name
        """Убирает отпущенную клавишу из набора активных."""
        super().keyReleaseEvent(event)
        if event is None:
            return
        self._keys.discard(event.key())

    def _on_tick(self) -> None:
        """Выполняет шаг физики, обновляет состояние и перерисовывает кадр."""
        if self._tree is None or self._ship is None:
            return
        self._update_ship_rotation(_TIME_STEP)
        forward = Qt.Key.Key_Up in self._keys or Qt.Key.Key_W in self._keys
        backward = Qt.Key.Key_Down in self._keys or Qt.Key.Key_S in self._keys
        update_ship_motion(
            self._ship,
            self._world_width,
            self._world_height,
            _TIME_STEP,
            forward,
            backward,
        )
        collisions, _hits, destroyed, nodes = step_scene(
            self._balls,
            self._bullets,
            self._ship,
            self._tree,
            self._world_width,
            self._world_height,
            _TIME_STEP,
        )
        self._last_collisions = collisions
        self._score += destroyed * 10

        if nodes == -1:
            self._lives -= 1
            if self._lives <= 0:
                self._game_over = True
                self._running = False
                self._timer.stop()
                self._status.setText("Игра окончена! Нажмите «Сгенерировать».")
            else:
                self._ship.invulnerable = SHIP_INVULNERABLE * 2
                self._status.setText(f"Корабль сбит! Осталось жизней: {self._lives}")
        else:
            self._last_nodes = nodes

        if not self._balls and not self._game_over and self._config is not None:
            self._advance_level()

        elapsed = self._fps_timer.restart()
        if elapsed > 0:
            self._fps_value = 1000.0 / elapsed
        self._update_controls()
        self._show_result()
        self._redraw()

    def _advance_level(self) -> None:
        """Переводит игру на следующий уровень: добавляет 5 шаров к базе."""
        assert self._config is not None
        assert self._tree is not None
        self._level += 1
        self._level_target = self._config.count + _LEVEL_STEP * (self._level - 1)
        to_add = self._level_target - len(self._balls)
        speed_scale = 1.0 + _SPEED_GROWTH * (self._level - 1)
        new_balls = spawn_wave(
            self._config, self._tree, extra=to_add, speed_scale=speed_scale,
        )
        self._balls = new_balls
        self._bullets.clear()
        self._status.setText(
            f"Уровень {self._level}! Добавлено астероидов: {to_add} "
            f"(всего на уровне: {self._level_target})."
        )

    def _update_ship_rotation(self, dt: float) -> None:
        """Поворачивает корабль согласно нажатым клавишам."""
        if self._ship is None:
            return
        if Qt.Key.Key_Left in self._keys or Qt.Key.Key_A in self._keys:
            self._ship.angle -= _SHIP_TURN_SPEED * dt
        if Qt.Key.Key_Right in self._keys or Qt.Key.Key_D in self._keys:
            self._ship.angle += _SHIP_TURN_SPEED * dt
        self._ship.angle = math.atan2(
            math.sin(self._ship.angle), math.cos(self._ship.angle),
        )

    def _redraw(self) -> None:
        """Передаёт актуальные данные на холст."""
        nodes = self._tree.collect_nodes() if self._tree is not None else []
        self._canvas.set_scene(
            self._balls,
            self._bullets,
            self._ship,
            nodes,
            self._show_tree.isChecked(),
            self._game_over,
        )

    def _show_result(self) -> None:
        """Обновляет карточку состояния сцены."""
        if not self._balls and not self._game_over:
            self._result_name.setText("Сцена не создана")
            self._result_stats.setText("")
            return
        locale = QLocale(QLocale.Language.Russian)
        self._result_name.setText(
            f"Уровень: {self._level}   ·   Жизни: {self._lives}   ·   Очки: {self._score}"
        )
        self._result_stats.setText(
            f"Астероидов: {len(self._balls)} / {self._level_target}\n"
            f"Столкновений за кадр: {self._last_collisions}\n"
            f"Узлов дерева: {self._last_nodes}\n"
            f"Кадров в секунду: {locale.toString(self._fps_value, 'f', 1)}"
        )