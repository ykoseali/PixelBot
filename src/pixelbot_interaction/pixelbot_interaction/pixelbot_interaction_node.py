import random
import time

import rclpy
from rclpy.node import Node

from std_srvs.srv import Empty
from std_msgs.msg import UInt8MultiArray, String

from pixelbot_msgs.srv import DisplayEmotion, MotorsMovement


# ---------------------------------------------------------------------------
# EASY-TO-EDIT SETTINGS
# Change what PixelBot says here. One sentence is picked at random per press,
# and the same sentence is never said twice in a row.
# ---------------------------------------------------------------------------

# Left button: positive affirmations
AFFIRMATIONS = [
    "You are braver than you think!",
    "You make the world a better place just by being in it.",
    "You are kind, smart, and important.",
    "Mistakes help you learn. You are doing great!",
    "I believe in you!",
    "You can do hard things.",
    "Your ideas matter.",
    "Being yourself is your superpower!",
]

# Right button: encouragements said while PixelBot cheers with arms up high
ENCOURAGEMENTS = [
    "You've done so good, let's keep it up!",
    "Great job! Let's keep going!",
    "You're doing amazing, keep it up!",
    "Look how far you've come! Let's keep it up!",
]

# Eye animations used by each button. Options:
#   happy, sad, angry, surprise, love (heart eyes), stars (star eyes),
#   wink, laugh (closed ^ ^ eyes)
LEFT_BUTTON_EMOTION = "love"
RIGHT_BUTTON_EMOTION = "stars"

# Servo angles (0-180). 90 = arm hanging down / ear straight.
# The arm servos are mounted mirrored, so "up" is a high angle on the right
# arm and a low angle on the left arm. Adjust if your arms move the wrong way.
# 180 / 0 is as high as the servos go: lower these if the arms hit the body
# or the servos strain.
RIGHT_ARM_UP = 180
LEFT_ARM_UP = 0
# Where the arms dip to on each "pump" of the cheer
RIGHT_ARM_PUMP = 150
LEFT_ARM_PUMP = 30
ARM_REST = 90

# Batman ears (the two antenna servos): both flap between these two angles
EAR_WIGGLE_A = 115
EAR_WIGGLE_B = 65
EAR_REST = 90

# Cheer timing (seconds): a move every CHEER_STEP, for CHEER_DURATION in total.
# The ears flap on every step, the arms pump on every other step.
CHEER_STEP = 0.25
CHEER_DURATION = 3.0

# Button presses are ignored for this many seconds after a behaviour starts,
# so the robot finishes what it is doing before reacting again.
BUSY_COOLDOWN = 5.0

# ---------------------------------------------------------------------------


