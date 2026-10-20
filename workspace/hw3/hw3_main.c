//#############################################################################
// FILE:   hw3_main.c
//
// TITLE:  ME461 HW3: Joystick Combination Lock  LLA
//   ADCA reads the joystick (ADCINA2, ADCINA3) every 1ms off EPWM5, same setup as Lab 4 Exercise 3.
//   Flicks are digits: Up = 1, Left = 2, Down = 3, Right = 4. Four digits make a code.
//   EPWM8A drives the latch servo and EPWM9A drives the buzzer, same setup as Lab 3.
//   Buttons left to right: clear/relock (PB4, GPIO7), program mode when unlocked (PB3, GPIO6), save the new code (PB2, GPIO5),
//   clear the digits typed so far (PB1, GPIO4).
//   All the lock logic runs in ADCA_ISR so every timer in here counts in 1ms ticks.
//#############################################################################

// Included Files
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
#include <math.h>
#include <limits.h>
#include "F28x_Project.h"
#include "driverlib.h"
#include "device.h"
#include "F28379dSerial.h"
#include "LEDPatterns.h"
#include "song.h"
#include "dsp.h"
#include "fpu32/fpu_rfft.h"

#define PI          3.1415926535897932384626433832795
#define TWOPI       6.283185307179586476925286766559
#define HALFPI      1.5707963267948966192313216916398
// The Launchpad's CPU Frequency set to 200 you should not change this value
#define LAUNCHPAD_CPU_FREQUENCY 200


// Interrupt Service Routines predefinition
__interrupt void cpu_timer0_isr(void);
__interrupt void cpu_timer1_isr(void);
__interrupt void cpu_timer2_isr(void);
__interrupt void SWI_isr(void);

// Count variables
uint32_t numTimer0calls = 0;
uint32_t numTimer1calls = 0;
uint32_t numTimer2calls = 0;
uint32_t numSWIcalls = 0;
extern uint32_t numRXA;
uint16_t UARTPrint = 0;
uint16_t LEDdisplaynum = 0;

//LLA - HW3: joystick center in raw ADC counts (0-4095). Calibrate: let go of the stick, read X and Y
//in Tera Term and put those numbers here. Each axis rests a little off 2048 so they get their own center.
#define JOY_CENTER_X 2202
#define JOY_CENTER_Y 2214
//LLA - HW3: how far (in counts) the stick has to move from center before it counts as a flick.
//The stick has to come back inside DEADBAND/2 before the next flick, the gap stops one flick from
//chattering into two digits right at the edge. Calibrate: lower it if hard flicks get missed.
#define DEADBAND 800
//LLA - HW3: ms the stick has to stay at center before the next flick counts. Calibrate: raise it if letting
//go of the stick still adds an extra digit, lower it if quick flicks in a row get missed.
#define JOY_SETTLE_MS 100

//LLA - HW3: EPWM8A CMPA values for the latch. TBPRD = 62500 so 4% = 2500 (-90 deg), 8% = 5000 (0 deg),
//12% = 7500 (90 deg). Calibrate: move these until the horn lines up with the latch closed / open.
#define SERVO_LOCKED 7500 // swapped 10/20 for the new latch bar: it blocks the catch at 90 deg
#define SERVO_UNLOCKED 5000 // new bar clears the catch at 0 deg

//LLA - HW3: timing, all in 1ms ADCA_ISR ticks
#define DEBOUNCE_MS 20 // button has to read the same for 20ms before we believe it
#define ALARM_MS 3000 // wrong code lockout
#define UNLOCK_MS 10000 // relock by itself after 10s unlocked
#define ENTRY_MS 5000 // forget a half typed code after 5s with no new flick
#define TUNE_STEP_MS 50 // each tune array entry plays for 50ms

//LLA - HW3: lock states
#define LOCKED 0 // waiting for the 4 digit code
#define UNLOCKED 1
#define ALARM 2 // wrong code, ignores the joystick until ALARM_MS is up
#define PROGRAM 3 // next 4 flicks are the new code

__interrupt void ADCA_ISR(void);

//LLA - HW3: raw ADCA results for the joystick, same as Lab 4. On the board ADCINA2 (adca0result) is up/down
//and ADCINA3 (adca1result) is left/right, so Y = adca0result and X = adca1result.
int16_t adca0result;
int16_t adca1result;
int32_t adcacount;

//LLA - HW3: lock variables
int16_t lockstate = LOCKED;
char *statenames[4] = {"LOCKED", "UNLOCKED", "ALARM", "PROGRAM"}; // for the Tera Term print
int16_t combo[4] = {1,2,3,4}; // the code, PROGRAM mode overwrites it
int16_t entered[4] = {0,0,0,0}; // digits flicked in so far
int16_t numdigits = 0; // how many of entered[] are filled
int32_t statetimer = 0; // ms since lockstate last changed
int32_t entrytimer = 0; // ms since the last digit while a code is half typed
int16_t joydigit = 0; // digit from this sample's flick, 0 = no new flick
int16_t joycentered = 1; // 1 once the stick is back near center, a new flick only counts when this is 1
int16_t joycentercount = 0; // ms the stick has been back near center
int16_t joydx = 0;
int16_t joydy = 0;

