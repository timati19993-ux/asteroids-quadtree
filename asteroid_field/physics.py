"""Движение шаров, столкновения и игровые правила Asteroids."""

from __future__ import annotations

import math
import random

from .models import Ball, Bullet, Ship, SimulationConfig
from .tree import QuadTree

_COLORS = (
    "#7fb3d5", "#85c1a7", "#e6b85c", "#d97b6c", "#b58cd8",
    "#7fc6c9", "#e29ac0", "#9fcf6f", "#d8a06a", "#a6b1e1",
)

BULLET_SPEED = 520.0
BULLET_LIFE = 1.2
SHIP_INVULNERABLE = 1.5
RESPAWN_INVULNERABLE = 2.0

SHIP_ACCEL = 420.0
SHIP_REVERSE_ACCEL = 180.0
SHIP_DRAG = 0.6
SHIP_MAX_SPEED = 380.0

_ball_seq = 0


def _next_ball_id() -> int:
    """Возвращает следующий уникальный идентификатор астероида."""
    global _ball_seq  # pylint: disable=global-statement
    _ball_seq += 1
    return _ball_seq


def _make_ball(
    radius_min: float,
    radius_max: float,
    width: float,
    height: float,
    speed_min: float,
    speed_max: float,
    speed_scale: float = 1.0,
) -> Ball:
    """Создаёт один астероид со случайными параметрами."""
    radius = random.uniform(radius_min, radius_max)
    x = random.uniform(radius, width - radius)
    y = random.uniform(radius, height - radius)
    angle = random.uniform(0.0, 2.0 * math.pi)
    speed = random.uniform(speed_min, speed_max) * speed_scale
    return Ball(
        ball_id=_next_ball_id(),
        x=x,
        y=y,
        vx=math.cos(angle) * speed,
        vy=math.sin(angle) * speed,
        radius=radius,
        color=random.choice(_COLORS),
    )


def create_scene(config: SimulationConfig) -> tuple[list[Ball], QuadTree]:
    """Генерирует шары случайным образом в пределах области."""
    global _ball_seq  # pylint: disable=global-statement
    _ball_seq = 0
    tree = QuadTree(config.world_width, config.world_height, capacity=4)
    balls: list[Ball] = []
    for _ in range(config.count):
        ball = _make_ball(
            config.radius_min,
            config.radius_max,
            config.world_width,
            config.world_height,
            config.speed_min,
            config.speed_max,
        )
        balls.append(ball)
        tree.insert(ball.point)
    return balls, tree


def spawn_wave(
    config: SimulationConfig,
    tree: QuadTree,
    extra: int = 5,
    speed_scale: float = 1.0,
) -> list[Ball]:
    """Добавляет к текущей сцене extra новых астероидов (новый уровень)."""
    new_balls: list[Ball] = []
    for _ in range(extra):
        ball = _make_ball(
            config.radius_min,
            config.radius_max,
            config.world_width,
            config.world_height,
            config.speed_min,
            config.speed_max,
            speed_scale,
        )
        new_balls.append(ball)
        tree.insert(ball.point)
    return new_balls


def update_ship_motion(
    ship: Ship,
    width: float,
    height: float,
    dt: float,
    forward: bool,
    backward: bool,
) -> None:
    """Обновляет положение и скорость корабля с учётом инерции и границ."""
    if forward:
        ship.vx += math.cos(ship.angle) * SHIP_ACCEL * dt
        ship.vy += math.sin(ship.angle) * SHIP_ACCEL * dt
    if backward:
        ship.vx -= math.cos(ship.angle) * SHIP_REVERSE_ACCEL * dt
        ship.vy -= math.sin(ship.angle) * SHIP_REVERSE_ACCEL * dt

    damping = max(0.0, 1.0 - SHIP_DRAG * dt)
    ship.vx *= damping
    ship.vy *= damping

    speed = math.hypot(ship.vx, ship.vy)
    if speed > SHIP_MAX_SPEED:
        scale = SHIP_MAX_SPEED / speed
        ship.vx *= scale
        ship.vy *= scale

    ship.x += ship.vx * dt
    ship.y += ship.vy * dt

    if ship.x - ship.radius < 0.0:
        ship.x = ship.radius
        ship.vx = -ship.vx * 0.5
    elif ship.x + ship.radius > width:
        ship.x = width - ship.radius
        ship.vx = -ship.vx * 0.5

    if ship.y - ship.radius < 0.0:
        ship.y = ship.radius
        ship.vy = -ship.vy * 0.5
    elif ship.y + ship.radius > height:
        ship.y = height - ship.radius
        ship.vy = -ship.vy * 0.5


