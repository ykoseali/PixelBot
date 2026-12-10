# PixelBot Interaction

## Overview

This package runs a play session of about 5 minutes between PixelBot and a child, using its two buttons:

- **Left button: positive affirmations.** Each press, PixelBot says one of 100 affirmations, picked at random but never repeated until all of them have been said. At the same time it does one of 7 celebrations (wave, cheer, hug, dance, superhero, fly, wow), each with its own eye animation and arm and ear moves.
- **Right button: guided breathing.** A breathing session of about 2 minutes (intro, 9 breaths, ending). As PixelBot breathes in, its arms rise, its ears stand up, its eyes swell and the screen glows blue; as it breathes out, everything floats back down.

Button presses are ignored until PixelBot has finished moving and talking.

### License

[![License: GPL-3.0](https://img.shields.io/badge/license-GPLv3-blue)](https://www.gnu.org/licenses/gpl-3.0.en.html)

The whole package is under GPL-3.0 License, see [LICENSE](https://github.com/RomainMaure/PixelBot/blob/pixelbot_v2/LICENSE).

**Author: Romain Maure<br />
Affiliation: [CHILI Lab, EPFL](https://www.epfl.ch/labs/chili/)<br />
Maintainer: Romain Maure, romain.maure21@gmail.com**

The [pixelbot_interaction](https://github.com/RomainMaure/PixelBot/tree/pixelbot_v2/src/pixelbot_interaction) package has been tested under [ROS2 Jazzy](https://docs.ros.org/en/humble/index.html) on Ubuntu 24.
This is research code, expect that it changes often and any fitness for a particular purpose is disclaimed.

## Installation

### Building from Source

#### Dependencies

- [Robot Operating System (ROS2)](https://docs.ros.org/en/humble/index.html) (middleware for robotics).
- [pixelbot_msgs](https://github.com/RomainMaure/PixelBot/tree/pixelbot_v2/src/pixelbot_msgs) for the custom ROS2 headers.

#### Building

1) Copy this package in your ROS2 workspace (e.g. `~/ros2_ws/src`).

2) Build the package with colcon:
    ```
    cd ~/ros2_ws
    colcon build --packages-select pixelbot_interaction
    ```

## Usage

You can run the main node alongside the other PixelBot nodes with:
```
ros2 launch pixelbot_interaction pixelbot_interaction.launch.py
```

## Nodes

### pixelbot_interaction_node

This node runs the play session described above. Everything you may want to change is at the top of [pixelbot_interaction_node.py](pixelbot_interaction/pixelbot_interaction_node.py), under `EASY-TO-EDIT SETTINGS`: which button does what, the affirmations, the celebrations, the breathing lines and timings, and how far the arms and ears move. At startup the node logs the number of affirmations and the length of the breathing session.

#### Subscribed Topics

* **`buttons_state`** ([std_msgs/UInt8MultiArray](https://docs.ros2.org/latest/api/std_msgs/msg/UInt8MultiArray.html)): state of the [right, left] buttons.
* **`recognizer_is_active`** ([std_msgs/Bool](https://docs.ros2.org/latest/api/std_msgs/msg/Bool.html)): published by the audio node, False while it is speaking, to know when PixelBot is done talking.

#### Published Topics

* **`tts_input`** ([std_msgs/String](https://docs.ros2.org/latest/api/std_msgs/msg/String.html)): what PixelBot says.
* **`eyes_breathing`** ([std_msgs/Float32](https://docs.ros2.org/latest/api/std_msgs/msg/Float32.html)): breath level for the breathing eyes, during the breathing session.

#### Services Used

* **`display_emotion`** and **`motors_movement`**: eye animations, and smooth moves of the arms and ears (20 updates per second).

## Bugs & Feature Requests

Please report bugs and request features using the [Issue Tracker](https://github.com/RomainMaure/PixelBot/issues).
