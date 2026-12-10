"""
PixelBot play session (about 5 minutes with a child).

Affirmation button: PixelBot says a positive affirmation, picked at random but
never repeated until every affirmation has been said, while its eyes, ears and
arms do one of several little celebrations.

Breathing button: a guided breathing session of about 2 minutes. As PixelBot
breathes in, its arms rise, its ears stand up, its eyes swell like balloons and
the screen glows; as it breathes out, everything floats back down.
"""

import math
import random
import time

from pixelbot_msgs.srv import DisplayEmotion, MotorsMovement
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, Float32, String, UInt8MultiArray


# ---------------------------------------------------------------------------
# EASY-TO-EDIT SETTINGS
# ---------------------------------------------------------------------------

# Which button does what: "left" or "right"
AFFIRMATION_BUTTON = 'left'
BREATHING_BUTTON = 'right'

# --- How moves are written ------------------------------------------------
# Every move uses pose(), with easy numbers in degrees:
#   right_arm, left_arm: how far the arm is raised.
#       0 = hanging down, 90 = as high as the servos go. Moves stop at 85 to
#       spare the servos: lower them if the arms hit the body or the servos
#       buzz.
#   ears_down: how far the ears droop, the way they do when PixelBot is sad.
#       0 = standing straight, negative = a little the other way.
#   ears_tilt: lean both ears to the same side (for wiggles).
# The servos on the two sides are mounted mirrored: pose() takes care of it.
ARM_REST = 90   # servo angle of an arm hanging down
EAR_REST = 90   # servo angle of an ear standing straight


def pose(right_arm=0, left_arm=0, ears_down=0, ears_tilt=0):
    """Servo angles (right arm, left arm, right ear, left ear) of a pose."""
    return (ARM_REST + right_arm,
            ARM_REST - left_arm,
            EAR_REST - ears_down + ears_tilt,
            EAR_REST + ears_down + ears_tilt)


REST = pose()
HOLD = None     # in a list of moves: stay in the same pose


def wiggle(times, seconds, a, b):
    """Go back and forth between poses a and b: `times` moves of `seconds` each."""
    return [(seconds, a if i % 2 == 0 else b) for i in range(times)]


# --- Affirmation button ---------------------------------------------------

