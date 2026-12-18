"""Параметры симуляции, шар-астероид, пуля, корабль и статистика."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .tree import Point


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """Параметры генерации сцены, задаваемые пользователем через GUI."""

    count: int
    radius_min: float
    radius_max: float
    world_width: float
    world_height: float
    speed_min: float
    speed_max: float

    def __post_init__(self) -> None:
        """Проверяет согласованность диапазонов."""
        if self.count < 1:
            raise ValueError("Количество шаров должно быть не меньше 1.")
        if self.radius_min <= 0 or self.radius_max < self.radius_min:
            raise ValueError("Радиусы должны быть положительными и заданы по возрастанию.")
        if self.world_width <= 0 or self.world_height <= 0:
            raise ValueError("Размеры области должны быть положительными.")
        if self.speed_min < 0 or self.speed_max < self.speed_min:
            raise ValueError("Скорости должны быть неотрицательными и заданы по возрастанию.")


@dataclass(slots=True)
class Ball:
    """Круглый астероид. Масса равна площади круга."""

    ball_id: int
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: str
    point: Point = field(init=False)

    def __post_init__(self) -> None:
        """Создаёт связанную точку для индексации в квадродереве."""
        self.point = Point(self.x, self.y, self.ball_id, self)

    @property
    def mass(self) -> float:
        """Масса шара равна площади круга."""
        return math.pi * self.radius * self.radius

    def sync_point(self) -> None:
        """Синхронизирует координаты точки дерева с положением шара."""
        self.point.x = self.x
        self.point.y = self.y


@dataclass(slots=True)
class Bullet:
    """Пуля, выпущенная кораблём. Летит по прямой с постоянной скоростью."""

    bullet_id: int
    x: float
    y: float
    vx: float
    vy: float
    life: float = 1.2
    point: Point = field(init=False)

    def __post_init__(self) -> None:
        """Создаёт связанную точку для индексации в квадродереве."""
        self.point = Point(self.x, self.y, self.bullet_id, self)


@dataclass(slots=True)
class Ship:
    """Космический корабль в форме треугольника в центре области."""

    x: float
    y: float
    angle: float = -math.pi / 2.0
    radius: float = 18.0
    invulnerable: float = 0.0
    vx: float = 0.0
    vy: float = 0.0

    def vertices(self) -> list[tuple[float, float]]:
        """Возвращает три вершины треугольника по текущему углу."""
        nose = self.angle
        left = self.angle + 2.4
        right = self.angle - 2.4
        return [
            (self.x + math.cos(nose) * self.radius, self.y + math.sin(nose) * self.radius),
            (self.x + math.cos(left) * self.radius * 0.8,
             self.y + math.sin(left) * self.radius * 0.8),
            (self.x + math.cos(right) * self.radius * 0.8,
             self.y + math.sin(right) * self.radius * 0.8),
        ]


@dataclass(frozen=True, slots=True)
class SceneStats:
    """Статистика текущего кадра для панели состояния."""

    ball_count: int
    bullet_count: int
    collision_pairs: int
    tree_nodes: int
    lives: int
    score: int
    level: int