class Interaction(Node):

    # Index of each button in the buttons_state message: [right, left]
    RIGHT_BUTTON = 0
    LEFT_BUTTON = 1

    def __init__(self):
        super().__init__('pixelbot_interaction_node')

        # Subscription to the buttons' state
        self.buttons_subscriber = self.create_subscription(
            UInt8MultiArray, 'buttons_state', self.buttons_callback, 10)

        # Publisher to make PixelBot speak
        self.speak_publisher = self.create_publisher(String, 'tts_input', 10)

        # Service clients
        self.display_emotion_cli = self.create_client(DisplayEmotion, 'display_emotion')
        self.hand_waving_cli = self.create_client(Empty, 'hand_waving')
        self.motors_movement_cli = self.create_client(MotorsMovement, 'motors_movement')
        self.antennae_cli = self.create_client(DisplayEmotion, 'emotion_antennae_movement')

        # Wait for the services to be ready
        for client in [self.display_emotion_cli, self.hand_waving_cli,
                       self.motors_movement_cli, self.antennae_cli]:
            while not client.wait_for_service(timeout_sec=1.0):
                self.get_logger().info(f'{client.srv_name} service not available, waiting again...')

        self.previous_state = [0, 0]
        self.busy_until = 0.0
        self.last_phrase = None

        self.get_logger().info('PixelBot is ready! Press a button.')

    # ------------------------------------------------------------------
    # Building blocks
    # ------------------------------------------------------------------

    def say(self, text):
        """Make PixelBot speak the given text."""
        msg = String()
        msg.data = text
        self.speak_publisher.publish(msg)

    def pick_phrase(self, phrases):
        """Pick a random phrase, avoiding the one said last time."""
        choices = [p for p in phrases if p != self.last_phrase] or phrases
        phrase = random.choice(choices)
        self.last_phrase = phrase
        return phrase

    def show_emotion(self, emotion):
        """Play an eye animation on the screen."""
        request = DisplayEmotion.Request()
        request.desired_emotion = emotion
        self.display_emotion_cli.call_async(request)

    def move_antennae(self, emotion):
        """Move the antennae to express an emotion (takes ~3 s)."""
        request = DisplayEmotion.Request()
        request.desired_emotion = emotion
        self.antennae_cli.call_async(request)

    def wave(self):
        """Wave the right arm (takes ~4.5 s)."""
        self.hand_waving_cli.call_async(Empty.Request())

    def set_arms(self, right_angle, left_angle):
        """Move both arms to the given angles."""
        request = MotorsMovement.Request()
        request.body_parts = ['right_arm', 'left_arm']
        request.angles = [right_angle, left_angle]
        self.motors_movement_cli.call_async(request)

    def set_servos(self, right_arm, left_arm, right_ear, left_ear):
        """Move both arms and both ears at once."""
        request = MotorsMovement.Request()
        request.body_parts = ['right_arm', 'left_arm', 'right_antenna', 'left_antenna']
        request.angles = [right_arm, left_arm, right_ear, left_ear]
        self.motors_movement_cli.call_async(request)

    def after(self, delay, action):
        """Run an action once, after a delay in seconds."""
        timer = None

        def fire():
            timer.cancel()
            self.destroy_timer(timer)
            action()

        timer = self.create_timer(delay, fire)

    # ------------------------------------------------------------------
    # Behaviours (one per button)
    # ------------------------------------------------------------------

    def left_button_behaviour(self):
        """Say a positive affirmation, look happy and wave."""
        self.get_logger().info('Left button: affirmation')
        self.say(self.pick_phrase(AFFIRMATIONS))
        self.show_emotion(LEFT_BUTTON_EMOTION)
        self.wave()

    def cheer_step(self, step):
        """One move of the cheer: arms pump every other step, ears flap every step."""
        if (step // 2) % 2 == 0:
            right_arm, left_arm = RIGHT_ARM_UP, LEFT_ARM_UP
        else:
            right_arm, left_arm = RIGHT_ARM_PUMP, LEFT_ARM_PUMP
        ear = EAR_WIGGLE_A if step % 2 == 0 else EAR_WIGGLE_B
        self.set_servos(right_arm, left_arm, ear, ear)

    def right_button_behaviour(self):
        """Encourage: starry eyes, both arms up high and pumping, ears wiggling."""
        self.get_logger().info('Right button: encourage')
        self.say(self.pick_phrase(ENCOURAGEMENTS))
        self.show_emotion(RIGHT_BUTTON_EMOTION)

        steps = int(round(CHEER_DURATION / CHEER_STEP))
        self.cheer_step(0)
        for step in range(1, steps):
            self.after(step * CHEER_STEP, lambda s=step: self.cheer_step(s))

        # Back to rest at the end
        self.after(CHEER_DURATION, lambda: self.set_servos(ARM_REST, ARM_REST, EAR_REST, EAR_REST))

    # ------------------------------------------------------------------

    def buttons_callback(self, msg):
        """
        Receive the buttons' state and trigger a behaviour when a button
        goes from released to pressed.
        """
        current_state = list(msg.data)
        right_pressed = self.previous_state[self.RIGHT_BUTTON] == 0 and current_state[self.RIGHT_BUTTON] == 1
        left_pressed = self.previous_state[self.LEFT_BUTTON] == 0 and current_state[self.LEFT_BUTTON] == 1
        self.previous_state = current_state

        if not (right_pressed or left_pressed):
            return

        # Ignore presses while PixelBot is still busy
        if time.time() < self.busy_until:
            return
        self.busy_until = time.time() + BUSY_COOLDOWN

        if left_pressed:
            self.left_button_behaviour()
        else:
            self.right_button_behaviour()


def main(args=None):
    rclpy.init(args=args)

    interaction_node = Interaction()

    rclpy.spin(interaction_node)

    interaction_node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
