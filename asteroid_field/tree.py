"""Квадродерево для 2D-пространства: вставка, удаление и запросы области/круга."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Point:
    """Точка с идентификатором и полезной нагрузкой (например, шар или пуля)."""

    x: float
    y: float
    point_id: int
    payload: object = None


@dataclass(frozen=True, slots=True)
class AABB:
    """Осевой ограничивающий прямоугольник (axis-aligned bounding box)."""

    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        """Правая граница прямоугольника."""
        return self.x + self.width

    @property
    def bottom(self) -> float:
        """Нижняя граница прямоугольника."""
        return self.y + self.height

    def contains(self, point: Point) -> bool:
        """Проверяет, лежит ли точка внутри прямоугольника включительно."""
        return self.x <= point.x <= self.right and self.y <= point.y <= self.bottom

    def intersects(self, other: AABB) -> bool:
        """Проверяет пересечение с другим прямоугольником."""
        return not (
            other.x > self.right
            or other.right < self.x
            or other.y > self.bottom
            or other.bottom < self.y
        )

    def intersects_circle(self, cx: float, cy: float, radius: float) -> bool:
        """Проверяет пересечение прямоугольника с кругом (cx, cy, radius)."""
        closest_x = max(self.x, min(cx, self.right))
        closest_y = max(self.y, min(cy, self.bottom))
        dx = cx - closest_x
        dy = cy - closest_y
        return dx * dx + dy * dy <= radius * radius


@dataclass(slots=True)
class _QuadNode:
    """Узел квадродерева: лист с точками либо узел с четырьмя потомками."""

    bounds: AABB
    capacity: int
    points: list[Point] = field(default_factory=list)
    children: list[_QuadNode] | None = None
    divided: bool = False

    def subdivide(self) -> None:
        """Делит узел на четыре квадранта."""
        half_w = self.bounds.width / 2.0
        half_h = self.bounds.height / 2.0
        x0, y0 = self.bounds.x, self.bounds.y
        self.children = [
            _QuadNode(AABB(x0, y0, half_w, half_h), self.capacity),
            _QuadNode(AABB(x0 + half_w, y0, half_w, half_h), self.capacity),
            _QuadNode(AABB(x0, y0 + half_h, half_w, half_h), self.capacity),
            _QuadNode(AABB(x0 + half_w, y0 + half_h, half_w, half_h), self.capacity),
        ]
        self.divided = True


class QuadTree:
    """Квадродерево с поддержкой вставки, удаления и запросов области и круга."""

    def __init__(self, width: float, height: float, capacity: int = 4) -> None:
        """Создаёт дерево для области [0, width] × [0, height]."""
        if width <= 0.0 or height <= 0.0:
            raise ValueError("Размеры области квадродерева должны быть положительными.")
        if capacity < 1:
            raise ValueError("Ёмкость узла должна быть не меньше 1.")
        self._root = _QuadNode(AABB(0.0, 0.0, width, height), capacity)

    # ---- свойства --------------------------------------------------------
    @property
    def capacity(self) -> int:
        """Ёмкость листового узла."""
        return self._root.capacity

    @property
    def bounds(self) -> AABB:
        """Корневая область дерева."""
        return self._root.bounds

    # ---- вставка ---------------------------------------------------------
    def insert(self, point: Point) -> bool:
        """Вставляет точку. Возвращает False, если она вне корневой области."""
        return self._insert(self._root, point)

    def _insert(self, node: _QuadNode, point: Point) -> bool:
        if not node.bounds.contains(point):
            return False
        if not node.divided and len(node.points) < node.capacity:
            node.points.append(point)
            return True
        if not node.divided:
            node.subdivide()
            for old in node.points:
                self._insert_into_children(node, old)
            node.points.clear()
        return self._insert_into_children(node, point)

    def _insert_into_children(self, node: _QuadNode, point: Point) -> bool:
        assert node.children is not None
        for child in node.children:
            if child.bounds.contains(point):
                return self._insert(child, point)
        return False

    # ---- удаление --------------------------------------------------------
    def remove(self, point_id: int) -> bool:
        """Удаляет точку по идентификатору. Возвращает True, если она найдена."""
        return self._remove(self._root, point_id)

    def _remove(self, node: _QuadNode, point_id: int) -> bool:
        if not node.divided:
            for index, point in enumerate(node.points):
                if point.point_id == point_id:
                    node.points.pop(index)
                    return True
            return False
        assert node.children is not None
        for child in node.children:
            if self._remove(child, point_id):
                return True
        return False

    def remove_point(self, point: Point) -> bool:
        """Удаляет конкретную точку (по идентификатору и координатам)."""
        return self._remove_point(self._root, point)

    def _remove_point(self, node: _QuadNode, target: Point) -> bool:
        if not node.bounds.contains(target):
            return False
        if not node.divided:
            for index, point in enumerate(node.points):
                if point is target or (
                    point.point_id == target.point_id
                    and point.x == target.x
                    and point.y == target.y
                ):
                    node.points.pop(index)
                    return True
            return False
        assert node.children is not None
        for child in node.children:
            if self._remove_point(child, target):
                return True
        return False

    # ---- запросы ---------------------------------------------------------
    def query_range(self, area: AABB) -> list[Point]:
        """Возвращает все точки внутри прямоугольной области."""
        result: list[Point] = []
        self._query_range(self._root, area, result)
        return result

    def _query_range(self, node: _QuadNode, area: AABB, result: list[Point]) -> None:
        if not node.bounds.intersects(area):
            return
        if not node.divided:
            for point in node.points:
                if area.contains(point):
                    result.append(point)
            return
        assert node.children is not None
        for child in node.children:
            self._query_range(child, area, result)

    def query_circle(self, cx: float, cy: float, radius: float) -> list[Point]:
        """Возвращает точки внутри круга (cx, cy, radius)."""
        result: list[Point] = []
        self._query_circle(self._root, cx, cy, radius, result)
        return result

    def _query_circle(
        self,
        node: _QuadNode,
        cx: float,
        cy: float,
        radius: float,
        result: list[Point],
    ) -> None:
        if not node.bounds.intersects_circle(cx, cy, radius):
            return
        if not node.divided:
            radius_sq = radius * radius
            for point in node.points:
                dx = point.x - cx
                dy = point.y - cy
                if dx * dx + dy * dy <= radius_sq:
                    result.append(point)
            return
        assert node.children is not None
        for child in node.children:
            self._query_circle(child, cx, cy, radius, result)

    # ---- обслуживание ----------------------------------------------------
    def clear(self) -> None:
        """Очищает дерево, сохраняя границы и ёмкость корня."""
        self._root = _QuadNode(
            AABB(
                self._root.bounds.x,
                self._root.bounds.y,
                self._root.bounds.width,
                self._root.bounds.height,
            ),
            self._root.capacity,
        )

    def update(self, point: Point) -> None:
        """Переиндексирует точку после изменения её координат."""
        self.remove(point.point_id)
        self.insert(point)

    def collect_nodes(self) -> list[AABB]:
        """Возвращает прямоугольники всех узлов дерева для визуализации."""
        nodes: list[AABB] = []
        self._collect(self._root, nodes)
        return nodes

    def _collect(self, node: _QuadNode, nodes: list[AABB]) -> None:
        nodes.append(node.bounds)
        if node.divided:
            assert node.children is not None
            for child in node.children:
                self._collect(child, nodes)

    # ---- магические методы ----------------------------------------------
    def __len__(self) -> int:
        """Возвращает общее число точек в дереве."""
        return self._count(self._root)

    def _count(self, node: _QuadNode) -> int:
        if not node.divided:
            return len(node.points)
        assert node.children is not None
        return sum(self._count(child) for child in node.children)

    def __contains__(self, point_id: int) -> bool:
        """Проверяет наличие точки с данным идентификатором в дереве."""
        return self._contains(self._root, point_id)

    def _contains(self, node: _QuadNode, point_id: int) -> bool:
        if not node.divided:
            return any(point.point_id == point_id for point in node.points)
        assert node.children is not None
        return any(self._contains(child, point_id) for child in node.children)