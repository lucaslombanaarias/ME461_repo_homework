# ME461Fall26
Lab and HW assignment repository for ME461 Fall 2026

## Homework

### HW1 Building the Green Board and C Programming
The first part of HW1 was soldering the breakout board and getting it checked by a TA. Timer 2 runs at a 25 ms period, and a saturate function clamps a value to a given limit. Every 250 ms the board prints a sine wave sample and its saturated value to Tera Term. The last part prints the same 16 bit and 32 bit integers with right and wrong formatters to show why 32 bit values need `%ld` on the F28379D.

`workspace/hw1` is the CCS project. All of the HW1 code is in `hw1_main.c`, and the rest of the folder is the TI support code that comes with the LABstarter project.

### HW2 Baud to Love
A dating sim where the player dates the RedBoard. The 16 LEDs show the board's face and an affection meter, and the four push buttons pick dialogue replies. Minigames like Simon Says and a reaction test change the affection score, which decides which ending you get.

The game is written in Python with pygame and lives in `workspace/hw2/python`. `main.py` starts the game, and `tools/board_test.py` checks the buttons and LEDs before you play. The setup steps and controls are in `workspace/hw2/python/README.md`, and the design notes are in `workspace/hw2/ARCHITECTURE.md`. The board runs the provided `workspace/HW2code` CCS project as given. `workspace/hw2/web` has a browser version for demos without the board.

### HW3 Joystick Combination Lock
A 3D printed lock box that opens when the right four digit code is flicked in on the joystick. A correct code makes the servo swing the latch open, and the box locks again after ten seconds. A wrong code sets off an alarm and ignores input for three seconds. While the box is open the push buttons let you program a new code, and the buzzer and LEDs give feedback the whole time.

`workspace/hw3` is the CCS project, and all of the HW3 code is in `hw3_main.c`. The part files are in `workspace/hw3/stl` with the scripts that make them in `workspace/hw3/cad`. Only three of the five parts were printed, the box and the lid plus the catch that hooks under the servo horn. The shelf and arm files were not used, so the servo sits taped inside the box and its own horn works as the latch.

Photos are in `workspace/hw3/photos`. The project report is `workspace/hw3/HW3_report.md`, and the Gradescope submission is `workspace/hw3/ME461_HW3_Lucas_Lombana_Arias.zip`. `workspace/hw3/python/lock_monitor.py` is a small Python window that shows the lock state from the board's serial output.
