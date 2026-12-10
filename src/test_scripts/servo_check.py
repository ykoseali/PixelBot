"""
Check PixelBot's servos one at a time, without ROS.

Stop the PixelBot nodes first: they drive the same servos.

  python3 servo_check.py hold left_arm 90   move a servo and hold it there until Ctrl+C
  python3 servo_check.py sweep left_arm     move slowly between 60 and 120 degrees
  python3 servo_check.py trim left_arm      find the angle where the part sits right
  python3 servo_check.py release            let go of all four servos

Servos: right_arm, left_arm, right_antenna, left_antenna.
Angles here are raw servo angles: SERVO_TRIM in pixelbot_motors_node.py is not applied.

Why does a servo shiver?
  1. hold it at 90. If it shivers, gently support the arm with a finger.
     If that stops it, the arm presses against something: use trim.
  2. release. If it still twitches without a signal, check its wires and plug.
  3. Swap the two arm plugs on the PCA9685 (channels 0 and 1) and hold again.
     If the shiver moves to the other arm, the channel or its wire is at fault.
     If it stays with the same arm, that servo is worn: replace it.
  4. If every servo shivers, check the 5V motor power supply.
"""

import argparse
import time

from adafruit_servokit import ServoKit

SERVOS = {'right_arm': 0, 'left_arm': 1, 'right_antenna': 2, 'left_antenna': 3}


def hold(servo, name, angle):
    servo.angle = angle
    print(f'{name} held at {angle} degrees. Watch it, then press Ctrl+C to let go.')
    while True:
        time.sleep(1)


def sweep(servo, name):
    print(f'{name}: 90 -> 120 -> 60 -> 90 degrees, slowly. Watch for jerks or stalls.')
    for angle in list(range(90, 121)) + list(range(119, 59, -1)) + list(range(61, 91)):
        servo.angle = angle
        time.sleep(0.05)


def trim(servo, name):
    print(f'Move {name} one degree at a time until it sits right (arm hanging '
          'straight down, ear standing straight) without pressing on anything '
          'and without shivering.')
    angle = 90
    while True:
        servo.angle = angle
        key = input(f'{name} at {angle} degrees. [+] one more, [-] one less, [q] done: ')
        key = key.strip()
        if key == '+':
            angle = min(180, angle + 1)
        elif key == '-':
            angle = max(0, angle - 1)
        elif key == 'q':
            break
    print(f"Set SERVO_TRIM['{name}'] = {angle - 90} in pixelbot_motors_node.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('mode', choices=['hold', 'sweep', 'trim', 'release'])
    parser.add_argument('servo', nargs='?', choices=list(SERVOS))
    parser.add_argument('angle', nargs='?', type=int, default=90)
    args = parser.parse_args()
    if args.mode != 'release' and args.servo is None:
        parser.error(f'which servo? One of: {", ".join(SERVOS)}')
    if not 0 <= args.angle <= 180:
        parser.error('the angle should be between 0 and 180')

    kit = ServoKit(channels=16)
    if args.mode == 'release':
        for index in SERVOS.values():
            kit.servo[index].angle = None
        print('All four servos released.')
        return

    servo = kit.servo[SERVOS[args.servo]]
    try:
        if args.mode == 'hold':
            hold(servo, args.servo, args.angle)
        elif args.mode == 'sweep':
            sweep(servo, args.servo)
        else:
            trim(servo, args.servo)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        servo.angle = None
        print(f'{args.servo} released.')


if __name__ == '__main__':
    main()
