import rclpy
from rclpy.node import Node

from std_srvs.srv import Empty

from pixelbot_msgs.srv import MotorsMovement
from pixelbot_msgs.srv import DisplayEmotion

import time
from adafruit_servokit import ServoKit


# ---------------------------------------------------------------------------
# EASY-TO-EDIT SETTINGS
# ---------------------------------------------------------------------------

# Calibration, in degrees, added to every angle sent to each servo. Use it when
# a part does not sit where it should, e.g. an arm that does not hang straight
# down at 90 degrees, or that presses against the body and shivers there (a
# servo horn only fits on its shaft in steps of about 17 degrees). Find the
# right value with src/test_scripts/servo_check.py.
SERVO_TRIM = {'right_arm': 0, 'left_arm': 0, 'right_antenna': 0, 'left_antenna': 0}

# A hobby servo can shiver while it keeps holding a position. These servos let
# go (stop receiving a signal) once they have rested at 90 degrees for
# RELEASE_AFTER_SECONDS: the arms then simply hang down. They take hold again
# with the next move. Add 'right_antenna' or 'left_antenna' only if the ears
# stay upright on their own.
RELEASE_WHEN_RESTING = ['right_arm', 'left_arm']
RELEASE_AFTER_SECONDS = 3.0

# ---------------------------------------------------------------------------


