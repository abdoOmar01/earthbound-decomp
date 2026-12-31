/* Windows: up to 8 are open, in a list from back to front. Each has a tile map of its own, and $C1:07AF
 * puts them into the picture's. */
#include <string.h>
#include "game.h"
#include "texts.h"

window_t *the_window(void) { return first_window == NONE ? NO_WINDOW : &WINDOWS[slot_of(current_window)]; }

/* ---- rows ---- */
static uint16_t *cells(window_t *w, uint16_t row) { return (uint16_t *)(wram + (uint16_t)(w->tiles + row * w->width * 4)); }

void clear_row(uint16_t id, uint16_t row) {
    window_t *w = &WINDOWS[slot_of(id)];
    uint16_t *c = cells(w, row);
    for (int i = 0; i < 2 * w->width; i++) c[i] = EMPTY_TILE;
}

void erase_row(uint16_t id, uint16_t row) {             /* and lets its tiles go */
    window_t *w = &WINDOWS[slot_of(id)];
    uint16_t *c = cells(w, w->row);
    for (int i = 0; i < 2 * w->width; i++) free_tile(c[i]);
    clear_row(id, row);
}

void scroll(uint16_t id) {
    window_t *w = &WINDOWS[slot_of(id)];
    uint16_t *c = cells(w, 0);
    for (int i = 0; i < 2 * w->width; i++) free_tile(c[i]);
    memmove(c, c + 2 * w->width, 2 * w->width * (w->height - 2));
    clear_row(id, w->height / 2 - 1);
}

void new_line(void) {
    if (current_window == NONE) return;
    window_t *w = &WINDOWS[slot_of(current_window)];
    call_game(0xC45E96);
    if (w->font != NORMAL_FONT) call_game(0xC45E96);
    if (w->row != w->height / 2 - 1) w->row++;
    else scroll(current_window);
    w->column = 0;
}

/* ---- signs that are always in the picture's memory ---- */
void put_sign(uint16_t id, uint16_t c, uint16_t look) {
    if (slot_of(id) == NONE) return;
    window_t *w = &WINDOWS[slot_of(id)];
    uint16_t column = w->column, row = w->row;
    if (column == w->width) {
        if (row != w->height / 2 - 1) row++;
        else scroll(id);
        column = 0;
    }
    if (bullets && !column && (c == C_BLANK || c == EMPTY_TILE)) {
        if (bullets == 1) goto end;
        if (bullets == 2) c = C_BLANK;
    }
    uint16_t *cell = cells(w, row) + column;
    cell[0] = (c & 15) + (c & 0xFFF0) * 2 + (c == C_CURSOR_2 ? 0xC00 : look);
    if (ARABIC && (c == C_CURSOR_2 || c == C_CENTS)) cell[0] ^= MIRRORED;       /* these are letters: not as in a mirror */
    cell[w->width] = cell[0] + 16;
    column++;
end:
    w->column = column;
    w->row = row;
}

void put_here(uint16_t c) {
    if (current_window != NONE) put_sign(current_window, c, WINDOWS[slot_of(current_window)].look);
}

/* ---- whole windows ---- */
static void empty_cells(window_t *w) {
    uint16_t *c = cells(w, 0);
    for (int i = 0; i < w->width * w->height; i++) {
        if (c[i]) let_tile_go(c[i]);
        c[i] = EMPTY_TILE;
    }
}

void clear_window(uint16_t id) {
    if (id == NONE) return;
    window_t *w = &WINDOWS[slot_of(id)];
    empty_cells(w);
    call_game(0xC45E96);
    w->row = w->column = 0;
}

#define OPTIONS ((option_t *)(wram + 0x89D4))
static void no_options(window_t *w) {
    w->first_option = w->last_option = w->chosen_option = NONE;
    w->option_columns = w->page = 1;
}
void forget_options(uint16_t id) {
    if (id == NONE) return;
    window_t *w = &WINDOWS[slot_of(id)];
    if (w->first_option == NONE) return;
    for (uint16_t i = w->first_option; i != NONE; i = OPTIONS[i].next) OPTIONS[i].kind = 0;
    no_options(w);
}

static uint16_t free_slot(void) {
    for (int i = 0; i < WINDOW_SLOTS; i++)
        if (WINDOWS[i].id == NONE) return i;
    return NONE;
}