# Said in a random order. None is said again until all of them have been said.
# Even with the button pressed non-stop (one affirmation every ~4 s), 100
# affirmations last well over 5 minutes.
AFFIRMATIONS = [
    # Being yourself
    'You are braver than you think!',
    'You make the world a better place just by being in it.',
    'You are kind, smart, and important.',
    'You are enough, just as you are.',
    'You are one of a kind!',
    'You belong here.',
    'You are loved.',
    'You are really good at being you!',
    'Being yourself is your superpower!',
    'You are amazing, from your head to your toes!',
    'You shine in your own special way.',
    'You are important to the people around you.',
    'You see the world in your own amazing way.',
    'You are bright, bold, and brilliant!',
    'Every day is a chance to shine.',
    # Learning and mistakes
    'Mistakes help you learn. You are doing great!',
    "It's okay to make mistakes. That's how we grow.",
    'You are growing and learning every day.',
    'You can learn anything, step by step.',
    'Every try makes you stronger.',
    'You can always try again.',
    'Your questions are great questions!',
    'You are curious and creative.',
    'You make learning look fun!',
    'You are a fantastic thinker.',
    'You are a super problem solver!',
    'Your brain is amazing!',
    "You notice the little things, and that's special.",
    # Courage
    'You can do hard things.',
    'You are strong, inside and out.',
    "You never give up. That's awesome!",
    'You can handle this, one step at a time.',
    'You are brave enough to try new things.',
    'You can turn a hard day around.',
    'You make hard things look easy!',
    'You are calm, brave, and strong.',
    'You can stay calm, even when things feel big.',
    'You can do anything you set your mind to.',
    "You've got this!",
    'You are full of courage!',
    'You can be brave and gentle at the same time.',
    'You handle surprises like a pro!',
    # Feelings
    'Your feelings are important.',
    "It's okay to take your time.",
    "It's okay to ask for help.",
    'You can be gentle with yourself.',
    'You can be proud of yourself today.',
    'You can take a deep breath and start again.',
    'You can calm your body with big breaths.',
    'You can rest when you need to.',
    'You can be a good friend to yourself.',
    # Kindness and friends
    'You are a great friend.',
    'You have a big, kind heart.',
    "You choose kindness, and that's amazing.",
    'You are patient and kind.',
    'You make other people smile.',
    'You are a good listener.',
    'You are thoughtful and caring.',
    'You are a wonderful helper.',
    'You are a great team player.',
    'Your friends are lucky to have you.',
    'People can count on you.',
    'You are a great example for others.',
    'You make good choices.',
    'You make the people around you feel special.',
    'Your kindness spreads to everyone around you.',
    'You make kindness look easy.',
    # Ideas
    'Your ideas matter.',
    'You have amazing ideas.',
    'Your imagination is wonderful!',
    'You have a beautiful mind.',
    'You are a great explorer!',
    'You are full of great surprises!',
    # Joy
    'Your smile can light up a whole room.',
    'You bring sunshine wherever you go.',
    'You are a shining star!',
    'You are so much fun to be with.',
    'Your laugh is wonderful!',
    'You make me so happy!',
    'Today is going to be a great day.',
    'You light up my circuits!',
    "Even robots think you're awesome!",
    "Beep boop! That means you're amazing in robot language!",
    'You are a real champion!',
    'You make the world more colorful!',
    'You are a star in my robot eyes!',
    "My robot heart is happy when you're here!",
    'Your kindness makes my gears spin!',
    'You are as cool as a cucumber!',
    'You can make today awesome!',
    # Encouragement
    'I believe in you!',
    'I am so proud of you!',
    'You can do it, I know you can!',
    "You're doing a great job today.",
    "You're doing amazing, keep it up!",
    "Look how far you've come!",
    'Your hard work really shows.',
    "You did your best, and that's what counts.",
    'You can make a difference.',
    'Your voice deserves to be heard.',
]

# The celebrations PixelBot does while saying an affirmation. They take turns
# in a random order too, never the same one twice in a row.
# Each one is: eye animation, then a list of moves (seconds to get there, pose).
# Eye animations: happy, love, stars, wink, laugh, surprise.
# Keep each one about 3 to 4 seconds long.
CELEBRATIONS = {
    # Waves with the right arm, ears wiggling
    'wave': ('love', [
        (0.5, pose(right_arm=75, left_arm=15, ears_tilt=12)),
        *wiggle(6, 0.35, pose(right_arm=85, left_arm=15, ears_tilt=-12),
                pose(right_arm=65, left_arm=15, ears_tilt=12)),
        (0.7, REST),
    ]),
    # Both arms up high and pumping, ears flapping
    'cheer': ('stars', [
        (0.4, pose(right_arm=85, left_arm=85, ears_tilt=20)),
        *wiggle(10, 0.25, pose(right_arm=60, left_arm=60, ears_tilt=-20),
                pose(right_arm=85, left_arm=85, ears_tilt=20)),
        (0.6, REST),
    ]),
    # Arms reach out for a hug and sway, ears soft
    'hug': ('love', [
        (0.7, pose(right_arm=55, left_arm=55, ears_down=15)),
        *wiggle(4, 0.5, pose(right_arm=65, left_arm=45, ears_down=15, ears_tilt=12),
                pose(right_arm=45, left_arm=65, ears_down=15, ears_tilt=-12)),
        (0.4, pose(right_arm=55, left_arm=55, ears_down=15)),
        (0.7, REST),
    ]),
    # Arms take turns going up and down, ears bopping along
    'dance': ('laugh', [
        *wiggle(8, 0.4, pose(right_arm=70, left_arm=10, ears_tilt=18),
                pose(right_arm=10, left_arm=70, ears_tilt=-18)),
        (0.6, REST),
    ]),
    # Superhero pose: right arm straight up, ears tall, then a proud ear wiggle
    'superhero': ('wink', [
        (0.35, pose(right_arm=85, ears_down=-10)),
        (1.2, HOLD),
        *wiggle(4, 0.25, pose(right_arm=85, ears_tilt=15),
                pose(right_arm=85, ears_tilt=-15)),
        (0.7, REST),
    ]),
    # Flaps both arms like wings, ears flapping too
    'fly': ('happy', [
        *wiggle(10, 0.3, pose(right_arm=60, left_arm=60, ears_down=20),
                pose(right_arm=20, left_arm=20)),
        (0.6, REST),
    ]),
    # Wow! Arms shoot up, ears perk, then a happy shake
    'wow': ('surprise', [
        (0.35, pose(right_arm=80, left_arm=80, ears_down=-10)),
        (1.2, HOLD),
        *wiggle(4, 0.2, pose(right_arm=80, left_arm=80, ears_tilt=15),
                pose(right_arm=80, left_arm=80, ears_tilt=-15)),
        (0.8, REST),
    ]),
}

