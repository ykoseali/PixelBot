# PixelBot Display

## Overview

This package allows to perform facial animations on PixelBot's LCD. 

**Keywords:** facial animation, human-robot interaction, Pygame

![Display example](../../imgs/emotion_example.png)

### License

[![License: GPL-3.0](https://img.shields.io/badge/license-GPLv3-blue)](https://www.gnu.org/licenses/gpl-3.0.en.html)

The whole package is under GPL-3.0 License, see [LICENSE](https://github.com/RomainMaure/PixelBot/blob/pixelbot_v2/LICENSE).

**Author: Romain Maure<br />
Affiliation: [CHILI Lab, EPFL](https://www.epfl.ch/labs/chili/)<br />
Maintainer: Romain Maure, romain.maure21@gmail.com**

The [pixelbot_display](https://github.com/RomainMaure/PixelBot/tree/pixelbot_v2/src/pixelbot_display) package has been tested under [ROS2 Jazzy](https://docs.ros.org/en/humble/index.html) on Ubuntu 24.
This is research code, expect that it changes often and any fitness for a particular purpose is disclaimed.

## Installation

### Building from Source

#### Dependencies

- [Robot Operating System (ROS2)](https://docs.ros.org/en/humble/index.html) (middleware for robotics).
- [pixelbot_msgs](https://github.com/RomainMaure/PixelBot/tree/pixelbot_v2/src/pixelbot_msgs) for the custom ROS2 headers.
- [Pygame](https://www.pygame.org/news) (Python game developping library) for the visual animation of the robot's emotions on its LCD.
    ```
	sudo apt install python3-pygame
    ```

#### Building

1) Copy this package in your ROS2 workspace (e.g. `~/ros2_ws/src`).

2) Build the package with colcon:
    ```
    cd ~/ros2_ws
    colcon build --packages-select pixelbot_display
    ```

## Usage

You can run the main node with:
```
ros2 run pixelbot_display pixelbot_display_node
```

## Nodes

### pixelbot_display_node

Display facial animations on the robot's LCD.

#### Services

* **`display_emotion`** ([pixelbot_msgs/DisplayEmotion](https://github.com/RomainMaure/PixelBot/blob/pixelbot_v2/src/pixelbot_msgs/srv/DisplayEmotion.srv))

	Perform the desired emotion on PixelBot's LCD. For example:
    ```
	ros2 service call /display_emotion pixelbot_msgs/DisplayEmotion "desired_emotion: 'happy'"
    ```

    Available emotions: "happy", "angry", "sad", "surprise", "love" (beating heart eyes), "stars" (spinning star eyes), "wink", "laugh" (bouncing closed ^ ^ eyes).

#### Subscribed Topics

* **`eyes_breathing`** ([std_msgs/Float32](https://docs.ros2.org/latest/api/std_msgs/msg/Float32.html))

	Breathing eyes. While a breath level is published (0.0 = lungs empty, 1.0 = lungs full), the eyes grow and shrink with it, the screen glows blue at the top of each breath, and the eyes still blink now and then. Publish it continuously (e.g. 20 times per second): half a second after the last message, the eyes ease back to normal and the usual animations resume. An emotion requested in the meantime plays afterwards. For example:
    ```
	ros2 topic pub -r 20 /eyes_breathing std_msgs/msg/Float32 "data: 1.0"
    ```


## Bugs & Feature Requests

Please report bugs and request features using the [Issue Tracker](https://github.com/RomainMaure/PixelBot/issues).
