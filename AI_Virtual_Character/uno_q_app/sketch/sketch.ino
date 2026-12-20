// =====================================
// UNO Q (STM32 MCU) - countdown 3,2,1 and result face on the LED matrix
// Python calls board_event(kind, value) through the Bridge
//   kind 0 = go back to idle
//   kind 1 = start the countdown (3, 2, 1, then "!")
//   kind 2 = show the result face, value: 0 = draw, 1 = player wins, 2 = player loses
// =====================================

#include <Arduino_LED_Matrix.h>
#include "Arduino_RouterBridge.h"

Arduino_LED_Matrix matrix;

const uint8_t ROWS = 8;
const uint8_t COLS = 13;
const uint8_t FRAME_SIZE = ROWS * COLS;

uint8_t frame[FRAME_SIZE];

// ---------- Full pictures: 8 rows x 13 columns, '#' = LED on ----------

// Player wins: smiling face
const char* const ART_SMILE[ROWS] = {
  "...#######...",
  "..#.......#..",
  "..#.#...#.#..",
  "..#.......#..",
  "..#.#...#.#..",
  "..#..###..#..",
  "...#######...",
  "............."
};

// Player loses: crying face (eyes with tears, frown)
const char* const ART_CRY[ROWS] = {
  "...#######...",
  "..#.......#..",
  "..#.#...#.#..",
  "..#.#...#.#..",
  "..#..###..#..",
  "..#.#...#.#..",
  "...#######...",
  "............."
};

// Draw: neutral face (flat mouth)
const char* const ART_NEUTRAL[ROWS] = {
  "...#######...",
  "..#.......#..",
  "..#.#...#.#..",
  "..#.......#..",
  "..#.#####.#..",
  "..#.......#..",
  "...#######...",
  "............."
};

// Idle: a small dot in the middle
const char* const ART_IDLE[ROWS] = {
  ".............",
  ".............",
  ".............",
  "......#......",
  "......#......",
  ".............",
  ".............",
  "............."
};

// ---------- Big digits: 7 rows x 5 columns, drawn in the middle ----------

const uint8_t DIGIT_ROWS = 7;
const uint8_t DIGIT_COLS = 5;

const char* const DIGIT_3[DIGIT_ROWS] = {
  "####.",
  "....#",
  "....#",
  ".###.",
  "....#",
  "....#",
  "####."
};

const char* const DIGIT_2[DIGIT_ROWS] = {
  ".###.",
  "#...#",
  "....#",
  "...#.",
  "..#..",
  ".#...",
  "#####"
};

const char* const DIGIT_1[DIGIT_ROWS] = {
  "..#..",
  ".##..",
  "..#..",
  "..#..",
  "..#..",
  "..#..",
  ".###."
};

const char* const GLYPH_GO[DIGIT_ROWS] = {
  "..#..",
  "..#..",
  "..#..",
  "..#..",
  "..#..",
  ".....",
  "..#.."
};

void showFrame() {
  matrix.draw(frame);
}

void drawArt(const char* const* art) {
  for (uint8_t y = 0; y < ROWS; y++) {
    for (uint8_t x = 0; x < COLS; x++) {
      frame[y * COLS + x] = (art[y][x] == '#') ? 7 : 0;
    }
  }
  showFrame();
}

void drawGlyph(const char* const* glyph) {
  const uint8_t xOffset = (COLS - DIGIT_COLS) / 2;   // 4
  for (uint8_t i = 0; i < FRAME_SIZE; i++) frame[i] = 0;

  for (uint8_t y = 0; y < DIGIT_ROWS; y++) {
    for (uint8_t x = 0; x < DIGIT_COLS; x++) {
      frame[y * COLS + (x + xOffset)] = (glyph[y][x] == '#') ? 7 : 0;
    }
  }
  showFrame();
}

void drawResult(int value) {
  if (value == 1) drawArt(ART_SMILE);        // player wins
  else if (value == 2) drawArt(ART_CRY);     // player loses
  else drawArt(ART_NEUTRAL);                 // draw
}

// ---------- Bridge function (called from Python) ----------
// It only stores the request. loop() does the drawing.

volatile int pendingKind = 0;
volatile int pendingValue = 0;
volatile bool hasPending = false;

void board_event(int kind, int value) {
  pendingKind = kind;
  pendingValue = value;
  hasPending = true;
}

// ---------- State machine (no delay, so the Bridge is never blocked) ----------

enum Phase { IDLE, COUNTDOWN, WAITING, RESULT };

Phase phase = IDLE;
int digit = 3;
unsigned long phaseStart = 0;

const unsigned long DIGIT_MS   = 1000;   // 1 second per number
const unsigned long WAIT_MS    = 4000;   // wait this long for the result after "!"
const unsigned long RESULT_MS  = 4000;   // show the result face this long

void showDigit(int d) {
  if (d == 3) drawGlyph(DIGIT_3);
  else if (d == 2) drawGlyph(DIGIT_2);
  else drawGlyph(DIGIT_1);
}

void setup() {
  matrix.begin();
  matrix.setGrayscaleBits(3);      // brightness values 0..7
  matrix.clear();
  drawArt(ART_IDLE);

  Bridge.begin();
  Bridge.provide("board_event", board_event);
}

void loop() {
  unsigned long now = millis();

  if (hasPending) {
    int kind = pendingKind;
    int value = pendingValue;
    hasPending = false;

    if (kind == 1) {                 // start the countdown
      phase = COUNTDOWN;
      digit = 3;
      phaseStart = now;
      showDigit(digit);
    } else if (kind == 2) {          // show the result face
      phase = RESULT;
      phaseStart = now;
      drawResult(value);
    } else {                         // back to idle
      phase = IDLE;
      drawArt(ART_IDLE);
    }
  }

  if (phase == COUNTDOWN && now - phaseStart >= DIGIT_MS) {
    digit--;
    phaseStart = now;
    if (digit >= 1) {
      showDigit(digit);
    } else {
      phase = WAITING;               // after 1 comes "!" (GO), then the result
      drawGlyph(GLYPH_GO);
    }
  } else if (phase == WAITING && now - phaseStart >= WAIT_MS) {
    phase = IDLE;
    drawArt(ART_IDLE);
  } else if (phase == RESULT && now - phaseStart >= RESULT_MS) {
    phase = IDLE;
    drawArt(ART_IDLE);
  }
}