# --- Breathing button ------------------------------------------------------

# Seconds for each part of a breath
BREATHE_IN_SECONDS = 4.0
HOLD_SECONDS = 2.0
BREATHE_OUT_SECONDS = 5.0
REST_SECONDS = 1.0

# At the top of a breath the arms are raised this high and the ears stand
# straight. At the bottom the arms hang down and the ears relax this much.
BREATH_ARM_LIFT = 80
BREATH_EARS_RELAXED = 20

BREATHING_INTRO = "Let's breathe together! Sit up tall, relax your shoulders, and copy me."
# The first breath starts this long after the press. The intro takes about 6 s
# to say, plus the time the Raspberry Pi needs to prepare the speech.
INTRO_SECONDS = 9.0

# What PixelBot says at the start of each part of a breath: (in, hold, out).
# One line = one breath of 12 seconds, so 9 lines + intro + ending = about
# 2 minutes. Add or remove lines to change the length.
# Each line must finish before the next part of the breath. PixelBot says
# about 2.5 words per second, so keep "in" lines to about 6 words (under 3 s).
BREATHS = [
    ('Breathe in through your nose.', 'Hold it.',
     'And breathe out through your mouth.'),
    ('Breathe in and lift your arms.', 'Hold.',
     'Breathe out, and let your arms float down.'),
    ('Smell a beautiful flower.', 'Hold.',
     'Now blow out the birthday candles.'),
    ('Fill your tummy like a big balloon.', 'Hold it.',
     'Let the air out, nice and slow.'),
    ('Breathe in, nice and slow.', 'Hold.',
     "And breathe out. You're doing great."),
    ('Smell the yummy soup.', 'Hold.',
     'Now blow on it to cool it down.'),
    ('Breathe in all the calm.', 'Hold it.',
     'Breathe out all the worries.'),
    ('Breathe in, big and deep.', 'Hold.',
     'And breathe out, slow and soft.'),
    ('One last big breath in.', 'Hold it.',
     'And let it all out.'),
]

BREATHING_OUTRO = ('Wonderful! You did it! How does your body feel now? '
                   'Calm and cozy, I hope. Great job!')
OUTRO_CELEBRATION = 'hug'   # one of the CELEBRATIONS above

# Speech takes a moment to start, so each breathing line is sent this early
SPEECH_HEAD_START = 0.3

# Button presses are ignored until PixelBot has finished moving and talking.
# If the speech node never reports that it is done, stop waiting after this.
MAX_SPEECH_SECONDS = 15.0

# ---------------------------------------------------------------------------


class ShuffleBag:
    """Hand out items in a random order, never repeating one until all are used."""

    def __init__(self, items):
        self.items = list(items)
        self.bag = []
        self.last = None

    def pick(self):
        """Hand out the next item."""
        if not self.bag:
            self.bag = self.items[:]
            random.shuffle(self.bag)
            # Don't start a new round with the item that ended the last one
            if len(self.bag) > 1 and self.bag[-1] == self.last:
                self.bag[0], self.bag[-1] = self.bag[-1], self.bag[0]
        self.last = self.bag.pop()
        return self.last

    def used(self):
        """How many items have been handed out in the current round."""
        return len(self.items) - len(self.bag)