class Motors(Node):

    # Defines
    RIGHT_ARM, LEFT_ARM, RIGHT_ANTENNA, LEFT_ANTENNA = 0, 1, 2, 3
    MOTOR_STRING_TO_DEFINE = {"right_arm": RIGHT_ARM,
                              "left_arm": LEFT_ARM,
                              "right_antenna": RIGHT_ANTENNA,
                              "left_antenna": LEFT_ANTENNA}

    # Angle at which a servo is resting (arm hanging down, ear straight), and
    # how far from it still counts as resting
    REST_ANGLE = 90
    REST_TOLERANCE = 3

    def __init__(self):
        super().__init__('pixelbot_motors_node')

        for name in list(SERVO_TRIM) + RELEASE_WHEN_RESTING:
            if name not in self.MOTOR_STRING_TO_DEFINE:
                raise ValueError(f'Unknown servo "{name}" in the settings: use one of '
                                 f'{", ".join(self.MOTOR_STRING_TO_DEFINE)}')
        self.servo_names = {index: name for name, index in self.MOTOR_STRING_TO_DEFINE.items()}

        # Service to perform the desired movement of given motors
        self.motors_movement_srv = self.create_service(MotorsMovement, 'motors_movement', self.motors_movement_callback)

        # Service to perform walking movement
        self.walking_movement_srv = self.create_service(Empty, 'walking_movement', self.walking_movement_callback)

        # Service to perform hand waving movement
        self.hand_waving_srv = self.create_service(Empty, 'hand_waving', self.hand_waving_callback)

        # Service to perform emotion with antennae movements
        self.emotion_antennae_movement_srv = self.create_service(DisplayEmotion, 'emotion_antennae_movement', self.emotion_antennae_movement_callback)

        # Servokit object
        self.kit = ServoKit(channels=16)

        # Time and angle of the last move of each servo, to let go of resting servos
        self.last_move = {}
        self.release_timer = self.create_timer(0.25, self.release_resting_servos)

    def set_angle(self, servo, angle):
        """
        Move a servo to an angle, with its calibration (SERVO_TRIM).

        :param servo: Index of the servo, e.g. RIGHT_ARM.
        :param angle: Angle in degrees, from 0 to 180.
        """
        trimmed = angle + SERVO_TRIM.get(self.servo_names[servo], 0)
        self.kit.servo[servo].angle = min(180, max(0, trimmed))
        self.last_move[servo] = (time.monotonic(), angle)

    def release_resting_servos(self):
        """Let go of the servos in RELEASE_WHEN_RESTING that have rested long enough."""
        now = time.monotonic()
        for name in RELEASE_WHEN_RESTING:
            servo = self.MOTOR_STRING_TO_DEFINE[name]
            if servo not in self.last_move:
                continue
            moved_at, angle = self.last_move[servo]
            if (now - moved_at >= RELEASE_AFTER_SECONDS
                    and abs(angle - self.REST_ANGLE) <= self.REST_TOLERANCE):
                self.kit.servo[servo].angle = None
                del self.last_move[servo]

    def motors_movement_callback(self, request, response):
        """
        Service handler performing the desired movemement
        of given motors.

        :param request: See MotorsMovement service definition.
        :param response: See MotorsMovement service definition.
        """

        # Check request arguments
        if len(request.body_parts) != len(request.angles):
            self.get_logger().info("Error: The input lists should have the same length!")
            response.success = False
            return response

        for body_part, angle in zip(request.body_parts, request.angles):
            if body_part not in self.MOTOR_STRING_TO_DEFINE.keys():
                self.get_logger().info("Error: requested body part does not exist!")
                response.success = False
                return response

            if not 0 <= angle <= 180:
                self.get_logger().info("Error: requested angle should be in [0; 180]!")
                response.success = False
                return response

        # Perform the requested movements if the arguments are valid
        for body_part, angle in zip(request.body_parts, request.angles):
            self.set_angle(self.MOTOR_STRING_TO_DEFINE[body_part], angle)

        response.success = True
        return response

    def walking_movement_callback(self, request, response):
        """
        Service handler performing a walking gesture.
        Assume the initial motor position is a 90 degrees i.e.
        the arms are in a vertical position.
        """

        start_time = time.time()

        while time.time() - start_time < 4:
            self.set_angle(self.RIGHT_ARM, 135)
            self.set_angle(self.LEFT_ARM, 135)
            time.sleep(0.5)
            self.set_angle(self.RIGHT_ARM, 45)
            self.set_angle(self.LEFT_ARM, 45)
            time.sleep(0.5)

        self.set_angle(self.RIGHT_ARM, 90)
        self.set_angle(self.LEFT_ARM, 90)

        return response

    def hand_waving_callback(self, request, response):
        """
        Service handler performing a hand waving gesture with the right arm.
        Assume the initial motor position is a 90 degrees i.e.
        the arm is in a vertical position.
        """
        
        self.set_angle(self.RIGHT_ARM, 165)
        time.sleep(0.5)

        start_time = time.time()

        while time.time() - start_time < 4:
            self.set_angle(self.RIGHT_ARM, 175)
            time.sleep(0.5)
            self.set_angle(self.RIGHT_ARM, 155)
            time.sleep(0.5)

        self.set_angle(self.RIGHT_ARM, 90)

        return response

    def emotion_antennae_movement_callback(self, request, response):
        """
        Service handler performing antennae movements for emotions.

        :param request: See DisplayEmotion service definition.
        :param response: See DisplayEmotion service definition.
        """

        # Check request argument
        if request.desired_emotion not in ["happy", "angry", "sad", "surprise"]:
            self.get_logger().info("Error: requested emotion does not exist!")
            response.success = False
        
        # Perform the requested movements if the arguments are valid
        else:
            response.success = True

            if request.desired_emotion == "happy":
                start_time = time.time()
                while time.time() - start_time < 3:
                    self.set_angle(self.RIGHT_ANTENNA, 100)
                    self.set_angle(self.LEFT_ANTENNA, 100)
                    time.sleep(0.5)
                    self.set_angle(self.RIGHT_ANTENNA, 80)
                    self.set_angle(self.LEFT_ANTENNA, 80)
                    time.sleep(0.5)

            elif request.desired_emotion == "angry":
                start_time = time.time()
                while time.time() - start_time < 3:
                    self.set_angle(self.RIGHT_ANTENNA, 80)
                    self.set_angle(self.LEFT_ANTENNA, 100)
                    time.sleep(0.5)
                    self.set_angle(self.RIGHT_ANTENNA, 100)
                    self.set_angle(self.LEFT_ANTENNA, 80)
                    time.sleep(0.5)

            elif request.desired_emotion == "sad":
                self.set_angle(self.RIGHT_ANTENNA, 10)
                self.set_angle(self.LEFT_ANTENNA, 170)
                time.sleep(3)

            elif request.desired_emotion == "surprise":
                self.set_angle(self.RIGHT_ANTENNA, 70)
                self.set_angle(self.LEFT_ANTENNA, 110)
                time.sleep(3)

            self.set_angle(self.RIGHT_ANTENNA, 90)
            self.set_angle(self.LEFT_ANTENNA, 90)

        return response


def main(args=None):
    rclpy.init(args=args)

    motors_node = Motors()

    rclpy.spin(motors_node)

    motors_node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()