#define BEHIND_ALL 10                   /* the window with the money is never in front of others */
void open_window(uint16_t id) {
    window_t *w;
    if (slot_of(id) != NONE) {
        current_window = id;
        forget_options(id);
        w = &WINDOWS[slot_of(id)];
    } else {
        uint16_t slot = free_slot();
        if (slot == NONE) return;
        w = &WINDOWS[slot];
        if (id == BEHIND_ALL) {
            if (first_window == NONE) last_window = slot;
            else WINDOWS[first_window].previous = slot;
            w->next = first_window;
            first_window = slot;
            w->previous = NONE;
        } else {
            if (first_window == NONE) first_window = slot;
            else WINDOWS[last_window].next = slot;
            w->previous = first_window == slot ? NONE : last_window;
            last_window = slot;
            w->next = NONE;
        }
        w->id = id;
        slot_of(id) = slot;
        uint32_t place = 0xC3E250 + 8 * id;
        w->x = peek16(place);
        w->y = peek16(place + 2);
        w->width = peek16(place + 4) - 2;
        w->height = peek16(place + 6) - 2;
        w->tiles = 0x5E7E + 0x3F0 * slot;
        current_window = id;
    }
    const window_t *from = the_window();
    w->row = w->column = 0;
    w->digits = 0x80;
    w->look = w->font = 0;
    w->result = from->result;
    w->argument = from->argument;
    w->counter = from->counter;
    w->kept_result = from->kept_result;
    w->kept_argument = from->kept_argument;
    w->kept_counter = from->kept_counter;
    no_options(w);
    w->moved = 0;
    empty_cells(w);
    if (w->title_slot) title_owner(w->title_slot - 1) = NONE;
    w->title[0] = w->title_slot = 0;
    call_game(0xC45E96);
    windows_changed = 1;
    call_game(0xC07C5B);
}

/* ---- into the picture ---- */
/* The picture's tile map has 32 columns. In Arabic it is filled from the right: all of it is mirrored, and the letters
 * are drawn mirrored as well, so they come out right (arabic.c). */
static uint16_t *map_cell(int x, int y) {
    int at = 32 * y + x;
    return (uint16_t *)(wram + 0x7DFE) + (ARABIC ? at ^ 31 : at);
}
static void draw(int x, int y, uint16_t tile) { *map_cell(x, y) = ARABIC && tile ? tile ^ MIRRORED : tile; }

enum { CORNER = 0x3C10, TOP, SIDE, JUNCTION, TITLE_END = 0x3C16, UPSIDE_DOWN = 0x8000 };
static void draw_corner(int x, int y, uint16_t flip) {          /* on top of another frame they are joined */
    uint16_t was = *map_cell(x, y), corner = CORNER | flip;
    if (ARABIC && was) was ^= MIRRORED;
    draw(x, y, !was || was == corner ? corner : JUNCTION | flip);
}

/* the letters of a title are drawn into 16 tiles of the picture's memory */
static int title_tiles(const window_t *w) {
    int length = 0;
    if (ARABIC) return (draw_small(0x7E0000 | (uint32_t)(w->title - wram), 1, 0) + 7) >> 3;
    while (w->title[length]) length++;
    return (6 * length + 7) >> 3;
}

#define marked_window WORD(0x5E7A)      /* it has a sign in its frame: which page is shown */
#define page_sign WORD(0x5E7C)
static void draw_window(uint16_t slot) {
    const window_t *w = &WINDOWS[slot];
    int left = w->x, right = left + w->width + 1, y = w->y, x = left + 1, end = right;
    draw_corner(left, y, 0);
    if (w->title_slot) {
        draw(x++, y, TITLE_END);
        for (int i = 0, n = title_tiles(w); i < n; i++) draw(x++, y, 0x22E0 + 16 * (w->title_slot - 1) + i);
        draw(x++, y, TITLE_END | MIRRORED);
    }
    int marked = w->id == marked_window && page_sign != NONE;
    if (marked) end -= 4;
    while (x < end) draw(x++, y, TOP);
    if (marked) {
        uint32_t tiles = peek24(0xC3E43C + 4 * page_sign);
        for (int i = 0; i < 4; i++) draw(x++, y, peek16(tiles + 2 * i));
    }
    draw_corner(right, y, MIRRORED);
    const uint16_t *cell = cells((window_t *)w, 0);
    for (int row = 0; row < w->height; row++) {
        draw(left, ++y, SIDE);
        for (x = left + 1; x < right; x++) draw(x, y, *cell++ + 0x2000);
        draw(right, y, SIDE | MIRRORED);
    }
    draw_corner(left, ++y, UPSIDE_DOWN);
    for (x = left + 1; x < right; x++) draw(x, y, TOP | UPSIDE_DOWN);
    draw_corner(right, y, UPSIDE_DOWN | MIRRORED);
}

static void draw_windows(void) {
    if (BYTE(0x89C9)) call_game(0xC2077D);              /* how the party is */
    for (uint16_t i = first_window; i != NONE; i = WINDOWS[i].next) draw_window(i);
}