class Routine:
    """
    A timed performance: lines to say, eye animations, and servo poses.

    While breathing, it also carries the breath level shown by the eyes.
    Poses are eased smoothly from one keyframe to the next.
    """

    def __init__(self, start_pose):
        self.keyframes = [(0.0, start_pose, None)]  # (time, pose, breath level or None)
        self.events = []                            # (time, 'say' or 'eyes', value)

    @property
    def end(self):
        return self.keyframes[-1][0]

    def move(self, seconds, to_pose=HOLD, breath=None):
        """Move to a pose in the given time (HOLD: stay put)."""
        t, last_pose, _ = self.keyframes[-1]
        self.keyframes.append((t + seconds, last_pose if to_pose is HOLD else to_pose, breath))

    def moves(self, steps):
        for seconds, to_pose in steps:
            self.move(seconds, to_pose)

    def say(self, text, at=None):
        self.events.append((self.end if at is None else at, 'say', text))

    def eyes(self, emotion, at=None):
        self.events.append((self.end if at is None else at, 'eyes', emotion))

    def sample(self, t):
        """Pose and breath level at time t (breath None: not breathing)."""
        for (t0, p0, b0), (t1, p1, b1) in zip(self.keyframes, self.keyframes[1:]):
            if t < t1:
                u = max(0.0, (t - t0) / (t1 - t0))
                s = (1 - math.cos(math.pi * u)) / 2      # ease in and out
                current = tuple(a + (b - a) * s for a, b in zip(p0, p1))
                if b1 is None:
                    breath = None
                elif b0 is None:
                    breath = b1
                else:
                    breath = b0 + (b1 - b0) * s
                return current, breath
        return self.keyframes[-1][1], self.keyframes[-1][2]


def affirmation_routine(start_pose, text, celebration):
    """Say an affirmation while doing a celebration."""
    emotion, steps = CELEBRATIONS[celebration]
    routine = Routine(start_pose)
    routine.say(text)
    routine.eyes(emotion)
    routine.moves(steps)
    if routine.keyframes[-1][1] != REST:
        routine.move(0.6, REST)
    return routine


def breathing_routine(start_pose):
    """Build the guided breathing session."""
    empty = pose(ears_down=BREATH_EARS_RELAXED)
    full = pose(right_arm=BREATH_ARM_LIFT, left_arm=BREATH_ARM_LIFT)
    routine = Routine(start_pose)

    # Intro: a little hello, then settle into position for the first breath
    routine.say(BREATHING_INTRO)
    routine.eyes('happy')
    routine.moves([
        (0.6, pose(right_arm=30, left_arm=30, ears_tilt=12)),
        *wiggle(3, 0.4, pose(right_arm=30, left_arm=30, ears_tilt=-12),
                pose(right_arm=30, left_arm=30, ears_tilt=12)),
        (0.8, REST),
    ])
    routine.move(max(0.0, INTRO_SECONDS - 1.5 - routine.end))
    routine.move(1.5, empty, breath=0.0)

    # The breaths: the eyes, arms and ears all follow the same breath
    for line_in, line_hold, line_out in BREATHS:
        routine.say(line_in, at=routine.end - SPEECH_HEAD_START)
        routine.move(BREATHE_IN_SECONDS, full, breath=1.0)
        routine.say(line_hold, at=routine.end - SPEECH_HEAD_START)
        routine.move(HOLD_SECONDS, full, breath=1.0)
        routine.say(line_out, at=routine.end - SPEECH_HEAD_START)
        routine.move(BREATHE_OUT_SECONDS, empty, breath=0.0)
        routine.move(REST_SECONDS, empty, breath=0.0)

    # Ending: celebrate. The eyes need a moment to leave breathing mode.
    emotion, steps = CELEBRATIONS[OUTRO_CELEBRATION]
    routine.say(BREATHING_OUTRO)
    routine.eyes(emotion, at=routine.end + 1.0)
    routine.moves(steps)
    if routine.keyframes[-1][1] != REST:
        routine.move(0.6, REST)
    return routine


