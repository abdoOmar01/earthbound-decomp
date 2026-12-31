/* Letters: they have different widths, so they are drawn into a strip of 52 columns, 8 pixels wide each, and the
 * columns are given tiles in the picture's memory as they fill up. */
#include <string.h>
#include "game.h"
#include "texts.h"

#define BACKGROUND 0xFF                 /* color 3; letters are cut out of it */

/* ---- tiles of the picture's memory ---- */
void free_tile(uint16_t tile) {
    tile &= 0x3FF;
    if (!mem_peek(0xC43915 + tile)) used_tiles(tile >> 4) &= ~(1 << (tile & 15));       /* the others are frames and signs */
}
void let_tile_go(uint16_t tile) {
    tile &= 0x3FF;
    if (tile && tile != EMPTY_TILE) free_tile(tile);
}

uint16_t find_tile(void) {
    for (int i = 4; i < 32; i++)
        for (int bit = 15; bit >= 0; bit--)
            if (!(used_tiles(i) >> bit & 1)) {
                used_tiles(i) |= 1 << bit;
                return i * 16 + bit;
            }
    call_game(0xC40085);                /* none is left: the game gives up with a message */
    return cpu.a;
}

/* ---- the strip ---- */
void draw_letter(int width, int height, uint32_t picture) {
    int shift = pen_x & 7;
    uint8_t *column = letter_columns(pen_column);
    if (!shift) memset(column, BACKGROUND, 2 * height);
    for (int y = 0; y < height; y++) column[2 * y + 1] &= mem_peek(picture + y) >> shift | ~(0xFF >> shift);
    pen_x += width;
    if (pen_x >= 8 * LETTER_COLUMNS) pen_x -= 8 * LETTER_COLUMNS;
    if (pen_x >> 3 == pen_column) return;
    pen_column = pen_x >> 3;
    column = letter_columns(pen_column);
    memset(column, BACKGROUND, 2 * height);
    if (shift)
        for (int y = 0; y < height; y++) column[2 * y + 1] = mem_peek(picture + y) << (8 - shift) | ((1 << (8 - shift)) - 1);
}

static void show_column(uint16_t column, uint16_t upper, uint16_t lower) {
    copy_to_picture(0x6000 + 8 * upper, 0x3492 + 32 * column, 16);
    copy_to_picture(0x6000 + 8 * lower, 0x3492 + 32 * column + 16, 16);
    WORD(0x9E2B) = ~WORD(0x0D) & 0x80;
}

/* What has been drawn since the last time gets into the window */
void show_letters(void) {
    uint16_t to = pen_x >> 3, column = shown_x >> 3;
    if (shown_upper) show_column(column, shown_upper, shown_lower);
    else column--;
    while (column != to) {
        shown_upper = find_tile();
        shown_lower = find_tile();
        if (++column == LETTER_COLUMNS) column = 0;
        show_column(column, shown_upper, shown_lower);
        put_tiles(shown_upper, shown_lower);
    }
    shown_x = pen_x;
}

/* two tiles, one above the other, where the cursor is */
void put_tiles(uint16_t upper, uint16_t lower) {
    if (current_window == NONE || slot_of(current_window) == NONE) return;
    window_t *w = &WINDOWS[slot_of(current_window)];
    uint16_t column = w->column, row = w->row, look = w->look;
    if (column == w->width) {
        column = 0;
        if (row != w->height / 2 - 1) row++;
        else {
            if (BYTE(0xB49D)) goto end;
            scroll(current_window);
        }
        if (WORD(0x5E6E)) line_was_full = 1;
    }
    if (bullets && !column && (upper == C_BLANK || upper == C_AT)) {
        if (bullets == 1) goto end;
        if (bullets == 2) upper = C_BLANK;
    }
    uint16_t cell = w->tiles + row * w->width * 4 + column * 2;
    if (WORD(cell)) let_tile_go(WORD(cell));
    WORD(cell) = (upper == C_CURSOR_2 ? 0xC00 : look) + upper;
    cell += w->width * 2;
    if (WORD(cell)) let_tile_go(WORD(cell));
    WORD(cell) = (lower == C_CURSOR_2 ? 0xC00 : look) + lower;
    column++;
end:
    w->column = column;
    w->row = row;
}