void close_window(uint16_t id) {
    if (id == NONE || slot_of(id) == NONE) return;
    window_t *w = &WINDOWS[slot_of(id)];
    if (current_window == id) current_window = NONE;
    forget_options(id);
    if (w->next == NONE) last_window = w->previous;
    else WINDOWS[w->next].previous = w->previous;
    if (w->previous == NONE) first_window = w->next;
    else WINDOWS[w->previous].next = w->next;
    w->id = NONE;
    slot_of(id) = NONE;
    uint16_t *c = cells(w, 0);
    for (int i = 0; i < w->width * w->height; i++) {
        if (c[i] != EMPTY_TILE && c[i]) free_tile(c[i]);
        c[i] = EMPTY_TILE;
    }
    for (int y = 0; y < w->height + 2; y++)
        for (int x = 0; x < w->width + 2; x++) draw(w->x + x, w->y + y, 0);
    call_game(0xC45E96);
    if (w->title_slot) title_owner(w->title_slot - 1) = NONE;
    w->title_slot = 0;
    windows_changed = 1;
    if (marked_window == id) marked_window = NONE;
    if (!BYTE(0x5E70)) {
        call_game(0xC3E4E0);
        call_game(0xC3E4CA);
    }
    line_was_full = 0;
}

/* ---- in place of the original functions ---- */
ENTRY(f_C107AF) { draw_window(cpu.a); }
ENTRY(f_C2087C) { draw_windows(); }
ENTRY(f_C3E521) { close_window(cpu.a); }
ENTRY(f_C436D7) { clear_row(cpu.a, cpu.x); }
ENTRY(f_C43739) { erase_row(cpu.a, WINDOWS[slot_of(cpu.a)].row); }
ENTRY(f_C437B8) { scroll(cpu.a); }
ENTRY(f_C438A5) { move_to(cpu.a, cpu.x); }
ENTRY(f_C438B1) { new_line(); }
ENTRY(f_C10A85) { put_sign(cpu.a, cpu.x, cpu.y); }
ENTRY(f_C10BA1) { put_here(cpu.a); }
ENTRY(f_C10D60) {
    put_here(cpu.a);
    if (slot_of(current_window) != last_window) windows_changed = 1;
}
ENTRY(f_C10F40) { clear_window(cpu.a); }
ENTRY(f_C3E4EF, .keeps = A) { cpu.a = free_slot(); }
ENTRY(f_C3E7E3) { forget_options(cpu.a); }
ENTRY(f_C104EE) { open_window(cpu.a); }

/* ---- small things the text commands ask for ---- */
#define RETURNED ARGUMENT(long_t, 0x06)         /* results of 32 bits */
ENTRY(f_C10301, .keeps = A) { cpu.a = (uint8_t *)the_window() - wram; }
ENTRY(f_C103DC) { RETURNED = the_window()->argument; }
ENTRY(f_C1040A) { RETURNED = the_window()->result; }
ENTRY(f_C1045D) { RETURNED = the_window()->result = ARGUMENT(long_t, 0x0E); }
ENTRY(f_C10489) { RETURNED = the_window()->argument = ARGUMENT(long_t, 0x0E); }
ENTRY(f_C10400, .keeps = A) { cpu.a = the_window()->counter; }
ENTRY(f_C10443, .keeps = A) { the_window()->counter = cpu.a; }
ENTRY(f_C1042E, .keeps = A) { cpu.a = ++the_window()->counter; }
ENTRY(f_C10324) {
    window_t *w = the_window();
    w->kept_result = w->result;
    w->kept_argument = w->argument;
    w->kept_counter = w->counter;
}
ENTRY(f_C10380) {
    window_t *w = the_window();
    w->result = w->kept_result;
    w->argument = w->kept_argument;
    w->counter = w->kept_counter;
}
ENTRY(f_C104B5, .keeps = A) { cpu.a = current_window == NONE ? 0 : WINDOWS[slot_of(current_window)].column; }
ENTRY(f_C104D8, .keeps = A) { cpu.a = WINDOWS[slot_of(current_window)].row; }
ENTRY(f_C10EB4) { if (current_window != NONE) WINDOWS[slot_of(current_window)].digits = cpu.a; }
ENTRY(f_C10FAC) { if (current_window != NONE) WINDOWS[slot_of(current_window)].font = cpu.a == 0x30 ? NORMAL_FONT : SATURN_FONT; }
ENTRY(f_C10FEA) { if (current_window != NONE) WINDOWS[slot_of(current_window)].look = cpu.a * 0x400; }