class Interaction(Node):

    # Index of each button in the buttons_state message: [right, left]
    BUTTON_INDEX = {'right': 0, 'left': 1}

    # Seconds between two servo updates (20 per second, for smooth moves)
    TICK = 0.05

    EYE_ANIMATIONS = ['happy', 'sad', 'angry', 'surprise', 'love', 'stars', 'wink', 'laugh']

    def __init__(self):
        super().__init__('pixelbot_interaction_node')
        self.check_settings()

        # Subscription to the buttons' state
        self.buttons_subscriber = self.create_subscription(
            UInt8MultiArray, 'buttons_state', self.buttons_callback, 10)

        # The audio node publishes False here when it starts saying a line,
        # and True when it is done
        self.speech_state_subscriber = self.create_subscription(
            Bool, 'recognizer_is_active', self.speech_state_callback, 10)

        # Publishers to make PixelBot speak, and to drive the breathing eyes
        self.speak_publisher = self.create_publisher(String, 'tts_input', 10)
        self.breath_publisher = self.create_publisher(Float32, 'eyes_breathing', 10)

        # Service clients
        self.display_emotion_cli = self.create_client(DisplayEmotion, 'display_emotion')
        self.motors_movement_cli = self.create_client(MotorsMovement, 'motors_movement')

        # Wait for the services to be ready
        for client in [self.display_emotion_cli, self.motors_movement_cli]:
            while not client.wait_for_service(timeout_sec=1.0):
                self.get_logger().info(
                    f'{client.srv_name} service not available, waiting again...')

        self.affirmations = ShuffleBag(AFFIRMATIONS)
        self.celebrations = ShuffleBag(CELEBRATIONS)
        self.previous_state = [0, 0]

        self.routine = None
        self.routine_name = ''
        self.routine_start = 0.0
        self.next_event = 0

        self.lines_pending = 0
        self.last_speech_activity = 0.0

        self.sent_angles = None
        self.current_pose = REST
        self.send_pose(REST)

        self.timer = self.create_timer(self.TICK, self.tick)

        minutes, seconds = divmod(round(breathing_routine(REST).end), 60)
        self.get_logger().info(
            f'{len(AFFIRMATIONS)} affirmations on the {AFFIRMATION_BUTTON} button, '
            f'a breathing session of about {minutes} min {seconds:02d} s '
            f'on the {BREATHING_BUTTON} button.')
        self.get_logger().info('PixelBot is ready! Press a button.')

    def check_settings(self):
        """Catch typos in the settings at startup, with a clear message."""
        for name in (AFFIRMATION_BUTTON, BREATHING_BUTTON):
            if name not in self.BUTTON_INDEX:
                raise ValueError(f'Button "{name}" should be "left" or "right"')
        if AFFIRMATION_BUTTON == BREATHING_BUTTON:
            raise ValueError('AFFIRMATION_BUTTON and BREATHING_BUTTON must be different')
        if not AFFIRMATIONS or not CELEBRATIONS:
            raise ValueError('AFFIRMATIONS and CELEBRATIONS must not be empty')
        if OUTRO_CELEBRATION not in CELEBRATIONS:
            raise ValueError(f'OUTRO_CELEBRATION "{OUTRO_CELEBRATION}" is not in CELEBRATIONS')
        for name, (emotion, _) in CELEBRATIONS.items():
            if emotion not in self.EYE_ANIMATIONS:
                raise ValueError(f'Celebration "{name}" uses unknown eye animation "{emotion}"')

    # ------------------------------------------------------------------
    # Building blocks
    # ------------------------------------------------------------------

    def say(self, text):
        """Make PixelBot speak the given text."""
        msg = String()
        msg.data = text
        self.speak_publisher.publish(msg)
        self.lines_pending += 1
        self.last_speech_activity = time.monotonic()

    def speech_state_callback(self, msg):
        """Keep track of when PixelBot has finished talking."""
        self.last_speech_activity = time.monotonic()
        if msg.data:
            self.lines_pending = max(0, self.lines_pending - 1)

    def is_speaking(self):
        if self.lines_pending == 0:
            return False
        if time.monotonic() - self.last_speech_activity > MAX_SPEECH_SECONDS:
            self.lines_pending = 0      # no news from the audio node: stop waiting
            return False
        return True

    def is_busy(self):
        return self.routine is not None or self.is_speaking()

    def service_ready(self, client):
        """Check that a service is still there, with a warning (every 5 s at most) if not."""
        if client.service_is_ready():
            return True
        self.get_logger().warning(
            f'{client.srv_name} service not available: is its node still running?',
            throttle_duration_sec=5.0)
        return False

    def show_emotion(self, emotion):
        """Play an eye animation on the screen."""
        if not self.service_ready(self.display_emotion_cli):
            return
        request = DisplayEmotion.Request()
        request.desired_emotion = emotion
        self.display_emotion_cli.call_async(request)

    def show_breath(self, level):
        """Show the breath level with the eyes (0.0 = empty, 1.0 = full)."""
        msg = Float32()
        msg.data = float(level)
        self.breath_publisher.publish(msg)

    def send_pose(self, servo_pose):
        """Move both arms and both ears (only sent when an angle changes)."""
        self.current_pose = servo_pose
        angles = [int(round(min(180.0, max(0.0, a)))) for a in servo_pose]
        if angles == self.sent_angles or not self.service_ready(self.motors_movement_cli):
            return
        request = MotorsMovement.Request()
        request.body_parts = ['right_arm', 'left_arm', 'right_antenna', 'left_antenna']
        request.angles = angles
        self.motors_movement_cli.call_async(request)
        self.sent_angles = angles

    # ------------------------------------------------------------------
    # Running routines
    # ------------------------------------------------------------------

    def start(self, name, routine):
        routine.events.sort(key=lambda event: event[0])
        self.routine = routine
        self.routine_name = name
        self.routine_start = time.monotonic()
        self.next_event = 0
        self.tick()

    def tick(self):
        """Play the current routine: fire its events and move the servos."""
        if self.routine is None:
            return

        t = time.monotonic() - self.routine_start
        events = self.routine.events
        while self.next_event < len(events) and events[self.next_event][0] <= t:
            _, kind, value = events[self.next_event]
            self.next_event += 1
            if kind == 'say':
                self.say(value)
            else:
                self.show_emotion(value)

        servo_pose, breath = self.routine.sample(t)
        self.send_pose(servo_pose)
        if breath is not None:
            self.show_breath(breath)

        if t >= self.routine.end and self.next_event == len(events):
            self.get_logger().info(f'{self.routine_name} finished')
            self.routine = None

    def start_affirmation(self):
        text = self.affirmations.pick()
        celebration = self.celebrations.pick()
        self.get_logger().info(
            f'Affirmation {self.affirmations.used()}/{len(AFFIRMATIONS)} ({celebration}): {text}')
        self.start('Affirmation', affirmation_routine(self.current_pose, text, celebration))

    def start_breathing(self):
        self.get_logger().info('Breathing session started')
        self.start('Breathing session', breathing_routine(self.current_pose))

    # ------------------------------------------------------------------

    def buttons_callback(self, msg):
        """
        Receive the buttons' state.

        Start a routine when a button goes from released to pressed.
        """
        current_state = list(msg.data)
        pressed = {name: self.previous_state[i] == 0 and current_state[i] == 1
                   for name, i in self.BUTTON_INDEX.items()}
        self.previous_state = current_state

        if not any(pressed.values()):
            return

        # Ignore presses until PixelBot has finished what it is doing
        if self.is_busy():
            self.get_logger().info('Still busy, button press ignored', throttle_duration_sec=2.0)
            return

        if pressed[AFFIRMATION_BUTTON]:
            self.start_affirmation()
        else:
            self.start_breathing()


def main(args=None):
    rclpy.init(args=args)

    interaction_node = Interaction()

    rclpy.spin(interaction_node)

    interaction_node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
