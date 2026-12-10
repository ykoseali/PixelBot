import rclpy
from rclpy.node import Node

from std_msgs.msg import Float32

from pixelbot_msgs.srv import DisplayEmotion

import time
import pygame
from pygame.locals import *
import numpy as np
import random

from ament_index_python import get_package_share_directory


class Display(Node):

    # DEFINE
    WHITE = (255, 255, 255)

    def __init__(self):
        super().__init__('pixelbot_display_node')

        # Initialize Pygame
        pygame.init()

        # Create Pygame window
        self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)

        # Do not show computer mouse
        pygame.mouse.set_visible(False)

        # Defines
        self.FPS = 60.0
        self.ANIMATION_INTERVAL = 3
        self.WIDTH, self.HEIGHT = self.window.get_size()
        self.RIGHT_EYE_CENTER_X = 0.25*self.WIDTH
        self.LEFT_EYE_CENTER_X = 0.75*self.WIDTH
        self.EYES_CENTER_Y = 0.5*self.HEIGHT
        self.RIGHT_EYE_CENTER = (self.RIGHT_EYE_CENTER_X, self.EYES_CENTER_Y)
        self.LEFT_EYE_CENTER = (self.LEFT_EYE_CENTER_X, self.EYES_CENTER_Y)
        self.EYE_RADIUS = 0.75*self.HEIGHT
        # Widest an eye can be while leaving a gap between the two eyes
        self.MAX_EYE_WIDTH = 0.46*self.WIDTH
        self.PROCESSING_STATE_INTERVAL = 2

        self.BLINKING_ANIMATION_EYES_HEIGHT = np.concatenate((np.linspace(self.EYE_RADIUS, 0, num=10),
                                                              np.linspace(0, self.EYE_RADIUS, num=10)))

        self.SURPRISED_ANIMATION_EYES_RADIUS = np.concatenate((np.linspace(self.EYE_RADIUS, 0.45*self.HEIGHT, num=10),
                                                               np.linspace(0.45*self.HEIGHT, 0.85*self.HEIGHT, num=10),
                                                               np.full(150, 0.85*self.HEIGHT),
                                                               np.linspace(0.85*self.HEIGHT, self.EYE_RADIUS, num=30)))

        self.SLIDING_ELLIPSE_POSITION = np.concatenate((np.linspace(-0.1*self.HEIGHT, 0.3*self.HEIGHT, num=30),
                                                        np.full(150, 0.3*self.HEIGHT),
                                                        np.linspace(0.3*self.HEIGHT, -0.1*self.HEIGHT, num=30)))

        self.SLIDING_RECT_POSITION = np.concatenate((np.linspace(-0.2*self.HEIGHT, 0.2*self.HEIGHT, num=20),
                                                     np.full(150, 0.2*self.HEIGHT),
                                                     np.linspace(0.2*self.HEIGHT, -0.2*self.HEIGHT, num=30)))

        # --- Extra faces (love, stars, wink, laugh) ---
        self.HEART_COLOR = (230, 30, 80)
        self.STAR_COLOR = (255, 190, 0)

        # Love: heart eyes pop in, beat 7 times, then shrink away
        heartbeat = np.concatenate((np.linspace(1.0, 1.15, num=8), np.linspace(1.15, 1.0, num=12)))
        self.LOVE_ANIMATION_SCALE = np.concatenate((np.linspace(0.3, 1.0, num=15),
                                                    np.tile(heartbeat, 7),
                                                    np.linspace(1.0, 0.3, num=15)))

        # Stars: star eyes grow in while spinning, then shrink away
        self.STARS_ANIMATION_SCALE = np.concatenate((np.linspace(0.2, 1.0, num=20),
                                                     np.full(130, 1.0),
                                                     np.linspace(1.0, 0.2, num=20)))
        self.STARS_ANIMATION_ANGLE = np.linspace(0, 2*np.pi, num=len(self.STARS_ANIMATION_SCALE))

        # Wink: one eye closes, stays closed, then reopens
        self.WINK_ANIMATION_EYE_HEIGHT = np.concatenate((np.linspace(self.EYE_RADIUS, 0, num=8),
                                                         np.full(70, 0.0),
                                                         np.linspace(0, self.EYE_RADIUS, num=8)))

        # Laugh: closed smiling eyes (^ ^) bouncing up and down
        self.LAUGH_ANIMATION_OFFSET = 0.06*self.HEIGHT*np.abs(np.sin(np.linspace(0, 6*np.pi, num=150)))

        self.ANIMATION_LENGTHS = {"blinking": len(self.BLINKING_ANIMATION_EYES_HEIGHT),
                                  "surprise": len(self.SURPRISED_ANIMATION_EYES_RADIUS),
                                  "happy": len(self.SLIDING_ELLIPSE_POSITION),
                                  "sad": len(self.SLIDING_ELLIPSE_POSITION),
                                  "angry": len(self.SLIDING_RECT_POSITION),
                                  "love": len(self.LOVE_ANIMATION_SCALE),
                                  "stars": len(self.STARS_ANIMATION_SCALE),
                                  "wink": len(self.WINK_ANIMATION_EYE_HEIGHT),
                                  "laugh": len(self.LAUGH_ANIMATION_OFFSET)}

        self.AVAILABLE_EMOTIONS = ["surprise", "happy", "sad", "angry", "love", "stars", "wink", "laugh"]

        # --- Breathing mode ---
        # While a breath level is streamed on the eyes_breathing topic
        # (0.0 = lungs empty, 1.0 = lungs full), the eyes swell like balloons
        # on the way in, shrink on the way out, and the screen glows softly at
        # the top of each breath. When the stream stops, the eyes settle back
        # to normal and the usual blinking and emotions resume.
        # Eye size with empty lungs, and with full lungs (as big as fits, with
        # a small gap between the eyes), where 1.0 is the normal size
        self.BREATHING_EMPTY_SCALE = 0.5
        self.BREATHING_FULL_SCALE = min(0.85*self.HEIGHT, self.MAX_EYE_WIDTH)/self.EYE_RADIUS
        # Background colour with full lungs (white with empty lungs)
        self.BREATHING_GLOW_COLOR = (200, 230, 255)
        # How fast the eyes follow the breath, and how long without a breath
        # level (s) before leaving breathing mode (long enough to ride out a
        # short hiccup of the node sending the levels)
        self.BREATHING_FOLLOW_SPEED = 6.0
        self.BREATHING_TIMEOUT = 1.0

        self.breath_level = 0.0
        self.last_breath_time = -1.0e9
        self.breathing_on_screen = False
        self.breath_scale = 1.0
        self.breath_glow = 0.0
        self.breath_blink_frame = -1
        self.next_breath_blink = 0.0
        self.last_frame_time = time.monotonic()

        # General purpose variables
        self.should_display = True
        self.animation_running = False
        self.current_emotion = "blinking"
        self.desired_emotion = "blinking"
        self.counter_animation_frame = 0
        self.start_time_animation = time.time()

        # Timer callback for the display
        timer_period = 1.0 / self.FPS # 60 fps
        self.timer = self.create_timer(timer_period, self.timer_callback)

        # Service to perform desired emotion
        self.emotion_srv = self.create_service(DisplayEmotion, 'display_emotion', self.emotion_callback)

        # Subscription to the breath level, for the breathing eyes
        self.breathing_subscriber = self.create_subscription(
            Float32, 'eyes_breathing', self.breathing_callback, 10)

        # Initial image on window
        self.window.fill("white")
    
        self.right_eye = pygame.Rect(0, 0, 0, 0)
        self.left_eye = pygame.Rect(0, 0, 0, 0)
        
        self.right_eye.size = (self.EYE_RADIUS, self.EYE_RADIUS)
        self.left_eye.size = (self.EYE_RADIUS, self.EYE_RADIUS)
        
        self.right_eye.center = self.RIGHT_EYE_CENTER
        self.left_eye.center = self.LEFT_EYE_CENTER
        
        pygame.draw.ellipse(self.window, "black", self.right_eye)
        pygame.draw.ellipse(self.window, "black", self.left_eye)

        pygame.display.flip()

    def time_until_next_blink_refractory(self, mean_interval_s=4.0, t_min=0.25):
        """
        Returns the time (in seconds) until the next blink.
        Ensures a minimum spacing t_min (physiological refractory period).
        The remaining time is exponential with adjusted mean.
        """

        # Adjust rate so that mean total interval = mean_interval_s
        lam = 1.0 / max((mean_interval_s - t_min), 0.001)

        return t_min + random.expovariate(lam)

    def blinking(self):
        """
        Blinking animation.

        :param window: The Pygame window to draw on.
        :param counter_animation_frame: Counter keeping track of the animation frame.
        :param right_eye: Pygame Rect object representing the right eye.
        :param left_eye: Pygame Rect object representing the left eye.
        """

        self.right_eye.size = self.EYE_RADIUS, self.BLINKING_ANIMATION_EYES_HEIGHT[self.counter_animation_frame]
        self.left_eye.size = self.EYE_RADIUS, self.BLINKING_ANIMATION_EYES_HEIGHT[self.counter_animation_frame]

        self.right_eye.center = self.RIGHT_EYE_CENTER
        self.left_eye.center = self.LEFT_EYE_CENTER

        pygame.draw.ellipse(self.window, "black", self.right_eye)
        pygame.draw.ellipse(self.window, "black", self.left_eye)

    def surprised(self):
        """
        Surprised animation.

        :param window: The Pygame window to draw on.
        :param counter_animation_frame: Counter keeping track of the animation frame.
        :param right_eye: Pygame Rect object representing the right eye.
        :param left_eye: Pygame Rect object representing the left eye.
        """

        # Eyes too big for the screen's width stretch taller instead of
        # wider, so they never touch each other
        size = self.SURPRISED_ANIMATION_EYES_RADIUS[self.counter_animation_frame]
        self.right_eye.size = min(size, self.MAX_EYE_WIDTH), size
        self.left_eye.size = min(size, self.MAX_EYE_WIDTH), size

        self.right_eye.center = self.RIGHT_EYE_CENTER
        self.left_eye.center = self.LEFT_EYE_CENTER

        pygame.draw.ellipse(self.window, "black", self.right_eye)
        pygame.draw.ellipse(self.window, "black", self.left_eye)

    def happy_sad(self, sadness=True):
        """
        Happiness/Sadness animation.

        :param window: The Pygame window to draw on.
        :param counter_animation_frame: Counter keeping track of the animation frame.
        :param right_eye: Pygame Rect object representing the right eye.
        :param left_eye: Pygame Rect object representing the left eye.
        :param sadness: Boolean to choose between the sadness or happiness emotion.
        """

        # Draw round eyes
        self.right_eye.size = (self.EYE_RADIUS, self.EYE_RADIUS)
        self.left_eye.size = (self.EYE_RADIUS, self.EYE_RADIUS)

        self.right_eye.center = self.RIGHT_EYE_CENTER
        self.left_eye.center = self.LEFT_EYE_CENTER

        pygame.draw.ellipse(self.window, "black", self.right_eye)
        pygame.draw.ellipse(self.window, "black", self.left_eye)

        # Draw the sliding white ellipse over the round eyes
        right_ellipse = pygame.Rect(0, 0, 0, 0)
        left_ellipse = pygame.Rect(0, 0, 0, 0)

        right_ellipse.size = (0.85*self.HEIGHT, 0.35*self.HEIGHT)
        left_ellipse.size = (0.85*self.HEIGHT, 0.35*self.HEIGHT)
        
        if sadness:
            right_ellipse.center = (self.RIGHT_EYE_CENTER_X, self.SLIDING_ELLIPSE_POSITION[self.counter_animation_frame])
            left_ellipse.center = (self.LEFT_EYE_CENTER_X, self.SLIDING_ELLIPSE_POSITION[self.counter_animation_frame])
        else:
            right_ellipse.center = (self.RIGHT_EYE_CENTER_X, self.HEIGHT - self.SLIDING_ELLIPSE_POSITION[self.counter_animation_frame])
            left_ellipse.center = (self.LEFT_EYE_CENTER_X, self.HEIGHT - self.SLIDING_ELLIPSE_POSITION[self.counter_animation_frame])

        pygame.draw.ellipse(self.window, "white", right_ellipse)
        pygame.draw.ellipse(self.window, "white", left_ellipse)

    def anger(self):
        """
        Anger animation.

        :param window: The Pygame window to draw on.
        :param counter_animation_frame: Counter keeping track of the animation frame.
        :param right_eye: Pygame Rect object representing the right eye.
        :param left_eye: Pygame Rect object representing the left eye.
        """

        # Draw round eyes
        self.right_eye.size = (self.EYE_RADIUS, self.EYE_RADIUS)
        self.left_eye.size = (self.EYE_RADIUS, self.EYE_RADIUS)

        self.right_eye.center = self.RIGHT_EYE_CENTER
        self.left_eye.center = self.LEFT_EYE_CENTER

        pygame.draw.ellipse(self.window, "black", self.right_eye)
        pygame.draw.ellipse(self.window, "black", self.left_eye)

        # Draw the sliding rotated white rectangle
        # Define a rectangular surface, its transparent colorkey and its color
        rect_surface = pygame.Surface((self.HEIGHT, 0.4*self.HEIGHT))
        rect_surface.set_colorkey("black")
        rect_surface.fill("white")

        # Rotate the rectangular surface
        rotation_angle = 20.0
        right_eye_rectangular_surface = pygame.transform.rotate(rect_surface, -rotation_angle)
        left_eye_rectangular_surface = pygame.transform.rotate(rect_surface, rotation_angle)

        # Define the center of the sliding rotated rectangular surfaces
        right_eye_rect = right_eye_rectangular_surface.get_rect()
        left_eye_rect = left_eye_rectangular_surface.get_rect()

        right_eye_rect.center = self.RIGHT_EYE_CENTER_X, self.SLIDING_RECT_POSITION[self.counter_animation_frame]
        left_eye_rect.center = self.LEFT_EYE_CENTER_X, self.SLIDING_RECT_POSITION[self.counter_animation_frame]

        # Draw the sliding rotated rectangular surfaces over the round eyes
        self.window.blit(right_eye_rectangular_surface, right_eye_rect)
        self.window.blit(left_eye_rectangular_surface, left_eye_rect)

    def round_eye(self, center, height=None):
        """
        Draw a normal round black eye, optionally squashed to a given height.
        """

        eye = pygame.Rect(0, 0, 0, 0)
        eye.size = (self.EYE_RADIUS, self.EYE_RADIUS if height is None else height)
        eye.center = center
        pygame.draw.ellipse(self.window, "black", eye)

    def closed_eye(self, center):
        """
        Draw a closed smiling eye shaped like an upside-down U (^).
        A black ellipse is partly covered by a wider white ellipse below it,
        leaving only the top arch visible.
        """

        eye = pygame.Rect(0, 0, 0, 0)
        eye.size = (self.EYE_RADIUS, 0.6*self.EYE_RADIUS)
        eye.center = center
        pygame.draw.ellipse(self.window, "black", eye)

        cover = pygame.Rect(0, 0, 0, 0)
        cover.size = (1.3*self.EYE_RADIUS, 0.6*self.EYE_RADIUS)
        cover.center = (center[0], center[1] + 0.15*self.EYE_RADIUS)

        # Only paint the white cover over this eye's half of the screen,
        # so it never erases part of the other eye
        self.window.set_clip(pygame.Rect(center[0] - 0.25*self.WIDTH, 0, 0.5*self.WIDTH, self.HEIGHT))
        pygame.draw.ellipse(self.window, "white", cover)
        self.window.set_clip(None)

    def heart_points(self, center, width):
        """
        Return the polygon points of a heart of the given width.
        """

        t = np.linspace(0, 2*np.pi, num=80)
        x = 16*np.sin(t)**3
        y = 13*np.cos(t) - 5*np.cos(2*t) - 2*np.cos(3*t) - np.cos(4*t)
        scale = width / 32.0

        # The raw heart spans y in [-17, 12]; shift it so it is centered
        return [(center[0] + scale*xi, center[1] - scale*(yi + 2.5)) for xi, yi in zip(x, y)]

    def star_points(self, center, outer_radius, angle):
        """
        Return the polygon points of a 5-pointed star rotated by angle (radians).
        """

        inner_radius = 0.45*outer_radius
        points = []
        for i in range(10):
            radius = outer_radius if i % 2 == 0 else inner_radius
            a = angle + i*np.pi/5 - np.pi/2
            points.append((center[0] + radius*np.cos(a), center[1] + radius*np.sin(a)))

        return points

    def love(self):
        """
        Love animation: beating red heart eyes.
        """

        width = 0.85*self.EYE_RADIUS*self.LOVE_ANIMATION_SCALE[self.counter_animation_frame]
        pygame.draw.polygon(self.window, self.HEART_COLOR, self.heart_points(self.RIGHT_EYE_CENTER, width))
        pygame.draw.polygon(self.window, self.HEART_COLOR, self.heart_points(self.LEFT_EYE_CENTER, width))

    def stars(self):
        """
        Excited animation: spinning golden star eyes.
        """

        radius = 0.48*self.EYE_RADIUS*self.STARS_ANIMATION_SCALE[self.counter_animation_frame]
        angle = self.STARS_ANIMATION_ANGLE[self.counter_animation_frame]

        # Eyes spin in opposite directions
        pygame.draw.polygon(self.window, self.STAR_COLOR, self.star_points(self.RIGHT_EYE_CENTER, radius, angle))
        pygame.draw.polygon(self.window, self.STAR_COLOR, self.star_points(self.LEFT_EYE_CENTER, radius, -angle))

    def wink(self):
        """
        Wink animation: the robot's left eye closes while the right eye stays open.
        """

        self.round_eye(self.RIGHT_EYE_CENTER)

        height = self.WINK_ANIMATION_EYE_HEIGHT[self.counter_animation_frame]
        if height > 0:
            self.round_eye(self.LEFT_EYE_CENTER, height)
        else:
            self.closed_eye(self.LEFT_EYE_CENTER)

    def laugh(self):
        """
        Laugh animation: both eyes closed and smiling (^ ^), bouncing.
        """

        offset = self.LAUGH_ANIMATION_OFFSET[self.counter_animation_frame]
        self.closed_eye((self.RIGHT_EYE_CENTER_X, self.EYES_CENTER_Y - offset))
        self.closed_eye((self.LEFT_EYE_CENTER_X, self.EYES_CENTER_Y - offset))

    def open_eyes(self):
        """Draw the resting face: two open round eyes."""
        self.window.fill('white')
        self.round_eye(self.RIGHT_EYE_CENTER)
        self.round_eye(self.LEFT_EYE_CENTER)

    def start_breathing(self, now):
        """
        Enter breathing mode, interrupting any running animation.

        A requested emotion stays queued and plays once breathing is over.
        """
        self.breathing_on_screen = True
        self.animation_running = False
        self.counter_animation_frame = 0
        self.current_emotion = 'blinking'
        self.breath_scale = 1.0
        self.breath_glow = 0.0
        self.breath_blink_frame = -1
        self.next_breath_blink = now + self.time_until_next_blink_refractory()

    def stop_breathing(self):
        """Leave breathing mode with normal open eyes, and resume blinking."""
        self.breathing_on_screen = False
        self.open_eyes()
        pygame.display.flip()
        self.start_time_animation = time.time()

    def breathing(self, now, dt):
        """
        Breathing animation, following the streamed breath level.

        The eyes grow and shrink with the breath and the background glows,
        with a blink now and then. When the stream stops, the eyes ease back
        to their normal size.

        :param now: Current time (time.monotonic()).
        :param dt: Time since the previous frame, in seconds.
        :return: False once the eyes are back to normal, True otherwise.
        """
        streaming = now - self.last_breath_time < self.BREATHING_TIMEOUT
        if streaming:
            target_scale = self.BREATHING_EMPTY_SCALE + \
                (self.BREATHING_FULL_SCALE - self.BREATHING_EMPTY_SCALE)*self.breath_level
            target_glow = self.breath_level
        else:
            target_scale, target_glow = 1.0, 0.0

        # Follow the target smoothly, whatever the rate of the incoming levels
        follow = min(1.0, dt*self.BREATHING_FOLLOW_SPEED)
        self.breath_scale += (target_scale - self.breath_scale)*follow
        self.breath_glow += (target_glow - self.breath_glow)*follow

        if not streaming and abs(self.breath_scale - 1.0) < 0.01 and self.breath_glow < 0.01:
            return False

        # Blink now and then, like when breathing normally
        if self.breath_blink_frame < 0 and now >= self.next_breath_blink:
            self.breath_blink_frame = 0
        openness = 1.0
        if self.breath_blink_frame >= 0:
            openness = self.BLINKING_ANIMATION_EYES_HEIGHT[self.breath_blink_frame]/self.EYE_RADIUS
            self.breath_blink_frame += 1
            if self.breath_blink_frame == len(self.BLINKING_ANIMATION_EYES_HEIGHT):
                self.breath_blink_frame = -1
                self.next_breath_blink = now + self.time_until_next_blink_refractory()

        glow = self.breath_glow
        self.window.fill([int(round(255 + (c - 255)*glow)) for c in self.BREATHING_GLOW_COLOR])

        size = self.EYE_RADIUS*self.breath_scale
        for center in (self.RIGHT_EYE_CENTER, self.LEFT_EYE_CENTER):
            eye = pygame.Rect(0, 0, 0, 0)
            eye.size = (size, size*openness)
            eye.center = center
            pygame.draw.ellipse(self.window, 'black', eye)

        return True


    def timer_callback(self):
        """
        Main loop of the display.
        """

        # Event catching
        for event in pygame.event.get():
            if event.type == KEYDOWN and event.key == K_ESCAPE:
                self.should_display = False

        now = time.monotonic()
        dt = now - self.last_frame_time
        self.last_frame_time = now

        # Breathing mode takes over the screen while a breath level is streamed
        if self.breathing_on_screen or now - self.last_breath_time < self.BREATHING_TIMEOUT:
            if not self.breathing_on_screen:
                self.start_breathing(now)
            if self.breathing(now, dt):
                pygame.display.flip()
                return
            self.stop_breathing()

        # Delay between each emotion animation:
        # Either time based or request based
        if self.animation_running == False and (time.time() - self.start_time_animation > self.ANIMATION_INTERVAL or self.desired_emotion != "blinking"):
            self.ANIMATION_INTERVAL = self.time_until_next_blink_refractory()
            self.animation_running = True
            self.current_emotion = self.desired_emotion
            self.desired_emotion = "blinking"
        
        # Animation drawing
        if self.animation_running:
            # Fill the window with a white background
            self.window.fill("white")
    
            # Draw the eyes with the desired emotion
            if self.current_emotion == "blinking":
                self.blinking()
            elif self.current_emotion == "surprise":
                self.surprised()
            elif self.current_emotion == "happy":
                self.happy_sad(sadness=False)
            elif self.current_emotion == "sad":
                self.happy_sad(sadness=True)
            elif self.current_emotion == "angry":
                self.anger()
            elif self.current_emotion == "love":
                self.love()
            elif self.current_emotion == "stars":
                self.stars()
            elif self.current_emotion == "wink":
                self.wink()
            elif self.current_emotion == "laugh":
                self.laugh()
    
            # Update the frame counter and check for end of animation
            self.counter_animation_frame += 1
            animation_lenght = self.ANIMATION_LENGTHS[self.current_emotion]
            if self.counter_animation_frame == animation_lenght:
                finished_emotion = self.current_emotion
                self.counter_animation_frame = 0
                self.animation_running = False

                # If no emotion request since the last request, go back to blinking
                # If emotion request since the last request, next emotion is the new requested emotion
                self.current_emotion = self.desired_emotion

                # Don't leave the last frame of a face (tiny hearts or stars,
                # closed eyes) on screen until the next blink: open the eyes
                if finished_emotion != 'blinking' and self.desired_emotion == 'blinking':
                    self.open_eyes()

                self.start_time_animation = time.time()

            pygame.display.flip()

    def emotion_callback(self, request, response):
        """
        Service handler allowing to perform a desired emotion.

        :param request: See DisplayEmotion service definition.
        :param response: See DisplayEmotion service definition.
        """

        if request.desired_emotion in self.AVAILABLE_EMOTIONS:
            self.desired_emotion = request.desired_emotion
            response.success = True
        else:
            self.get_logger().info("Error: requested emotion does not exist!")
            response.success = False

        return response

    def breathing_callback(self, msg):
        """
        Receive the current breath level for the breathing eyes.

        :param msg: Breath level, from 0.0 (lungs empty) to 1.0 (lungs full).
        """
        if np.isfinite(msg.data):
            self.breath_level = min(max(msg.data, 0.0), 1.0)
            self.last_breath_time = time.monotonic()

    def stop_pygame(self):
        """
        Stop Pygame.
        """

        pygame.quit()


def main(args=None):
    rclpy.init(args=args)

    display_node = Display()

    while rclpy.ok() and display_node.should_display:
        rclpy.spin_once(display_node)

    display_node.stop_pygame()

    display_node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