void forget_letters(void) {
    shown_upper = shown_x = 0;
    if (ARABIC) arabic_begins();
}

/* The next letter begins in a column of its own */
void new_column(void) {
    if (++pen_column < LETTER_COLUMNS) pen_x = 8 * pen_column;
    else pen_x = pen_column = 0;
    shown_upper = 0;
    shown_x = pen_x;
    if (ARABIC) arabic_begins();
}

static void skip_pixels(int n) {
    pen_x += n;
    memset(letter_columns(pen_column), BACKGROUND, 32);
}

/* ---- the cursor ---- */
void move_to(uint16_t column, uint16_t row) {           /* of the current window */
    new_column();
    window_t *w = &WINDOWS[slot_of(current_window)];
    w->column = column;
    w->row = row;
}

static void move_and_skip(uint16_t column, uint16_t row) {
    move_to(column, row);
    if (!pixels_to_skip) return;
    skip_pixels(pixels_to_skip);
    BYTE(0x5E73) = pixels_to_skip;
    pixels_to_skip = 0;
}

void move_to_pixel(uint16_t x, uint16_t row) {
    pixels_to_skip = x & 7;
    move_and_skip(x >> 3, row);
}

/* before a choice of a menu: its bullet, and the pixels that center it */
void indent(const option_t *o, uint16_t column, uint16_t row) {
    move_to(column, row);
    if (o->indent) skip_pixels(o->indent);
    BYTE(0x5E79) = 0;
}
void begin_option(const option_t *o) {
    move_to(o->column, o->row);
    print_sign(C_BULLET);
    new_column();
    if (o->indent) indent(o, o->column + 1, o->row);
}

/* ---- fonts ---- */
font_t font_of(uint16_t n) {
    uint32_t at = 0xC3F054 + 12 * n;
    return (font_t){peek24(at), peek24(at + 4), peek16(at + 8), peek16(at + 10)};
}
static int index_of(uint8_t c) { return (c - FIRST_LETTER) & 0x7F; }

int width_of_letter(uint8_t c, uint16_t font) { return mem_peek(font_of(font).widths + index_of(c)) + letter_gap; }

int width_in_font(uint32_t text, uint16_t count, uint16_t font) {
    int width = 0;
    uint32_t widths = font_of(font).widths;
    if (ARABIC) {
        uint8_t c[64];
        for (int i = 0; i < 64 && i < count; i++) c[i] = mem_peek(text + i);
        return arabic_width(c, count < 64 ? count : 64, font);
    }
    while (count--) width += mem_peek(widths + index_of(mem_peek(text++))) + letter_gap;
    return width;
}

int width_of(uint32_t text, uint16_t most) {            /* up to a 0, in the current window */
    uint16_t length = 0;
    while (length < most && mem_peek(text + length)) length++;
    return width_in_font(text, length, BYTE(0xB4CE) ? NORMAL_FONT : WINDOWS[slot_of(current_window)].font);
}

/* ---- printing ---- */
void print_letter(uint16_t font, uint16_t c) {
    if (current_window == NONE) return;
    if (c == C_BULLET || c == C_CURSOR_2 || c == C_BLANK) {
        print_sign(c);
        new_column();
        return;
    }
    window_t *w = &WINDOWS[slot_of(current_window)];
    if (ARABIC && c == C_SPACE && last_letter == C_SPACE && text_begins) return;    /* "his" between two pieces is empty */
    if (line_was_full) {
        if (c == C_SPACE) return;
        w->column = 0;
        if (c != C_AT) move_to_pixel(6, w->row);        /* the text stands beside the bullet */
        line_was_full = 0;
    }
    last_letter = c;
    if (ARABIC) {
        print_arabic(font, c);
        show_letters();
        return;
    }
    font_t f = font_of(font);
    int width = mem_peek(f.widths + index_of(c)) + letter_gap;
    uint32_t picture = f.pictures + index_of(c) * f.size;
    for (; width > 8; width -= 8, picture += f.height) draw_letter(8, f.height, picture);
    draw_letter(width, f.height, picture);
    show_letters();
}

