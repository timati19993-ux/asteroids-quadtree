"""Холст для отрисовки шаров, пуль, корабля и границ квадродерева."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from .models import Ball, Bullet, Ship
from .tree import AABB


class CanvasWidget(QWidget):
    """Рисует игровую сцену и (по желанию) границы узлов квадродерева."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Создаёт пустой тёмный холст."""
        super().__init__(parent)
        self.setMinimumSize(400, 300)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self._balls: list[Ball] = []
        self._bullets: list[Bullet] = []
        self._ship: Ship | None = None
        self._nodes: list[AABB] = []
        self._show_tree = True
        self._game_over = False
        self._invulnerable = 0.0

    def set_scene(
        self,
        balls: list[Ball],
        bullets: list[Bullet],
        ship: Ship | None,
        nodes: list[AABB],
        show_tree: bool,
        game_over: bool,
    ) -> None:
        """Обновляет данные сцены и перерисовывает холст."""
        self._balls = balls
        self._bullets = bullets
        self._ship = ship
        self._nodes = nodes
        self._show_tree = show_tree
        self._game_over = game_over
        self.update()

    def paintEvent(self, _event) -> None:  # pylint: disable=invalid-name
        """Отрисовывает границы дерева, шары, пули, корабль и оверлей конца игры."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#0d1117"))

        if self._show_tree:
            painter.setPen(QPen(QColor("#203040"), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for node in self._nodes:
                painter.drawRect(QRectF(node.x, node.y, node.width, node.height))

        # Пули
        painter.setPen(QPen(QColor("#ffe680"), 2))
        for bullet in self._bullets:
            painter.drawEllipse(QPointF(bullet.x, bullet.y), 2.5, 2.5)

        # Астероиды
        painter.setPen(QPen(QColor("#ffffff"), 1))
        for ball in self._balls:
            painter.setBrush(QBrush(QColor(ball.color)))
            painter.drawEllipse(QPointF(ball.x, ball.y), ball.radius, ball.radius)

        # Корабль
        if self._ship is not None:
            color = QColor("#5fd1c1")
            if self._ship.invulnerable > 0.0 and int(self._ship.invulnerable * 8) % 2 == 0:
                color = QColor("#2a5d57")
            painter.setPen(QPen(color, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            polygon = QPolygonF([QPointF(x, y) for x, y in self._ship.vertices()])
            painter.drawPolygon(polygon)

        if self._game_over:
            painter.setPen(QPen(QColor("#ff6b6b"), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "ИГРА ОКОНЧЕНА")

        painter.end()