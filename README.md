# ME 461 Homework, Fall 2026 (UIUC)

My three homework projects from ME 461, Computer Control of Mechanical Systems, at the University of Illinois Urbana-Champaign. They run on a Texas Instruments TMS320F28379D LaunchPad, a small microcontroller board that the course calls the RedBoard.

| HW | What it is | Folder | Main file |
|----|------------|--------|-----------|
| 1 | First C programs on the board: timers, printing and a saturate function | `workspace/hw1` | `hw1_main.c` |
| 2 | Baud to Love, a dating sim played on the board's LEDs and buttons | `workspace/hw2/python` | `main.py` |
| 3 | A 3D printed lock box opened with a joystick code | `workspace/hw3` | `hw3_main.c` |

Everything outside `workspace/` is ME 461 course material.

## The homework

### HW1: Building the Green Board and C Programming

The first part was soldering the green breakout board and having a TA test it. The rest is a first set of C programs on the board. A timer runs every 25 ms. Four times a second the board works out one point of a sine wave, limits it with a `saturate` function I wrote, and prints both numbers to the PC. The last part prints the same whole numbers with the right and the wrong format codes, which shows why 32-bit numbers on this board need `%ld`.

**Topics:** CPU timer interrupts, serial printing to Tera Term, formatting floats and 16-bit and 32-bit integers, writing functions in C.

`workspace/hw1` is the Code Composer Studio project. All of my code is in `hw1_main.c`, and the rest of the folder is the support code that comes with the course starter project.

### HW2: Baud to Love

A dating sim where the player dates the RedBoard. The game runs in a Python window on a laptop and talks to the board over USB. The board's 16 LEDs show its face and how much it likes you, and the four push buttons pick your replies. Minigames like Simon Says and a reaction test raise or lower the affection score, and the score decides which ending you get.

**Topics:** serial communication between Python and the board, packing 16 LEDs and 4 buttons into bits, a pygame interface.

<img src="workspace/hw2/python/screenshot_1.png" alt="Baud to Love running: the RedBoard portrait, dialogue and four replies" width="550">

The game is in `workspace/hw2/python`. `main.py` starts it, and `tools/board_test.py` checks the buttons and LEDs before you play. The setup steps and controls are in `workspace/hw2/python/README.md`, and the design notes are in `workspace/hw2/ARCHITECTURE.md`. The board runs `workspace/HW2code`, which is the course starter code and is not modified. `workspace/hw2/web` has a browser version for demos without the board.

### HW3: Joystick Combination Lock

A 3D printed box that unlocks when you flick the right four-digit code on the joystick. Up, left, down and right are the digits 1 to 4. A correct code makes a small servo motor swing a latch clear so the lid lifts off, and the box locks itself again after ten seconds. A wrong code sets off an alarm on the buzzer and ignores the joystick for three seconds. While the box is open, the push buttons let you set a new code. The buzzer and LEDs show what the box is doing the whole time.

<a href="https://www.youtube.com/watch?v=t5xtK3SbRKY"><img src="workspace/hw3/photos/demo_preview.webp" alt="Sped-up preview of the demo: a code is entered on the joystick and the lid comes off the box" width="300"></a>

**[Watch the demo on YouTube](https://www.youtube.com/watch?v=t5xtK3SbRKY)**

**Topics:** reading the joystick with the ADC every millisecond, PWM for the servo and the buzzer, button debouncing, a four-state state machine that runs inside one interrupt.

`workspace/hw3` is the Code Composer Studio project, and all of my code is in `hw3_main.c`. The part files are in `workspace/hw3/stl` with the scripts that make them in `workspace/hw3/cad`. Only three of the five parts were printed: the box, the lid and the catch that hooks under the servo horn. The shelf and arm files were not used, so the servo sits taped inside the box and its own horn works as the latch.

<img src="workspace/hw3/photos/1_full_setup.jpg" alt="The lock box next to the RedBoard and joystick" width="450">

More photos are in `workspace/hw3/photos`. The project report is `workspace/hw3/HW3_report.md`, and the Gradescope submission is `workspace/hw3/ME461_HW3_Lucas_Lombana_Arias.zip`. `workspace/hw3/python/lock_monitor.py` is a small Python window that shows the lock state from the board's serial output.
