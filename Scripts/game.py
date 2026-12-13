import json
import math
import pygame
import os
import time
import socket
import queue
from threading import Event, Thread

from foot import Foot
from goal import Goal
from sprite_physics import Sprite_Physics
from player import Player
from ball import Ball
from post import Post


class Game:

    # Methods

    def __init__(self):
        self.game_path = os.getcwd()
        self.root_dir = os.path.dirname(self.game_path)
        background_image_path = os.path.join(self.root_dir, r'Textures\stadium_snow.jpg')

        # Initialize Pygame
        pygame.init()

        # Use the monitor's native resolution while preserving the original arena proportions.
        self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        self.scale_x = self.screen.get_width() / 1920
        self.scale_y = self.screen.get_height() / 1080

        # Load the background image
        self.background = pygame.transform.scale(
            pygame.image.load(background_image_path), self.screen.get_size())

        # Draw the background image
        self.screen.blit(self.background, (0, 0))

        self.lower_bounds = round(760 * self.scale_y)

        self.left_foot_offset_X = round(60 * self.scale_x)
        self.left_foot_offset_Y = round(130 * self.scale_y)
        self.right_foot_offset_X = round(60 * self.scale_x)
        self.right_foot_offset_Y = round(130 * self.scale_y)

        self.playerOne = Player("left")
        self.player_one_startPos = (
            round(100 * self.scale_x), self.lower_bounds - self.playerOne.rect.height)
        self.playerOne.rect.x = self.player_one_startPos[0]
        self.playerOne.rect.y = self.player_one_startPos[1]

        self.footOne = Foot("left")
        self.footOne.rect.x = self.playerOne.rect.x + self.left_foot_offset_X
        self.footOne.rect.y = self.playerOne.rect.y + self.left_foot_offset_Y

        self.playerTwo = Player("right")
        self.player_two_startPos = (
            round(1600 * self.scale_x), self.lower_bounds - self.playerTwo.rect.height)
        self.playerTwo.rect.x = self.player_two_startPos[0]
        self.playerTwo.rect.y = self.player_two_startPos[1]

        self.footTwo = Foot("right")
        self.footTwo.rect.x = self.playerTwo.rect.x - self.left_foot_offset_X
        self.footTwo.rect.y = self.playerTwo.rect.y + self.left_foot_offset_Y

        self.ball = Ball()
        self.ball_start_pos = (
            round(960 * self.scale_x), round(400 * self.scale_y))
        self.ball.rect.x = self.ball_start_pos[0]
        self.ball.rect.y = self.ball_start_pos[1]
        self.ball.previous_rect = self.ball.rect.copy()

        self.postOne = Post(0, round(340 * self.scale_y))
        self.postTwo = Post(
            self.screen.get_width() - self.postOne.rect.width, round(340 * self.scale_y))

        self.goalOne = Goal(0, round(360 * self.scale_y), 'left')
        self.goalTwo = Goal(
            self.screen.get_width() - self.goalOne.rect.width,
            round(360 * self.scale_y), 'right')

        self.ball.draw_ball(self.screen)
        self.playerOne.draw_player(self.screen)
        self.footOne.draw_foot(self.screen)
        self.playerTwo.draw_player(self.screen)
        self.footTwo.draw_foot(self.screen)
        self.postOne.draw_post(self.screen)
        self.postTwo.draw_post(self.screen)
        self.goalOne.draw_goal(self.screen)
        self.goalTwo.draw_goal(self.screen)

        self.scored = False
        self.control = True
        self.goal_time = None

        # controlls for client side (player two)
        self.left_down = False
        self.right_down = False
        self.kick_right = False
        self.player_two_jump_pressed = False

        self.client_input_queue = queue.Queue(maxsize=1)
        self.client_state_queue = queue.Queue(maxsize=1)
        self.host_state_queue = queue.Queue(maxsize=1)
        self.network_stopped = Event()

        self.score = [0, 0]
        self.my_font = pygame.font.SysFont("monospace", round(82 * self.scale_y))

        self.all_sprites = [self.playerOne, self.playerTwo, self.ball]
        # all_sprites = pygame.sprite.Group()

        # Update the display
        pygame.display.flip()

    @staticmethod
    def add_vectors(vector1, vector2):
        x = math.sin(vector1[0]) * vector1[1] + math.sin(vector2[0]) * vector1[1]
        y = math.cos(vector1[0]) * vector1[1] + math.cos(vector2[0]) * vector2[1]

        length = math.hypot(x, y)
        angle = 0.5 * math.pi - math.atan2(y, x)
        return_vector = (angle, length)

        return return_vector

    def checkCollisionPlayer(self, ball, player):
        dx = ball.rect.centerx - player.rect.centerx
        dy = ball.rect.centery - player.rect.centery
        # print('dx=', dx)
        # print('dy=', dy)

        distance = math.hypot(dx, dy)
        # dodalem predkosc pilki do badanego dystansu
        if distance < (player.rect.width / 2 + ball.rect.width / 2) + ball.velocity:  # ball.rect.width +
            tangent = math.atan2(dy, dx)

            angle = 0.5 * math.pi + tangent

            total_mass = ball.mass + player.mass

            # ball gets the angle calculated from tangent and the current velocity of the player as zderzenie sprezyste
            (ball.angle, ball.velocity) = (angle, 2 * abs(player.velocity + player.jump_force) * player.mass / total_mass + ball.velocity)
            # lower the speed of ball by elasticity,
            # otherwise would start getting constantly faster with every other bounce
            ball.velocity *= Sprite_Physics.elasticity

            ball.rect.x += math.sin(angle)
            ball.rect.y -= math.cos(angle)

    def checkCollisionFoot(self, ball, foot, player):
        dx = ball.rect.centerx - foot.rect.centerx
        dy = ball.rect.centery - foot.rect.centery

        distance = math.hypot(dx, dy)

        if distance < (foot.rect.width / 2 + ball.rect.width / 2) + ball.velocity:
            if 0 < foot.foot_angle < 80:
                tangent = math.atan2(dy, dx)

                angle = 0.5 * math.pi + tangent

                total_mass = ball.mass + foot.mass

                (ball.angle, ball.velocity) = (angle, 2 * abs(player.velocity + player.jump_force) * foot.mass / total_mass + ball.velocity + foot.FOOT_ANGLE_VELOCITY)

                ball.velocity *= Sprite_Physics.elasticity

                ball.rect.x += math.sin(angle)
                ball.rect.y -= math.cos(angle)

            else:
                tangent = math.atan2(dy, dx)

                angle = 0.5 * math.pi + tangent

                total_mass = ball.mass + foot.mass

                (ball.angle, ball.velocity) = (angle, 2 * abs(player.velocity + player.jump_force) * foot.mass / total_mass + ball.velocity)

                ball.velocity *= Sprite_Physics.elasticity

                ball.rect.x += math.sin(angle)
                ball.rect.y -= math.cos(angle)

    def _checkCollisionPost(self, post):
        previous = self.ball.previous_rect
        current = self.ball.rect
        start_x, start_y = previous.center
        end_x, end_y = current.center
        dx = end_x - start_x
        dy = end_y - start_y

        # Expand the post by the ball size so the ball center can be swept as a point.
        left = post.rect.left - current.width / 2
        right = post.rect.right + current.width / 2
        top = post.rect.top - current.height / 2
        bottom = post.rect.bottom + current.height / 2

        normal_x = 0
        normal_y = 0
        if left <= start_x <= right and top <= start_y <= bottom:
            distances = (
                (start_x - left, -1, 0),
                (right - start_x, 1, 0),
                (start_y - top, 0, -1),
                (bottom - start_y, 0, 1),
            )
            _, normal_x, normal_y = min(distances)
            impact_time = 0
        else:
            if dx > 0:
                entry_x, exit_x = (left - start_x) / dx, (right - start_x) / dx
                entry_normal_x = -1
            elif dx < 0:
                entry_x, exit_x = (right - start_x) / dx, (left - start_x) / dx
                entry_normal_x = 1
            else:
                if not left <= start_x <= right:
                    return
                entry_x, exit_x = float("-inf"), float("inf")
                entry_normal_x = 0

            if dy > 0:
                entry_y, exit_y = (top - start_y) / dy, (bottom - start_y) / dy
                entry_normal_y = -1
            elif dy < 0:
                entry_y, exit_y = (bottom - start_y) / dy, (top - start_y) / dy
                entry_normal_y = 1
            else:
                if not top <= start_y <= bottom:
                    return
                entry_y, exit_y = float("-inf"), float("inf")
                entry_normal_y = 0

            impact_time = max(entry_x, entry_y)
            if (impact_time > min(exit_x, exit_y)
                    or impact_time < 0 or impact_time > 1):
                return

            if entry_x > entry_y:
                normal_x = entry_normal_x
            else:
                normal_y = entry_normal_y

        if dx * normal_x + dy * normal_y >= 0:
            return

        center_x = start_x + dx * impact_time
        center_y = start_y + dy * impact_time
        if normal_x < 0:
            current.x = post.rect.left - current.width
            current.y = round(center_y - current.height / 2)
        elif normal_x > 0:
            current.x = post.rect.right
            current.y = round(center_y - current.height / 2)
        elif normal_y < 0:
            current.x = round(center_x - current.width / 2)
            current.y = post.rect.top - current.height
        else:
            current.x = round(center_x - current.width / 2)
            current.y = post.rect.bottom

        if normal_x:
            self.ball.post_top_stuck_frames = 0
            self.ball.angle = -self.ball.angle
            self.ball.velocity *= Sprite_Physics.elasticity
        elif normal_y < 0:
            self.ball.angle = math.pi - self.ball.angle
            self.ball.velocity *= Sprite_Physics.elasticity
            if abs(math.sin(self.ball.angle) * self.ball.velocity) <= 0.5:
                self.ball.post_top_stuck_frames += 1
            else:
                self.ball.post_top_stuck_frames = 0

            if self.ball.post_top_stuck_frames >= 8:
                self.ball.rect.x = (
                    post.rect.right + 1
                    if post is self.postOne
                    else post.rect.left - current.width - 1
                )
                self.ball.angle = (
                    3 * math.pi / 4
                    if post is self.postOne
                    else 5 * math.pi / 4
                )
                self.ball.post_top_stuck_frames = 0
                if self.ball.velocity < 1:
                    self.ball.velocity = 1
        else:
            self.ball.post_top_stuck_frames = 0
            self.ball.angle = math.pi - self.ball.angle
            self.ball.velocity *= Sprite_Physics.elasticity

    def checkCollisionPostOne(self):
        self._checkCollisionPost(self.postOne)

    def checkCollisionPostTwo(self):
        self._checkCollisionPost(self.postTwo)

    def checkGoalLeft(self):
        if self.ball.rect.colliderect(self.goalOne) and abs(self.ball.rect.right - self.goalOne.rect.right) < self.ball.velocity:
            if not self.scored:
                self.scored = True
                self.score[1] += 1
                self.control = False
                self.playerOne.change_state("lost")
                self.playerTwo.change_state("won")
                self.goal_time = time.perf_counter()

    def checkGoalRight(self):
        if self.ball.rect.colliderect(self.goalTwo) and abs(self.ball.rect.left - self.goalTwo.rect.left) < self.ball.velocity:
            if not self.scored:
                self.scored = True
                self.score[0] += 1
                self.control = False
                self.playerOne.change_state("won")
                self.playerTwo.change_state("lost")
                self.goal_time = time.perf_counter()

    def checkLeftBounds(self, sprite):
        if sprite.rect.x > sprite.velocity:
            return True

        return False

    def checkRightBounds(self, sprite):
        if sprite.rect.x < self.screen.get_width() - sprite.velocity - sprite.rect.width:
            return True

        return False

    def resolvePlayerCollision(self, previous_player_one_rect, previous_player_two_rect):
        collisions = (
            (self.playerOne, self.playerTwo, previous_player_one_rect, previous_player_two_rect),
            (self.playerTwo, self.playerOne, previous_player_two_rect, previous_player_one_rect),
        )

        for player, other, previous_rect, previous_other_rect in collisions:
            horizontal_overlap = (
                player.rect.right > other.rect.left
                and player.rect.left < other.rect.right
            )
            supported_by_player = (
                horizontal_overlap and player.rect.bottom == other.rect.top
            )
            was_supported_by_player = (
                previous_rect.right > previous_other_rect.left
                and previous_rect.left < previous_other_rect.right
                and previous_rect.bottom == previous_other_rect.top
            )

            if was_supported_by_player and not player.isJumping and horizontal_overlap:
                player.rect.bottom = other.rect.top
                player.fall_velocity = 0
                player.isFalling = False
                supported_by_player = True

            if not player.isJumping and player.rect.bottom < self.lower_bounds:
                if supported_by_player:
                    player.fall_velocity = 0
                    player.isFalling = False
                else:
                    player.isFalling = True
                    player.fall_velocity = min(
                        player.fall_velocity + self.scale_y, 20 * self.scale_y)
                    player.rect.y += round(player.fall_velocity)

        for player, other, previous_rect, previous_other_rect in collisions:
            if not player.rect.colliderect(other.rect):
                continue

            if (player.rect.top > previous_rect.top
                    and previous_rect.bottom <= previous_other_rect.top
                    and player.rect.bottom >= other.rect.top):
                player.rect.bottom = other.rect.top
                player.isJumping = False
                player.currentJumpCount = player.jumpCount
                player.jump_force = 0
                player.fall_velocity = 0
                player.isFalling = False
            elif (player.rect.top < previous_rect.top
                    and previous_rect.top >= previous_other_rect.bottom
                    and player.rect.top <= other.rect.bottom):
                player.rect.top = other.rect.bottom
                player.currentJumpCount = -player.jumpCount
                player.jump_force = 0

        for player in (self.playerOne, self.playerTwo):
            if player.rect.bottom >= self.lower_bounds:
                player.rect.bottom = self.lower_bounds
                player.fall_velocity = 0
                player.isFalling = False
                if player.isJumping and player.currentJumpCount < 0:
                    player.isJumping = False
                    player.currentJumpCount = player.jumpCount
                    player.jump_force = 0

    def goal_animation(self):
        if not self.scored:
            return

        if time.perf_counter() - self.goal_time >= 5:
            self.scored = False
            self.control = True
            self.playerOne.change_state("default")
            self.playerTwo.change_state("default")
            self.goal_time = None
            self.ball.rect.x = self.ball_start_pos[0]
            self.ball.rect.y = self.ball_start_pos[1]
            self.ball.init_ball()
            self.ball.previous_rect = self.ball.rect.copy()

            self.playerOne.rect.x = self.player_one_startPos[0]
            self.playerOne.rect.y = self.player_one_startPos[1]

            self.playerTwo.rect.x = self.player_two_startPos[0]
            self.playerTwo.rect.y = self.player_two_startPos[1]

    def display_score(self):
        self.score_text = self.my_font.render(f"{self.score[0]} : {self.score[1]}", True, (0, 0, 255))
        self.screen.blit(self.score_text, (round(845 * self.scale_x), round(20 * self.scale_y)))

    def update_foot(self, player, foot):
        if player.player_side == "left":
            foot.rect.x = player.rect.x + self.left_foot_offset_X
            foot.rect.y = player.rect.y + self.left_foot_offset_Y

        else:
            foot.rect.x = player.rect.x - self.right_foot_offset_X
            foot.rect.y = player.rect.y + self.right_foot_offset_Y


        # if self.kick_left is True:
        #     self.footOne.rect.x += 50
        #     self.footOne.rect.y += 50
        # else:
        #     self.footOne.rect.x -= 50
        #     self.footOne.rect.y -= 50
        #
        # if self.kick_right is True:
        #     self.footTwo.rect.x -= 50
        #     self.footTwo.rect.y += 50
        # else:
        #     self.footTwo.rect.x += 50
        #     self.footTwo.rect.y -= 50

    def check_ball_speed(self):
        if self.ball.velocity > self.ball.speed_threshold:
            self.ball.make_angry()
        else:
            self.ball.make_happy()

    def run_offline(self):
        # Add game loop if needed

        # player one
        a_down = False
        d_down = False
        kick_left = False

        # player two
        left_down = False
        right_down = False
        kick_right = False

        while True:
            pygame.time.delay(20)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    # sys.exit()
                elif event.type == pygame.KEYDOWN and self.control:
                    if event.key == pygame.K_LEFT:
                        left_down = True

                    elif event.key == pygame.K_RIGHT:
                        right_down = True

                    elif event.key == pygame.K_p:
                        kick_right = True

                    elif event.key == pygame.K_a:
                        a_down = True

                    elif event.key == pygame.K_d:
                        d_down = True

                    elif event.key == pygame.K_SPACE:
                        kick_left = True

                elif event.type == pygame.KEYUP:
                    if event.key == pygame.K_LEFT:
                        left_down = False

                    elif event.key == pygame.K_RIGHT:
                        right_down = False

                    elif event.key == pygame.K_p:
                        kick_right = False

                    elif event.key == pygame.K_a:
                        a_down = False

                    elif event.key == pygame.K_d:
                        d_down = False

                    elif event.key == pygame.K_SPACE:
                        kick_left = False

            if True:
                if left_down and not right_down:
                    if self.checkLeftBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midright):
                        if self.playerTwo.velocity >= -self.playerTwo.MAX_VELOCITY:
                            self.playerTwo.velocity -= self.playerTwo.acceleration
                        self.playerTwo.move()
                else:
                    if self.checkLeftBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midright):
                        if self.playerTwo.velocity < 0:
                            self.playerTwo.velocity += self.playerTwo.acceleration
                            self.playerTwo.move()

                if right_down and not left_down:
                    if self.checkRightBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midleft):
                        if self.playerTwo.velocity <= self.playerTwo.MAX_VELOCITY:
                            self.playerTwo.velocity += self.playerTwo.acceleration
                        self.playerTwo.move()
                else:
                    if self.checkRightBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midleft):
                        if self.playerTwo.velocity > 0:
                            self.playerTwo.velocity -= self.playerTwo.acceleration
                            self.playerTwo.move()

                if a_down and not d_down:
                    if self.checkLeftBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midright):
                        if self.playerOne.velocity >= -self.playerOne.MAX_VELOCITY:
                            self.playerOne.velocity -= self.playerOne.acceleration
                        self.playerOne.move()
                else:
                    if self.checkLeftBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midright):
                        if self.playerOne.velocity < 0:
                            self.playerOne.velocity += self.playerOne.acceleration
                            self.playerOne.move()

                if d_down and not a_down:
                    if self.checkRightBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midleft):
                        if self.playerOne.velocity <= self.playerOne.MAX_VELOCITY:
                            self.playerOne.velocity += self.playerOne.acceleration
                        self.playerOne.move()
                else:
                    if self.checkRightBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midleft):
                        if self.playerOne.velocity > 0:
                            self.playerOne.velocity -= self.playerOne.acceleration
                            self.playerOne.move()

                if kick_right and self.footTwo.foot_angle < self.footTwo.MAX_FOOT_ANGLE:
                    self.right_foot_offset_Y -= 10 # 4 domyślnie
                    self.right_foot_offset_X += 0.5
                    self.footTwo.kick_right_foot()
                else:
                    if self.footTwo.foot_angle > 0:
                        self.footTwo.foot_angle -= self.footTwo.FOOT_ANGLE_VELOCITY
                        self.right_foot_offset_Y += 10 # 4 domyślnie
                        self.right_foot_offset_X -= 0.5
                        self.footTwo.rotate_foot()

                if kick_left and self.footOne.foot_angle > -self.footOne.MAX_FOOT_ANGLE:
                    self.left_foot_offset_Y -= 10 # 4 domyślnie
                    self.left_foot_offset_X += 7.5
                    self.footOne.kick_left_foot()
                else:
                    if self.footOne.foot_angle < 0:
                        self.footOne.foot_angle += self.footOne.FOOT_ANGLE_VELOCITY
                        self.left_foot_offset_Y += 10 # 4 domyślnie
                        self.left_foot_offset_X -= 7.5
                        self.footOne.rotate_foot()

            #print(self.footOne.foot_angle)

            #print(self.playerOne.velocity)
            #print(self.playerTwo.velocity)

            previous_player_one_rect = self.playerOne.rect.copy()
            previous_player_two_rect = self.playerTwo.rect.copy()
            keys = pygame.key.get_pressed()

            if self.playerTwo.isJumping:
                self.playerTwo.jump()
            elif not self.playerTwo.isFalling:
                if keys[pygame.K_UP]:
                    self.playerTwo.isJumping = True

            if self.playerOne.isJumping:
                self.playerOne.jump()
            elif not self.playerOne.isFalling:
                if keys[pygame.K_w]:
                    self.playerOne.isJumping = True

            self.resolvePlayerCollision(previous_player_one_rect, previous_player_two_rect)
            self.checkCollisionPlayer(self.ball, self.playerOne)
            self.checkCollisionPlayer(self.ball, self.playerTwo)
            self.checkCollisionPostTwo()
            self.checkCollisionPostOne()
            self.checkGoalLeft()
            self.checkGoalRight()
            self.update_foot(self.playerOne, self.footOne)
            self.update_foot(self.playerTwo, self.footTwo)
            self.checkCollisionFoot(self.ball, self.footOne, self.playerOne)
            self.checkCollisionFoot(self.ball, self.footTwo, self.playerTwo)
            self.check_ball_speed()
            self.goal_animation()

            self.ball.bounce(self.screen, self.lower_bounds)
            self.ball.move()
            self.display_score()

            # Update the display
            self.refresh()
            pygame.display.update()

    def run_online_host(self):
        # Add game loop if needed

        a_down = False
        d_down = False
        kick_left = False

        # startujemy tu server
        # dodajemy klientów, którzy są threadami, na każdym threadzie są while, które słuchają event.keyów
        # te event keye są w pętli głównej servera nasłuchiwane
        # jak zrobić w tym wypadku wyświetlanie całej gry u klientów???

        while True:
            pygame.time.delay(20)
            self._apply_latest_client_input()

            # even handling for server-client side (player one)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    # sys.exit()
                elif event.type == pygame.KEYDOWN and self.control:

                    if event.key == pygame.K_a:
                        a_down = True

                    elif event.key == pygame.K_d:
                        d_down = True

                    elif event.key == pygame.K_SPACE:
                        kick_left = True

                elif event.type == pygame.KEYUP:

                    if event.key == pygame.K_a:
                        a_down = False

                    elif event.key == pygame.K_d:
                        d_down = False

                    elif event.key == pygame.K_SPACE:
                        kick_left = False

            if True:
                if self.left_down and not self.right_down:
                    if self.checkLeftBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midright):
                        if self.playerTwo.velocity >= -self.playerTwo.MAX_VELOCITY:
                            self.playerTwo.velocity -= self.playerTwo.acceleration
                        self.playerTwo.move()
                else:
                    if self.checkLeftBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midright):
                        if self.playerTwo.velocity < 0:
                            self.playerTwo.velocity += self.playerTwo.acceleration
                            self.playerTwo.move()

                if self.right_down and not self.left_down:
                    if self.checkRightBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midleft):
                        if self.playerTwo.velocity <= self.playerTwo.MAX_VELOCITY:
                            self.playerTwo.velocity += self.playerTwo.acceleration
                        self.playerTwo.move()
                else:
                    if self.checkRightBounds(self.playerTwo) and not self.playerTwo.rect.collidepoint(
                            self.playerOne.rect.midleft):
                        if self.playerTwo.velocity > 0:
                            self.playerTwo.velocity -= self.playerTwo.acceleration
                            self.playerTwo.move()

                if a_down and not d_down:
                    if self.checkLeftBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midright):
                        if self.playerOne.velocity >= -self.playerOne.MAX_VELOCITY:
                            self.playerOne.velocity -= self.playerOne.acceleration
                        self.playerOne.move()
                else:
                    if self.checkLeftBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midright):
                        if self.playerOne.velocity < 0:
                            self.playerOne.velocity += self.playerOne.acceleration
                            self.playerOne.move()

                if d_down and not a_down:
                    if self.checkRightBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midleft):
                        if self.playerOne.velocity <= self.playerOne.MAX_VELOCITY:
                            self.playerOne.velocity += self.playerOne.acceleration
                        self.playerOne.move()
                else:
                    if self.checkRightBounds(self.playerOne) and not self.playerOne.rect.collidepoint(
                            self.playerTwo.rect.midleft):
                        if self.playerOne.velocity > 0:
                            self.playerOne.velocity -= self.playerOne.acceleration
                            self.playerOne.move()

                if self.kick_right and self.footTwo.foot_angle < self.footTwo.MAX_FOOT_ANGLE:
                    self.right_foot_offset_Y -= 10  # 4 domyślnie
                    self.right_foot_offset_X += 0.5
                    self.footTwo.kick_right_foot()
                else:
                    if self.footTwo.foot_angle > 0:
                        self.footTwo.foot_angle -= self.footTwo.FOOT_ANGLE_VELOCITY
                        self.right_foot_offset_Y += 10  # 4 domyślnie
                        self.right_foot_offset_X -= 0.5
                        self.footTwo.rotate_foot()

                if kick_left and self.footOne.foot_angle > -self.footOne.MAX_FOOT_ANGLE:
                    self.left_foot_offset_Y -= 10  # 4 domyślnie
                    self.left_foot_offset_X += 7.5
                    self.footOne.kick_left_foot()
                else:
                    if self.footOne.foot_angle < 0:
                        self.footOne.foot_angle += self.footOne.FOOT_ANGLE_VELOCITY
                        self.left_foot_offset_Y += 10  # 4 domyślnie
                        self.left_foot_offset_X -= 7.5
                        self.footOne.rotate_foot()

            # print(self.footOne.foot_angle)

            # print(self.playerOne.velocity)
            # print(self.playerTwo.velocity)

            previous_player_one_rect = self.playerOne.rect.copy()
            previous_player_two_rect = self.playerTwo.rect.copy()
            keys = pygame.key.get_pressed()

            if self.playerTwo.isJumping:
                self.playerTwo.jump()
            elif not self.playerTwo.isFalling:
                if self.player_two_jump_pressed:
                    self.playerTwo.isJumping = True

            if self.playerOne.isJumping:
                self.playerOne.jump()
            elif not self.playerOne.isFalling:
                if keys[pygame.K_w]:
                    self.playerOne.isJumping = True

            self.resolvePlayerCollision(previous_player_one_rect, previous_player_two_rect)
            self.checkCollisionPlayer(self.ball, self.playerOne)
            self.checkCollisionPlayer(self.ball, self.playerTwo)
            self.checkCollisionPostTwo()
            self.checkCollisionPostOne()
            self.checkGoalLeft()
            self.checkGoalRight()
            self.update_foot(self.playerOne, self.footOne)
            self.update_foot(self.playerTwo, self.footTwo)
            self.checkCollisionFoot(self.ball, self.footOne, self.playerOne)
            self.checkCollisionFoot(self.ball, self.footTwo, self.playerTwo)
            self.check_ball_speed()
            self.goal_animation()

            self.ball.bounce(self.screen, self.lower_bounds)
            self.ball.move()
            self.display_score()

            # Update the display
            self.refresh()
            pygame.display.update()
            self._publish_host_state()

    def run_online_client(self):

        self.left_down = False
        self.right_down = False
        self.kick_right = False
        self.player_two_jump_pressed = False

        while True:
            pygame.time.delay(20)

            # even handling for server-client side (player one)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    # sys.exit()
                elif event.type == pygame.KEYDOWN and self.control:

                    if event.key == pygame.K_LEFT:
                        self.left_down = True

                    elif event.key == pygame.K_RIGHT:
                        self.right_down = True

                    elif event.key == pygame.K_UP:
                        self.player_two_jump_pressed = True

                    elif event.key == pygame.K_p:
                        self.kick_right = True

                elif event.type == pygame.KEYUP:

                    if event.key == pygame.K_LEFT:
                        self.left_down = False

                    elif event.key == pygame.K_RIGHT:
                        self.right_down = False

                    elif event.key == pygame.K_UP:
                        self.player_two_jump_pressed = False

                    elif event.key == pygame.K_p:
                        self.kick_right = False

            latest_state = self._get_latest(self.client_state_queue)
            if latest_state is not None:
                self.apply_network_state(latest_state)

            self.display_score()
            self.refresh()

    def refresh(self):
        self.screen.blit(self.background, (0, 0))
        self.ball.draw_ball(self.screen)
        self.playerOne.draw_player(self.screen)
        self.footOne.draw_foot(self.screen)
        self.playerTwo.draw_player(self.screen)
        self.footTwo.draw_foot(self.screen)
        self.postOne.draw_post(self.screen)
        self.postTwo.draw_post(self.screen)
        self.goalOne.draw_goal(self.screen)
        self.goalTwo.draw_goal(self.screen)
        self.display_score()
        pygame.display.flip()

    def run_client_thread(self):
        server_addr = '25.21.150.251' # Chuktor
        port = 5555

        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.connect((server_addr, port))
        client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

        def receive_states():
            with client_socket.makefile('rb') as connection:
                while True:
                    data_from_server = connection.readline()
                    if not data_from_server:
                        break

                    server_data = json.loads(data_from_server.decode('utf-8'))
                    self._put_latest(self.client_state_queue, server_data)

            self.network_stopped.set()

        receiver = Thread(target=receive_states, daemon=True)
        receiver.start()

        try:
            while not self.network_stopped.is_set():
                data_to_send = {'left_pressed': self.left_down,
                                'right_pressed': self.right_down,
                                'up_pressed': self.player_two_jump_pressed,
                                'kick_pressed': self.kick_right}

                client_socket.sendall(json.dumps(data_to_send).encode('utf-8') + b'\n')
                time.sleep(0.02)
        finally:
            client_socket.close()
            self.network_stopped.set()

    def get_network_state(self):
        return {'ball_x': self.ball.rect.x,
                'ball_y': self.ball.rect.y,
                'ball_angle': self.ball.angle,
                'ball_angry': self.ball.is_angry,
                'player_one_x': self.playerOne.rect.x,
                'player_one_y': self.playerOne.rect.y,
                'player_one_state': self.playerOne.current_state,
                'foot_one_x': self.footOne.rect.x,
                'foot_one_y': self.footOne.rect.y,
                'foot_one_angle': self.footOne.foot_angle,
                'player_two_x': self.playerTwo.rect.x,
                'player_two_y': self.playerTwo.rect.y,
                'player_two_state': self.playerTwo.current_state,
                'foot_two_x': self.footTwo.rect.x,
                'foot_two_y': self.footTwo.rect.y,
                'foot_two_angle': self.footTwo.foot_angle,
                'score': self.score,
                'control': self.control}

    def apply_network_state(self, state):
        self.ball.rect.x = state['ball_x']
        self.ball.rect.y = state['ball_y']
        self.ball.previous_rect = self.ball.rect.copy()
        self.ball.angle = state['ball_angle']
        if state['ball_angry']:
            self.ball.make_angry()
        else:
            self.ball.make_happy()

        self.playerOne.rect.x = state['player_one_x']
        self.playerOne.rect.y = state['player_one_y']
        if self.playerOne.current_state != state['player_one_state']:
            self.playerOne.change_state(state['player_one_state'])

        if self.footOne.foot_angle != state['foot_one_angle']:
            self.footOne.foot_angle = state['foot_one_angle']
            self.footOne.rotate_foot()
        self.footOne.rect.x = state['foot_one_x']
        self.footOne.rect.y = state['foot_one_y']

        self.playerTwo.rect.x = state['player_two_x']
        self.playerTwo.rect.y = state['player_two_y']
        if self.playerTwo.current_state != state['player_two_state']:
            self.playerTwo.change_state(state['player_two_state'])

        if self.footTwo.foot_angle != state['foot_two_angle']:
            self.footTwo.foot_angle = state['foot_two_angle']
            self.footTwo.rotate_foot()
        self.footTwo.rect.x = state['foot_two_x']
        self.footTwo.rect.y = state['foot_two_y']

        self.score = state['score']
        self.control = state['control']

    @staticmethod
    def _put_latest(target_queue, value):
        try:
            target_queue.put_nowait(value)
        except queue.Full:
            try:
                target_queue.get_nowait()
            except queue.Empty:
                pass
            target_queue.put_nowait(value)

    @staticmethod
    def _get_latest(source_queue):
        try:
            return source_queue.get_nowait()
        except queue.Empty:
            return None

    def _apply_latest_client_input(self):
        client_data = self._get_latest(self.client_input_queue)
        if client_data is None:
            return

        self.left_down = client_data['left_pressed']
        self.right_down = client_data['right_pressed']
        self.kick_right = client_data['kick_pressed']
        self.player_two_jump_pressed = client_data['up_pressed']

    def _publish_host_state(self):
        self._put_latest(self.host_state_queue, self.get_network_state())

    def run_server_thread(self):
        server = '0.0.0.0' # Chuktor
        port = 5555

        print("run_server_thread STARTED!!!!")

        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.bind((server, port))

        server_socket.listen(1)
        print("Waiting for a connection, Server Started")

        # connection is an object representing what is connected
        connection, address = server_socket.accept()
        print("Connected to: ", address)
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

        def receive_inputs():
            with connection.makefile('rb') as connection_stream:
                while True:
                    data_from_client = connection_stream.readline()
                    if not data_from_client:
                        break

                    client_data = json.loads(data_from_client.decode('utf-8'))
                    self._put_latest(self.client_input_queue, client_data)

            self.network_stopped.set()

        receiver = Thread(target=receive_inputs, daemon=True)
        receiver.start()

        try:
            while not self.network_stopped.is_set():
                try:
                    data_to_send = self.host_state_queue.get(timeout=0.1)
                except queue.Empty:
                    continue

                connection.sendall(json.dumps(data_to_send).encode('utf-8') + b'\n')
        finally:
            connection.close()
            server_socket.close()
            self.network_stopped.set()
