/* The line in which a name is typed: it is drawn anew with each letter. Dots stand where letters may still come. */
#include <string.h>
#include "game.h"
#include "texts.h"

#define typed WORD(0x9662)                      /* so many letters */
#define LETTERS (wram + 0x1B86)                 /* what was typed, with a 0 behind it */
#define PICTURES (wram + 0x1B56)                /* numbers in the font */
#define LETTER_WIDTHS (wram + 0x1B6E)
#define LETTER_WIDTH(c) width_of_letter(c, NORMAL_FONT)
enum { C_DOT = 0x53, C_NEXT = 0x70 };           /* a dot, and a larger one where the next letter comes */

static int number_of(uint16_t c) { return (c - FIRST_LETTER) & 0x7F; }

static void set_letter(int i, uint16_t c) {
    LETTERS[i] = c == C_NEXT ? 0 : c;
    PICTURES[i] = number_of(c);
    LETTER_WIDTHS[i] = LETTER_WIDTH(c);
}

static void draw_line(int most) {
    window_t *w = &WINDOWS[slot_of(current_window)];
    pen_x = pen_column = 0;
    memset(letter_columns(0), 0xFF, 0x340);
    shown_x = shown_upper = 0;
    int i = 0;
    if (ARABIC) i = draw_word(LETTERS, typed);
    for (; i < most; i++) {
        if (ARABIC) { draw_sign(PICTURES[i] + FIRST_LETTER); continue; }
        font_t f = font_of(NORMAL_FONT);
        uint32_t picture = f.pictures + PICTURES[i] * f.size;
        int width = LETTER_WIDTHS[i];
        for (; width >= 8; width -= 8, picture += f.height) draw_letter(8, f.height, picture);
        draw_letter(width, f.height, picture);
    }
    w->column = 0;
    for (int k = 0; k <= w->width; k++) {
        copy_to_picture(0x7700 + 16 * k, 0x3492 + 32 * k, 16);
        copy_to_picture(0x7708 + 16 * k, 0x34A2 + 32 * k, 16);
    }
    WORD(0x9E2B) = 1;
    for (int k = 0; k <= w->width; k++) put_tiles(0x2E0 + 2 * k, 0x2E1 + 2 * k);
}

/* a letter, or NONE to take the last one away. -> 1: there was none */
static int type_letter(int most, uint16_t c) {
    call_game(0xC08756);
    if (c == NONE) {
        if (!typed) return 1;
        if (typed < most) set_letter(typed, C_DOT);
        typed--;
        set_letter(typed, C_NEXT);
    } else {
        if (most - 1 < typed) return 0;
        set_letter(typed, c);
        if (++typed < most) set_letter(typed, C_NEXT);
    }
    draw_line(most);
    if (slot_of(current_window) != last_window) windows_changed = 1;
    if ((text_sound == 2 || (text_sound != 3 && !bullets)) && !no_waiting && c != C_BLANK) play_sound(7);
    for (int n = text_delay + 1; n; n--) wait_frame();
    return 0;
}

/* the line at first: with a name, or empty */
static void begin_line(uint16_t name, int most) {
    memset(LETTER_WIDTHS, 0, 24);
    int i = 0;
    for (uint8_t c; (c = BYTE(name + i)) && i != most; i++) {
        set_letter(i, c);
        if (!ARABIC) print_letter(NORMAL_FONT, c);
    }
    typed = i;
    if (i < most) {
        PICTURES[i] = C_NEXT - FIRST_LETTER;
        LETTER_WIDTHS[i] = 6;
        LETTERS[i] = 0;
        if (!ARABIC) print_letter(NORMAL_FONT, C_NEXT);
        for (i++; i < most; i++) {
            PICTURES[i] = LETTER_WIDTHS[i] = 3;
            if (!ARABIC) print_letter(NORMAL_FONT, C_DOT);
        }
    }
    if (ARABIC) draw_line(most);
}

static void begin_empty(int most) {
    memset(letter_columns(0), 0xFF, 0x680);
    typed = 0;
    memset(LETTERS, 0, 24);
    if (!ARABIC) print_letter(NORMAL_FONT, C_NEXT);
    PICTURES[0] = C_NEXT - FIRST_LETTER;
    for (int i = 1; i < most; i++) {
        PICTURES[i] = 3;
        LETTER_WIDTHS[i] = LETTER_WIDTH(C_DOT);
        if (!ARABIC) print_letter(NORMAL_FONT, C_DOT);
    }
    if (ARABIC) draw_line(most);
}

/* the letter of a key: the keyboard's page, and the place of the cursor in steps of 2 columns */
static uint8_t key(int column, int row, int page) {
    if (ARABIC) return arabic_key(column, row);
    return mem_peek(peek24(0xEFA6D3 + 4 * page) + mem_peek(0xC20912 + 14 * row + column));
}

ENTRY(f_C442AC, .keeps = A) { cpu.a = type_letter(cpu.x, cpu.y); }
ENTRY(f_C440B5) { begin_line(cpu.a, cpu.x); }
ENTRY(f_C441B7) { begin_empty(cpu.a); }
ENTRY(f_C4406A, .keeps = A) { cpu.a = key(cpu.a, cpu.x, cpu.y); }