//LLA - HW3: which ReadPushButtons() bit does what. The buttons sit PB4, PB3, PB2, PB1 from left to right
//on the board, so the leftmost button is 0x8.
#define BTN_RELOCK 0x8 // leftmost: clears a half typed code, relocks, leaves program mode without saving
#define BTN_PROGRAM 0x4 // second from left: program mode, only while unlocked
#define BTN_SAVE 0x2 // third from left: saves the new code in program mode
#define BTN_CLEAR 0x1 // rightmost: clears the digits typed so far, stays in the same state

//LLA - HW3: push button debounce, bits are the same as ReadPushButtons() (0x1 = PB1 ... 0x8 = PB4)
int16_t pb_raw = 0; // this sample's ReadPushButtons()
int16_t pb_lastraw = 0;
int16_t pb_stablecount = 0; // ms pb_raw has stayed the same
int16_t pb_state = 0; // debounced buttons
int16_t pb_prev = 0; // debounced buttons last sample
int16_t pb_pressed = 0; // bits that just went from released to pressed

//LLA - HW3: buzzer tunes, one note per TUNE_STEP_MS, played like songarray in Lab 3
uint16_t chirptune[1] = {A5NOTE};
uint16_t successtune[8] = {C5NOTE,C5NOTE,E5NOTE,E5NOTE,G5NOTE,G5NOTE,G5NOTE,G5NOTE};
uint16_t alarmtune[10] = {A5NOTE,A5NOTE,A5NOTE,A5NOTE,A5NOTE,E5NOTE,E5NOTE,E5NOTE,E5NOTE,E5NOTE};
uint16_t programtune[6] = {G4NOTE,G4NOTE,OFFNOTE,G4NOTE,G4NOTE,OFFNOTE};
uint16_t savedtune[6] = {G4NOTE,G4NOTE,C5NOTE,C5NOTE,G5NOTE,G5NOTE};
uint16_t *tune = chirptune; // tune playing now
int16_t tune_length = 0; // 0 = nothing playing
int16_t tune_index = 0;
int16_t tune_loop = 0; // 1 = start over at the end (alarm)
int16_t tune_ms = 0; // ms into the current note
int16_t buzzeron = 0; // 1 while GPIO16 is muxed to EPWM9A

void SetLEDRowsOnOff(int16_t rows);
int16_t ReadPushButtons(void);
void buzzerOn(uint16_t note);
void buzzerOff(void);
void playTune(uint16_t *notes, int16_t length, int16_t loop);
void stopTune(void);
void setLockState(int16_t newstate);