/* the sound of a letter, and the time it takes */
static void after_letter(int silent) {
    if (slot_of(current_window) != last_window) windows_changed = 1;
    int on = text_sound == 2 || (text_sound != 3 && !bullets);
    if (on && !no_waiting && !silent) play_sound(7);
    if (!no_waiting)
        for (int n = text_delay + 1; n; n--) wait_frame();
}

void print(uint16_t c) {
    if (current_window == NONE) return;
    print_letter(WINDOWS[slot_of(current_window)].font, c);
    if (ARABIC) text_ahead = 0;
    after_letter(c == C_BLANK || c == C_SPACE);
}

/* one of the signs that are always in the picture's memory: cursors, bullets */
void print_sign(uint16_t c) {
    if (current_window == NONE) return;
    window_t *w = &WINDOWS[slot_of(current_window)];
    uint16_t cell = w->tiles + w->row * w->width * 4 + w->column * 2;
    let_tile_go(WORD(cell));
    let_tile_go(WORD(cell + 2 * w->width));
    if (c == C_BULLET) line_was_full = 0;
    put_here(c);
    after_letter(c == C_BLANK);
}

static void center(uint32_t text, uint16_t most) {
    window_t *w = &WINDOWS[slot_of(current_window)];
    move_to_pixel((uint16_t)(8 * w->width - width_of(text, most)) >> 1, w->row);
    BYTE(0x5E74) = 0;
}

void print_string(uint32_t text, uint16_t most) {
    if (BYTE(0x5E74)) center(text, most);
    for (uint8_t c; (c = mem_peek(text)) && most; text++, most--) {
        if (ARABIC) text_ahead = most > 1 ? text + 1 : 0;
        print(c);
    }
}

/* ---- titles ---- */
static void to_picture(uint16_t to, uint16_t column) { copy_to_picture(to, 0x3492 + 32 * column, 16); }

/* The title of a window: tiny letters, one line of tiles in the picture's memory */
static void print_title(uint16_t text, uint16_t to) {
    new_column();
    uint16_t column = pen_column;
    int count;
    if (ARABIC) count = (draw_small(0x7E0000 | text, 1, 1) + 7) >> 3;
    else {
        font_t f = font_of(TINY_FONT);
        for (count = 0; BYTE(text + count); count++) draw_letter(6, f.height, f.pictures + index_of(BYTE(text + count)) * f.size);
    }
    for (; count; count--, to += 8) {
        to_picture(to, column);
        if (++column == LETTER_COLUMNS) column = 0;
    }
    call_game(0xC08756);
    call_game(0xC08756);
}

/* ---- in place of the original functions ---- */
ENTRY(f_C444FB) { print_title(cpu.a, cpu.x); }
ENTRY(f_C44AF7) { free_tile(cpu.a); }
ENTRY(f_C44E4D) { let_tile_go(cpu.a); }
ENTRY(f_C44B3A) { draw_letter(cpu.a, cpu.x, POINTER_ARGUMENT); }
ENTRY(f_C44DCA) { show_letters(); }
ENTRY(f_C44C8C) { put_tiles(cpu.a, cpu.x); }
ENTRY(f_C44E44) { forget_letters(); }
ENTRY(f_C43CAA) { new_column(); }
ENTRY(f_C43CD2) { indent((option_t *)(wram + cpu.a), cpu.x, cpu.y); }
ENTRY(f_C43D24) { move_and_skip(cpu.a, cpu.x); }
ENTRY(f_C43D75) { move_to_pixel(cpu.a, cpu.x); }
ENTRY(f_C43DDB) { begin_option((option_t *)(wram + cpu.a)); }
ENTRY(f_C44FF3, .keeps = A) { cpu.a = width_in_font(POINTER_ARGUMENT, cpu.a, cpu.x); }
ENTRY(f_C43E31, .keeps = A) { cpu.a = width_of(POINTER_ARGUMENT, cpu.a); }
ENTRY(f_C43EF8) { center(POINTER_ARGUMENT, cpu.a); }
ENTRY(f_C44E61) { print_letter(cpu.a, cpu.x); }
ENTRY(f_C10CB6) { print(cpu.a); }
ENTRY(f_C43F77) { print_sign(cpu.a); }
ENTRY(f_C10EFC) { print_string(POINTER_ARGUMENT, cpu.a); }