def step_scene(
    balls: list[Ball],
    bullets: list[Bullet],
    ship: Ship,
    tree: QuadTree,
    width: float,
    height: float,
    dt: float,
) -> tuple[int, int, int, int]:
    """Выполняет один шаг симуляции.

    Возвращает (число столкновений шаров, число попаданий, число удалённых шаров,
    число узлов дерева после перестроения). Если корабль столкнулся с астероидом —
    последним значением возвращается -1, как сигнал потери жизни.
    """
    for ball in balls:
        ball.x += ball.vx * dt
        ball.y += ball.vy * dt
        if ball.x - ball.radius < 0.0:
            ball.x = ball.radius
            ball.vx = abs(ball.vx)
        elif ball.x + ball.radius > width:
            ball.x = width - ball.radius
            ball.vx = -abs(ball.vx)
        if ball.y - ball.radius < 0.0:
            ball.y = ball.radius
            ball.vy = abs(ball.vy)
        elif ball.y + ball.radius > height:
            ball.y = height - ball.radius
            ball.vy = -abs(ball.vy)
        ball.sync_point()

    for bullet in bullets:
        bullet.x += bullet.vx * dt
        bullet.y += bullet.vy * dt
        bullet.life -= dt
        bullet.point.x = bullet.x
        bullet.point.y = bullet.y

    bullets[:] = [b for b in bullets if b.life > 0.0]

    tree.clear()
    for ball in balls:
        tree.insert(ball.point)

    ball_collisions = resolve_ball_collisions(balls, tree)
    hits, destroyed = resolve_bullet_hits(bullets, balls, tree)

    if ship.invulnerable > 0.0:
        ship.invulnerable = max(0.0, ship.invulnerable - dt)
    else:
        if _ship_collides(ship, balls):
            ship.invulnerable = RESPAWN_INVULNERABLE
            return ball_collisions, hits, destroyed, -1

    nodes = len(tree.collect_nodes())
    return ball_collisions, hits, destroyed, nodes


def resolve_ball_collisions(balls: list[Ball], tree: QuadTree) -> int:
    """Находит столкнувшиеся пары шаров через квадродерево и разрешает удар."""
    if not balls:
        return 0
    max_radius = max(ball.radius for ball in balls)
    processed: set[tuple[int, int]] = set()
    count = 0
    for ball in balls:
        candidates = tree.query_circle(ball.x, ball.y, ball.radius + max_radius)
        for point in candidates:
            other = point.payload
            if not isinstance(other, Ball) or other is ball:
                continue
            pair = (min(ball.ball_id, other.ball_id), max(ball.ball_id, other.ball_id))
            if pair in processed:
                continue
            processed.add(pair)
            if collide(ball, other):
                count += 1
    return count


def collide(first: Ball, second: Ball) -> bool:
    """Абсолютно упругий удар двух шаров. Возвращает True, если удар произошёл."""
    dx = second.x - first.x
    dy = second.y - first.y
    distance = math.hypot(dx, dy)
    if distance == 0.0:
        dx, dy = random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5)
        distance = math.hypot(dx, dy) or 1e-6
    if distance >= first.radius + second.radius:
        return False

    nx, ny = dx / distance, dy / distance
    overlap = (first.radius + second.radius) - distance
    total_mass = first.mass + second.mass
    first.x -= nx * overlap * (second.mass / total_mass)
    first.y -= ny * overlap * (second.mass / total_mass)
    second.x += nx * overlap * (first.mass / total_mass)
    second.y += ny * overlap * (first.mass / total_mass)

    relative_x = second.vx - first.vx
    relative_y = second.vy - first.vy
    normal_speed = relative_x * nx + relative_y * ny
    if normal_speed > 0.0:
        return True

    impulse = -2.0 * normal_speed
    impulse /= 1.0 / first.mass + 1.0 / second.mass
    impulse_x = impulse * nx
    impulse_y = impulse * ny

    first.vx -= impulse_x / first.mass
    first.vy -= impulse_y / first.mass
    second.vx += impulse_x / second.mass
    second.vy += impulse_y / second.mass
    return True


def resolve_bullet_hits(
    bullets: list[Bullet], balls: list[Ball], tree: QuadTree,
) -> tuple[int, int]:
    """Ищет попадания пуль в шары через дерево. Возвращает (попадания, удалённые)."""
    if not bullets or not balls:
        return 0, 0
    max_radius = max(ball.radius for ball in balls)
    hits = 0
    destroyed = 0
    dead_ids: set[int] = set()
    dead_bullets: set[int] = set()
    for bullet in bullets:
        candidates = tree.query_circle(bullet.x, bullet.y, max_radius)
        for point in candidates:
            ball = point.payload
            if not isinstance(ball, Ball) or ball.ball_id in dead_ids:
                continue
            if bullet.bullet_id in dead_bullets:
                break
            dx = bullet.x - ball.x
            dy = bullet.y - ball.y
            if dx * dx + dy * dy <= ball.radius * ball.radius:
                dead_ids.add(ball.ball_id)
                dead_bullets.add(bullet.bullet_id)
                hits += 1
                destroyed += 1
                break

    if dead_ids:
        balls[:] = [b for b in balls if b.ball_id not in dead_ids]
    if dead_bullets:
        bullets[:] = [b for b in bullets if b.bullet_id not in dead_bullets]
    return hits, destroyed


def _ship_collides(ship: Ship, balls: list[Ball]) -> bool:
    """Проверяет столкновение треугольника корабля с кругом астероида."""
    cx = ship.x + math.cos(ship.angle) * ship.radius * 0.35
    cy = ship.y + math.sin(ship.angle) * ship.radius * 0.35
    for ball in balls:
        dx = ball.x - cx
        dy = ball.y - cy
        if math.hypot(dx, dy) <= ball.radius + ship.radius * 0.55:
            return True
    return False


_bullet_seq = 0


def spawn_bullet(ship: Ship, bullets: list[Bullet]) -> Bullet:
    """Создаёт пулю в направлении носа корабля."""
    global _bullet_seq  # pylint: disable=global-statement
    _bullet_seq += 1
    nose_x = ship.x + math.cos(ship.angle) * ship.radius
    nose_y = ship.y + math.sin(ship.angle) * ship.radius
    vx = math.cos(ship.angle) * BULLET_SPEED
    vy = math.sin(ship.angle) * BULLET_SPEED
    bullet = Bullet(_bullet_seq, nose_x, nose_y, vx, vy, BULLET_LIFE)
    bullets.append(bullet)
    return bullet