// LLA - HW3: ADCA1 ISR, runs every 1ms (EPWM5 trigger). Same reads and flag clears as Lab 4 Exercise 3,
// then joystick -> digit, buttons, the lock state machine, buzzer and LEDs. Nothing in here waits,
// everything that takes time is a counter that goes up by one each call.
//adca1 pie interrupt
__interrupt void ADCA_ISR (void) {
    adca0result = AdcaResultRegs.ADCRESULT0;
    adca1result = AdcaResultRegs.ADCRESULT1;

    // LLA - HW3: joystick to digit. Raw counts are fine here, no need for volts or the Lab 4 filter since
    // the deadband is way bigger than the noise. The axis that moved farther wins so a diagonal flick
    // still only gives one digit.
    joydx = adca1result - JOY_CENTER_X;
    joydy = adca0result - JOY_CENTER_Y;
    joydigit = 0;
    if (joycentered == 1) {
        if (abs(joydx) > DEADBAND || abs(joydy) > DEADBAND) {
            // LLA - HW3: if Up prints as 3 (or Left as 4) on the board, flip the > 0 / < 0 here
            if (abs(joydy) >= abs(joydx)) {
                if (joydy > 0) {
                    joydigit = 1; // Up
                } else {
                    joydigit = 3; // Down
                }
            } else {
                if (joydx < 0) {
                    joydigit = 2; // Left
                } else {
                    joydigit = 4; // Right
                }
            }
            joycentered = 0; // one flick = one digit, wait for the stick to come back
            joycentercount = 0;
        }
    } else if (abs(joydx) < DEADBAND/2 && abs(joydy) < DEADBAND/2) {
        // LLA - HW3: the stick has to sit at center for JOY_SETTLE_MS, not just pass through it. Letting go
        // springs it past center to the other side for a moment, which would read as a second flick.
        joycentercount++;
        if (joycentercount >= JOY_SETTLE_MS) {
            joycentered = 1;
        }
    } else {
        joycentercount = 0;
    }

    // LLA - HW3: debounce, pb_state only changes after the buttons read the same for DEBOUNCE_MS samples.
    // pb_pressed is the edge (pressed now, not pressed last sample) so holding a button only acts once.
    pb_raw = ReadPushButtons();
    if (pb_raw != pb_lastraw) {
        pb_stablecount = 0;
        pb_lastraw = pb_raw;
    } else if (pb_stablecount < DEBOUNCE_MS) {
        pb_stablecount++;
        if (pb_stablecount == DEBOUNCE_MS) {
            pb_state = pb_raw;
        }
    }
    pb_pressed = pb_state & ~pb_prev;
    pb_prev = pb_state;

    statetimer++;

    // LLA - HW3: lock state machine
    if (lockstate == LOCKED) {
        if ((pb_pressed & BTN_RELOCK) == BTN_RELOCK || (pb_pressed & BTN_CLEAR) == BTN_CLEAR) { // clears a half typed code
            numdigits = 0;
        }
        // LLA - HW3: a half typed code goes away after ENTRY_MS with no new flick, so a bumped stick
        // doesn't sit there as the first digit of the next try
        if (numdigits > 0) {
            entrytimer++;
            if (entrytimer >= ENTRY_MS) {
                numdigits = 0;
            }
        }
        if (joydigit != 0) {
            entrytimer = 0;
            entered[numdigits] = joydigit;
            numdigits++;
            if (numdigits == 4) {
                if (entered[0] == combo[0] && entered[1] == combo[1] && entered[2] == combo[2] && entered[3] == combo[3]) {
                    setLockState(UNLOCKED);
                } else {
                    setLockState(ALARM);
                }
            } else {
                playTune(chirptune, 1, 0);
            }
        }
    } else if (lockstate == UNLOCKED) {
        if ((pb_pressed & BTN_RELOCK) == BTN_RELOCK || statetimer >= UNLOCK_MS) {
            setLockState(LOCKED);
        } else if ((pb_pressed & BTN_PROGRAM) == BTN_PROGRAM) {
            setLockState(PROGRAM);
        }
    } else if (lockstate == ALARM) {
        // joystick and buttons are ignored here on purpose, so guessing has to wait out the lockout
        if (statetimer >= ALARM_MS) {
            setLockState(LOCKED);
        }
    } else if (lockstate == PROGRAM) {
        if ((pb_pressed & BTN_CLEAR) == BTN_CLEAR) { // start the new code over without leaving program mode
            numdigits = 0;
        }
        if (joydigit != 0 && numdigits < 4) {
            entered[numdigits] = joydigit;
            numdigits++;
            playTune(chirptune, 1, 0);
        }
        if ((pb_pressed & BTN_SAVE) == BTN_SAVE) { // saves, but only a full 4 digit code
            if (numdigits == 4) {
                combo[0] = entered[0];
                combo[1] = entered[1];
                combo[2] = entered[2];
                combo[3] = entered[3];
                setLockState(LOCKED);
                playTune(savedtune, 6, 0); // after setLockState since LOCKED stops the buzzer
            } else {
                setLockState(LOCKED);
            }
        } else if ((pb_pressed & BTN_RELOCK) == BTN_RELOCK) { // leaves without saving
            setLockState(LOCKED);
        }
    }

    // LLA - HW3: buzzer, steps through the tune like cpu_timer1_isr stepped through songarray in Lab 3
    if (tune_index < tune_length) {
        if (tune_ms == 0) {
            buzzerOn(tune[tune_index]);
        }
        tune_ms++;
        if (tune_ms >= TUNE_STEP_MS) {
            tune_ms = 0;
            tune_index++;
            if (tune_index >= tune_length && tune_loop == 1) {
                tune_index = 0;
            }
        }
    } else if (buzzeron == 1) {
        buzzerOff();
    }

    // LLA - HW3: LEDs, one row per digit from the bottom up. Program mode adds the top row so it
    // doesn't look like normal entry. Alarm flashes everything every 250ms, unlocked is all on.
    if (lockstate == LOCKED) {
        SetLEDRowsOnOff((1 << numdigits) - 1);
    } else if (lockstate == PROGRAM) {
        SetLEDRowsOnOff(0x10 | ((1 << numdigits) - 1));
    } else if (lockstate == ALARM) {
        if ((statetimer / 250) % 2 == 0) {
            SetLEDRowsOnOff(0x1F);
        } else {
            SetLEDRowsOnOff(0);
        }
    } else {
        SetLEDRowsOnOff(0x1F);
    }

    adcacount++;
    // Print the joystick and lock state to Tera Term every 100ms (100 samples at 1ms)
    if (adcacount % 100 == 0) {
        UARTPrint = 1;
    }
    AdcaRegs.ADCINTFLGCLR.bit.ADCINT1 = 1; //clear interrupt flag
    PieCtrlRegs.PIEACK.all = PIEACK_GROUP1;
}

