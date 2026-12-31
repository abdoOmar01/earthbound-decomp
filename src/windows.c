/* Windows: up to 8 are open, in a list from back to front. Each has a tile map of its own, and $C1:07AF
 * puts them into the picture's. */
#include <string.h>
#include "game.h"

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

/* ---- in place of the original functions ---- */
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