void main(void)
{
    // PLL, WatchDog, enable Peripheral Clocks
    // This example function is found in the F2837xD_SysCtrl.c file.
    InitSysCtrl();

    InitGpio();
	
	// Blue LED on LaunchPad
    GPIO_SetupPinMux(31, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(31, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPASET.bit.GPIO31 = 1;

	// Red LED on LaunchPad
    GPIO_SetupPinMux(34, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(34, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPBSET.bit.GPIO34 = 1;

	// LED1 and PWM Pin
    GPIO_SetupPinMux(22, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(22, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPACLEAR.bit.GPIO22 = 1;
	
	// LED2
    GPIO_SetupPinMux(94, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(94, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPCCLEAR.bit.GPIO94 = 1;

	// LED3
    GPIO_SetupPinMux(95, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(95, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPCCLEAR.bit.GPIO95 = 1;

	// LED4
    GPIO_SetupPinMux(97, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(97, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPDCLEAR.bit.GPIO97 = 1;

	// LED5
    GPIO_SetupPinMux(111, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(111, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPDCLEAR.bit.GPIO111 = 1;

	// LED6
    GPIO_SetupPinMux(130, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(130, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPECLEAR.bit.GPIO130 = 1;

	// LED7	
    GPIO_SetupPinMux(131, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(131, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPECLEAR.bit.GPIO131 = 1;

	// LED8
    GPIO_SetupPinMux(25, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(25, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPACLEAR.bit.GPIO25 = 1;

	// LED9
    GPIO_SetupPinMux(26, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(26, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPACLEAR.bit.GPIO26 = 1;

	// LED10
    GPIO_SetupPinMux(27, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(27, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPACLEAR.bit.GPIO27 = 1;

	// LED11	
    GPIO_SetupPinMux(60, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(60, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPBCLEAR.bit.GPIO60 = 1;

	// LED12	
    GPIO_SetupPinMux(61, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(61, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPBCLEAR.bit.GPIO61 = 1;

	// LED13
    GPIO_SetupPinMux(157, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(157, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPECLEAR.bit.GPIO157 = 1;

	// LED14
    GPIO_SetupPinMux(158, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(158, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPECLEAR.bit.GPIO158 = 1;
	
	// LED15
    GPIO_SetupPinMux(159, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(159, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPECLEAR.bit.GPIO159 = 1;

	// LED16
    GPIO_SetupPinMux(160, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(160, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPFCLEAR.bit.GPIO160 = 1;

    //WIZNET Reset
    GPIO_SetupPinMux(0, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(0, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPASET.bit.GPIO0 = 1;

    //ESP8266 Reset
    GPIO_SetupPinMux(1, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(1, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPASET.bit.GPIO1 = 1;

	//SPIRAM  CS  Chip Select
    GPIO_SetupPinMux(19, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(19, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPASET.bit.GPIO19 = 1;

    //DRV8874 #1 DIR  Direction
    GPIO_SetupPinMux(29, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(29, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPASET.bit.GPIO29 = 1;

    //DRV8874 #2 DIR  Direction
    GPIO_SetupPinMux(32, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(32, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPBSET.bit.GPIO32 = 1;

    //DAN28027  CS  Chip Select
    GPIO_SetupPinMux(9, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(9, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPASET.bit.GPIO9 = 1;
	
    //MPU9250  CS  Chip Select
    GPIO_SetupPinMux(66, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(66, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPCSET.bit.GPIO66 = 1;
	
	//WIZNET  CS  Chip Select
    GPIO_SetupPinMux(125, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(125, GPIO_OUTPUT, GPIO_PUSHPULL);
    GpioDataRegs.GPDSET.bit.GPIO125 = 1;
	
    //PushButton 1
    GPIO_SetupPinMux(4, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(4, GPIO_INPUT, GPIO_PULLUP);

    //PushButton 2
    GPIO_SetupPinMux(5, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(5, GPIO_INPUT, GPIO_PULLUP);

    //PushButton 3
    GPIO_SetupPinMux(6, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(6, GPIO_INPUT, GPIO_PULLUP);

    //PushButton 4
    GPIO_SetupPinMux(7, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(7, GPIO_INPUT, GPIO_PULLUP);
	
	//Joy Stick Pushbutton
    GPIO_SetupPinMux(8, GPIO_MUX_CPU1, 0);
    GPIO_SetupPinOptions(8, GPIO_INPUT, GPIO_PULLUP);


    // Clear all interrupts and initialize PIE vector table:
    // Disable CPU interrupts
    DINT;

    // Initialize the PIE control registers to their default state.
    // The default state is all PIE interrupts disabled and flags
    // are cleared.
    // This function is found in the F2837xD_PieCtrl.c file.
    InitPieCtrl();

    // Disable CPU interrupts and clear all CPU interrupt flags:
    IER = 0x0000;
    IFR = 0x0000;

    // Initialize the PIE vector table with pointers to the shell Interrupt
    // Service Routines (ISR).
    // This will populate the entire table, even if the interrupt
    // is not used in this example.  This is useful for debug purposes.
    // The shell ISR routines are found in F2837xD_DefaultIsr.c.
    // This function is found in F2837xD_PieVect.c.
    InitPieVectTable();

    // Interrupts that are used in this example are re-mapped to
    // ISR functions found within this project
    EALLOW;  // This is needed to write to EALLOW protected registers
    PieVectTable.TIMER0_INT = &cpu_timer0_isr;
    PieVectTable.TIMER1_INT = &cpu_timer1_isr;
    PieVectTable.TIMER2_INT = &cpu_timer2_isr;
    PieVectTable.SCIA_RX_INT = &RXAINT_recv_ready;
    PieVectTable.SCIB_RX_INT = &RXBINT_recv_ready;
    PieVectTable.SCIC_RX_INT = &RXCINT_recv_ready;
    PieVectTable.SCID_RX_INT = &RXDINT_recv_ready;
    PieVectTable.SCIA_TX_INT = &TXAINT_data_sent;
    PieVectTable.SCIB_TX_INT = &TXBINT_data_sent;
    PieVectTable.SCIC_TX_INT = &TXCINT_data_sent;
    PieVectTable.SCID_TX_INT = &TXDINT_data_sent;
    PieVectTable.ADCA1_INT = &ADCA_ISR; // LLA - HW3: call ADCA_ISR when ADCA1 flags
    PieVectTable.EMIF_ERROR_INT = &SWI_isr;
    EDIS;    // This is needed to disable write to EALLOW protected registers


    // Initialize the CpuTimers Device Peripheral. This function can be
    // found in F2837xD_CpuTimers.c
    InitCpuTimers();

    // Configure CPU-Timer 0, 1, and 2 to interrupt every given period:
    // 200MHz CPU Freq,                       Period (in uSeconds)
    ConfigCpuTimer(&CpuTimer0, LAUNCHPAD_CPU_FREQUENCY, 10000);
    ConfigCpuTimer(&CpuTimer1, LAUNCHPAD_CPU_FREQUENCY, 20000);
    ConfigCpuTimer(&CpuTimer2, LAUNCHPAD_CPU_FREQUENCY, 40000);

    // Enable CpuTimer Interrupt bit TIE
    CpuTimer0Regs.TCR.all = 0x4000;
    CpuTimer1Regs.TCR.all = 0x4000;
    CpuTimer2Regs.TCR.all = 0x4000;

	init_serialSCIA(&SerialA,115200);

    // LLA - HW3: EPWM5 used only as a 1ms timer (no PWM output) to trigger the ADCA joystick conversions, copied from Lab 4
    EALLOW;
    EPwm5Regs.ETSEL.bit.SOCAEN = 0; // Disable SOC on A group
    EPwm5Regs.TBCTL.bit.CTRMODE = 3; // freeze counter
    EPwm5Regs.ETSEL.bit.SOCASEL = 2; // Select Event when counter equal to PRD
    EPwm5Regs.ETPS.bit.SOCAPRD = 1; // Generate pulse on 1st event (“pulse” is the same as “trigger”)
    EPwm5Regs.TBCTR = 0x0; // Clear counter
    EPwm5Regs.TBPHS.bit.TBPHS = 0x0000; // Phase is 0
    EPwm5Regs.TBCTL.bit.PHSEN = 0; // Disable phase loading
    EPwm5Regs.TBCTL.bit.CLKDIV = 0; // divide by 1 50Mhz Clock
    EPwm5Regs.TBPRD = 50000; // Set Period to 1ms sample. Input clock is 50MHz. (LLA: 50MHz / 50000 = 1000Hz)
    // Notice here that we are not setting CMPA or CMPB because we are not using the PWM signal
    EPwm5Regs.ETSEL.bit.SOCAEN = 1; //enable SOCA
    EPwm5Regs.TBCTL.bit.CTRMODE = 0; //unfreeze, and enter up count mode
    EDIS;

    EALLOW;
    //write configurations for all ADCs ADCA, ADCB, ADCC, ADCD
    AdcaRegs.ADCCTL2.bit.PRESCALE = 6; //set ADCCLK divider to /4
    AdcbRegs.ADCCTL2.bit.PRESCALE = 6; //set ADCCLK divider to /4
    AdccRegs.ADCCTL2.bit.PRESCALE = 6; //set ADCCLK divider to /4
    AdcdRegs.ADCCTL2.bit.PRESCALE = 6; //set ADCCLK divider to /4
    AdcSetMode(ADC_ADCA, ADC_RESOLUTION_12BIT, ADC_SIGNALMODE_SINGLE); //read calibration settings
    AdcSetMode(ADC_ADCB, ADC_RESOLUTION_12BIT, ADC_SIGNALMODE_SINGLE); //read calibration settings
    AdcSetMode(ADC_ADCC, ADC_RESOLUTION_12BIT, ADC_SIGNALMODE_SINGLE); //read calibration settings
    AdcSetMode(ADC_ADCD, ADC_RESOLUTION_12BIT, ADC_SIGNALMODE_SINGLE); //read calibration settings
    //Set pulse positions to late
    AdcaRegs.ADCCTL1.bit.INTPULSEPOS = 1;
    AdcbRegs.ADCCTL1.bit.INTPULSEPOS = 1;
    AdccRegs.ADCCTL1.bit.INTPULSEPOS = 1;
    AdcdRegs.ADCCTL1.bit.INTPULSEPOS = 1;
    //power up the ADCs
    AdcaRegs.ADCCTL1.bit.ADCPWDNZ = 1;
    AdcbRegs.ADCCTL1.bit.ADCPWDNZ = 1;
    AdccRegs.ADCCTL1.bit.ADCPWDNZ = 1;
    AdcdRegs.ADCCTL1.bit.ADCPWDNZ = 1;
    //delay for 1ms to allow ADC time to power up
    DELAY_US(1000);
    //Select the channels to convert and end of conversion flag
    // LLA - HW3: ADCA samples the joystick, SOC0 = ADCINA2, SOC1 = ADCINA3, both triggered by EPWM5 every 1ms (same as Lab 4)
    AdcaRegs.ADCSOC0CTL.bit.CHSEL = 2; //SOC0 converts ADCINA2 (joystick)
    AdcaRegs.ADCSOC0CTL.bit.ACQPS = 99; //sample window is acqps + 1 SYSCLK cycles = 500ns
    AdcaRegs.ADCSOC0CTL.bit.TRIGSEL = 0x0D;// EPWM5 ADCSOCA (trigger 13 = 0x0D) will trigger SOC0
    AdcaRegs.ADCSOC1CTL.bit.CHSEL = 3; //SOC1 converts ADCINA3 (joystick)
    AdcaRegs.ADCSOC1CTL.bit.ACQPS = 99; //sample window is acqps + 1 SYSCLK cycles = 500ns
    AdcaRegs.ADCSOC1CTL.bit.TRIGSEL =  0x0D;// EPWM5 ADCSOCA will trigger SOC1
    AdcaRegs.ADCINTSEL1N2.bit.INT1SEL = 1; //SOC1 is the last converted, so ADCA1 flags after both channels are done
    AdcaRegs.ADCINTSEL1N2.bit.INT1E = 1; //enable INT1 flag
    AdcaRegs.ADCINTFLGCLR.bit.ADCINT1 = 1; //make sure INT1 flag is cleared
    EDIS;

    // LLA - HW3: EPWM8A setup for the latch servo, copied from Lab 3 Exercise 3 (only the A channel, one servo)
    // TBPRD is 16 bits (max 65535). At 50MHz a 50Hz period needs 1,000,000 counts, which doesn't fit, so CLKDIV
    // slows the clock down by 16 and 62500 counts fits.
    EPwm8Regs.TBPHS.bit.TBPHS = 0; //set the phase to zero
    EPwm8Regs.TBCTL.bit.CTRMODE = 0; //count up mode
    EPwm8Regs.TBCTL.bit.FREE_SOFT = 3; //free run, so the PWM keeps running when a breakpoint stops the code
    EPwm8Regs.TBCTL.bit.PHSEN = 0; //disable phase loading
    EPwm8Regs.TBCTL.bit.CLKDIV = 4; //CLKDIV = 4 (binary 100) divides the clock by 2^4 = 16, so TBCTR counts at 3.125MHz
    EPwm8Regs.TBCTR = 0; //start the time base counter at 0
    EPwm8Regs.TBPRD = 62500; //set period to 20 milliseconds = 50Hz (3.125MHz / 50Hz = 62500)
    EPwm8Regs.CMPA.bit.CMPA = SERVO_LOCKED; //start locked
    EPwm8Regs.AQCTLA.bit.CAU = 1; // A: signal pin be cleared when the TBCTR register reaches the value in CMPA
    EPwm8Regs.AQCTLA.bit.ZRO = 2; // A: pin be set when the TBCTR register is zero

    // LLA - HW3: EPWM9A setup for the buzzer, copied from Lab 3 Exercise 4. 50% square wave, TBPRD sets the note
    // so the song.h note #defines work as is (TBPRD = ((50MHz/2)/2)/freq).
    EPwm9Regs.TBPHS.bit.TBPHS = 0; //set the phase to zero (not used since PHSEN = 0, kept to match the other channels)
    EPwm9Regs.TBCTL.bit.CTRMODE = 0; //count up mode
    EPwm9Regs.TBCTL.bit.FREE_SOFT = 3; //free run, so the PWM keeps running when a breakpoint stops the code
    EPwm9Regs.TBCTL.bit.PHSEN = 0; //disable phase loading
    EPwm9Regs.TBCTL.bit.CLKDIV = 1; //divide by 2, needed for the note #defines
    EPwm9Regs.TBCTR = 0; //start the time base counter at 0
    EPwm9Regs.TBPRD = 2500; //starting period, buzzerOn() changes TBPRD to each note
    EPwm9Regs.AQCTLA.bit.CAU = 0; //do nothing when TBCTR reaches CMPA, CMPA is not used
    EPwm9Regs.AQCTLA.bit.ZRO = 3; //toggle the pin when TBCTR = 0, this makes the 50% square wave

    // LLA - HW3: set the PinMux so EPWM8A is used instead of GPIO14 (mux index 1)
    GPIO_SetupPinMux(14, GPIO_MUX_CPU1, 1); //GPIO PinName, CPU, Mux Index

    // LLA - HW3: GPIO16 starts as a low GPIO so the buzzer is quiet at power up. buzzerOn() muxes it to EPWM9A.
    buzzerOff();

    // disable the pull-up resistors on the PWM output pins to save power (code given in Lab 3)
    EALLOW; // Below are protected registers
    GpioCtrlRegs.GPAPUD.bit.GPIO14 = 1; // For EPWM8A
    GpioCtrlRegs.GPAPUD.bit.GPIO16 = 1; // For EPWM9A
    EDIS;

    // Enable CPU int1 which is connected to CPU-Timer 0, CPU int13
    // which is connected to CPU-Timer 1, and CPU int 14, which is connected
    // to CPU-Timer 2:  int 12 is for the SWI.  
    IER |= M_INT1;
    IER |= M_INT8;  // SCIC SCID
    IER |= M_INT9;  // SCIA
    IER |= M_INT12;
    IER |= M_INT13;
    IER |= M_INT14;

    // Enable TINT0 in the PIE: Group 1 interrupt 7
    PieCtrlRegs.PIEIER1.bit.INTx7 = 1;
	// Enable SWI in the PIE: Group 12 interrupt 9
    PieCtrlRegs.PIEIER12.bit.INTx9 = 1;

    // LLA - HW3: enable ADCA1, PIE interrupt 1.1 from Table 3-2 PIE channel mapping (INT1 already enabled by IER |= M_INT1)
    PieCtrlRegs.PIEIER1.bit.INTx1 = 1;

	init_serialSCIC(&SerialC,115200);
	init_serialSCID(&SerialD,115200);
    // Enable global Interrupts and higher priority real-time debug events
    EINT;  // Enable Global interrupt INTM
    ERTM;  // Enable Global realtime interrupt DBGM

    
    // IDLE loop. Just sit and loop forever (optional):
    while(1)
    {
        if (UARTPrint == 1 ) {
            // LLA - HW3: raw counts are what JOY_CENTER_X/Y and DEADBAND are in, volts just to compare with Lab 4.
            // Only the first numdigits of entered[] mean anything, the rest are left over from the last code.
            // pb is the debounced button bits (1 = PB1, 2 = PB2, 4 = PB3, 8 = PB4) to check which button is which.
            // combo is the saved code, printed so it can be checked after PROGRAM mode (anyone on the serial port can see it).
            serial_printf(&SerialA,"X: %d Y: %d (%.3fV %.3fV) dx: %d dy: %d state: %s digits: %d entered: %d%d%d%d pb: %d combo: %d%d%d%d\r\n",
                          adca1result, adca0result, adca1result*(3.0/4096.0), adca0result*(3.0/4096.0), joydx, joydy,
                          statenames[lockstate], numdigits, entered[0], entered[1], entered[2], entered[3], pb_state,
                          combo[0], combo[1], combo[2], combo[3]);
            UARTPrint = 0;
        }
    }
}


// SWI_isr,  Using this interrupt as a Software started interrupt
__interrupt void SWI_isr(void) {

    // These three lines of code allow SWI_isr, to be interrupted by other interrupt functions
	// making it lower priority than all other Hardware interrupts.  
	PieCtrlRegs.PIEACK.all = PIEACK_GROUP12;
    asm("       NOP");                    // Wait one cycle
    EINT;                                 // Clear INTM to enable interrupts
	
	
	
    // Insert SWI ISR Code here.......
	
	
    numSWIcalls++;
    
    DINT;

}

// cpu_timer0_isr - CPU Timer0 ISR
__interrupt void cpu_timer0_isr(void)
{
    numTimer0calls++;

//    if ((numTimer0calls%50) == 0) {
//        PieCtrlRegs.PIEIFR12.bit.INTx9 = 1;  // Manually cause the interrupt for the SWI
//    }

    if ((numTimer0calls%25) == 0) {
        //displayLEDletter(LEDdisplaynum); // LLA - HW3: commented out, ADCA_ISR owns the LED rows now
        LEDdisplaynum++;
        if (LEDdisplaynum == 0xFFFF) {  // prevent roll over exception
            LEDdisplaynum = 0;
        }
    }

    if ((numTimer0calls%50) == 0) {
		// Blink LaunchPad Red LED
		GpioDataRegs.GPBTOGGLE.bit.GPIO34 = 1;
    }


    // Acknowledge this interrupt to receive more interrupts from group 1
    PieCtrlRegs.PIEACK.all = PIEACK_GROUP1;
}

// cpu_timer1_isr - CPU Timer1 ISR
__interrupt void cpu_timer1_isr(void)
{
		
    numTimer1calls++;
}

// cpu_timer2_isr CPU Timer2 ISR
__interrupt void cpu_timer2_isr(void)
{
	// Blink LaunchPad Blue LED
    GpioDataRegs.GPATOGGLE.bit.GPIO31 = 1;

    numTimer2calls++;

	if ((numTimer2calls % 10) == 0) {
		//UARTPrint = 1; // LLA - HW3: commented out so only ADCA_ISR's 100ms print runs
	}
}


// SetLEDRowsOnOff and ReadPushButtons copied unchanged from Lab 2 (lab2_main.c)

// Ex 1.4a: Sets the five LED rows from the 5 lowest bits of rows (bit 0 = bottom row,
// bit 4 = top row, matching the handout). Each if ANDs rows
// with one bit mask (0x1, 0x2, 0x4, 0x8, 0x10). If the bit is set, that row's three LEDs
// turn on with GP?SET; otherwise they turn off with GP?CLEAR. Higher bits are ignored,
// so values above 31 wrap around (32 displays the same as 0).
void SetLEDRowsOnOff(int16_t rows){
    //bit 0: bottom row (LED5, LED10, LED15)
    if ((rows & 0x1) == 0x1) {
        //turning on bottom row
        GpioDataRegs.GPDSET.bit.GPIO111 = 1;
        GpioDataRegs.GPASET.bit.GPIO27 = 1;
        GpioDataRegs.GPESET.bit.GPIO159 = 1;

    } else {
        //turning off bottom row
        GpioDataRegs.GPDCLEAR.bit.GPIO111 = 1;
        GpioDataRegs.GPACLEAR.bit.GPIO27 = 1;
        GpioDataRegs.GPECLEAR.bit.GPIO159 = 1;
    }

    //bit 1: second row from the bottom (LED4, LED9, LED14)
    if ((rows & 0x2) == 0x2) {
        //turning on second row from the bottom
        GpioDataRegs.GPDSET.bit.GPIO97 = 1;
        GpioDataRegs.GPASET.bit.GPIO26 = 1;
        GpioDataRegs.GPESET.bit.GPIO158 = 1;

    } else {
        //turning off second row from the bottom
        GpioDataRegs.GPDCLEAR.bit.GPIO97 = 1;
        GpioDataRegs.GPACLEAR.bit.GPIO26 = 1;
        GpioDataRegs.GPECLEAR.bit.GPIO158 = 1;
    }
    //bit 2: middle row (LED3, LED8, LED13)
    if ((rows & 0x4) == 0x4) {
        //turning on middle row
        GpioDataRegs.GPCSET.bit.GPIO95 = 1;
        GpioDataRegs.GPASET.bit.GPIO25 = 1;
        GpioDataRegs.GPESET.bit.GPIO157 = 1;

    } else {
        //turning off middle row
        GpioDataRegs.GPCCLEAR.bit.GPIO95 = 1;
        GpioDataRegs.GPACLEAR.bit.GPIO25 = 1;
        GpioDataRegs.GPECLEAR.bit.GPIO157 = 1;
    }
    //bit 3: second row from the top (LED2, LED7, LED12)
    if ((rows & 0x8) == 0x8) {
        //turning on second row from the top
        GpioDataRegs.GPCSET.bit.GPIO94 = 1;
        GpioDataRegs.GPESET.bit.GPIO131 = 1;
        GpioDataRegs.GPBSET.bit.GPIO61 = 1;

    } else {
        //turning off second row from the top
        GpioDataRegs.GPCCLEAR.bit.GPIO94 = 1;
        GpioDataRegs.GPECLEAR.bit.GPIO131 = 1;
        GpioDataRegs.GPBCLEAR.bit.GPIO61 = 1;
    }

    //bit 4: top row (LED1, LED6, LED11)
    if ((rows & 0x10) == 0x10) {
        //turning on top row
        GpioDataRegs.GPASET.bit.GPIO22 = 1;
        GpioDataRegs.GPESET.bit.GPIO130 = 1;
        GpioDataRegs.GPBSET.bit.GPIO60 = 1;

    } else {
        //turning off top row
        GpioDataRegs.GPACLEAR.bit.GPIO22 = 1;
        GpioDataRegs.GPECLEAR.bit.GPIO130 = 1;
        GpioDataRegs.GPBCLEAR.bit.GPIO60 = 1;
    }
}

// Ex 1.4b: Returns the four button states in bits 0-3. The pins have pull-ups, so a
// pressed button reads 0. Each pressed button ORs its bit (0x1, 0x2, 0x4, 0x8) into pb,
// so several buttons can show as pressed at once.
int16_t ReadPushButtons(void){
    int16_t pb = 0;
    //pb1
    if (GpioDataRegs.GPADAT.bit.GPIO4 == 0)
        pb = pb | 0x1;
    //pb2
    if (GpioDataRegs.GPADAT.bit.GPIO5 == 0)
        pb = pb | 0x2;
    //pb3
    if (GpioDataRegs.GPADAT.bit.GPIO6 == 0)
        pb = pb | 0x4;
    //pb4
    if (GpioDataRegs.GPADAT.bit.GPIO7 == 0)
        pb = pb | 0x8;
    return pb;
}

// LLA - HW3: start a note. GPIO16 goes back to EPWM9A (mux index 5) in case buzzerOff() made it a GPIO.
void buzzerOn(uint16_t note){
    GPIO_SetupPinMux(16, GPIO_MUX_CPU1, 5); //GPIO PinName, CPU, Mux Index
    EPwm9Regs.TBPRD = note;
    buzzeron = 1;
}

// LLA - HW3: same as the end of the song in Lab 3. Switch GPIO16 from EPWM9A back to a GPIO and set it low,
// just setting TBPRD can't make it quiet, the pin keeps toggling.
void buzzerOff(void){
    GPIO_SetupPinMux(16, GPIO_MUX_CPU1, 0); //GPIO PinName, CPU, Mux Index
    GPIO_SetupPinOptions(16, GPIO_OUTPUT, GPIO_PUSHPULL); //GPIO16 as an output
    GpioDataRegs.GPACLEAR.bit.GPIO16 = 1; //set GPIO16 low so the buzzer is quiet
    buzzeron = 0;
}

// LLA - HW3: start a tune from its first note, ADCA_ISR plays it. A new tune replaces whatever was playing.
void playTune(uint16_t *notes, int16_t length, int16_t loop){
    tune = notes;
    tune_length = length;
    tune_index = 0;
    tune_ms = 0;
    tune_loop = loop;
}

void stopTune(void){
    tune_length = 0;
    tune_index = 0;
}

// LLA - HW3: everything that has to happen once when the lock changes state goes here, so the
// state machine in ADCA_ISR only has to decide when.
void setLockState(int16_t newstate){
    lockstate = newstate;
    statetimer = 0;
    numdigits = 0;
    if (newstate == LOCKED) {
        EPwm8Regs.CMPA.bit.CMPA = SERVO_LOCKED;
        stopTune();
    } else if (newstate == UNLOCKED) {
        EPwm8Regs.CMPA.bit.CMPA = SERVO_UNLOCKED;
        playTune(successtune, 8, 0);
    } else if (newstate == ALARM) {
        playTune(alarmtune, 10, 1); // loops until the lockout is over
    } else if (newstate == PROGRAM) {
        playTune(programtune, 6, 0);
    }
}

