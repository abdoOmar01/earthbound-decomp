/* What stands between the scripts and the letters: where the next byte is read, words that do not fit into the
 * line, numbers. */
#include "game.h"
#include "texts.h"

/* ---- changed texts ----
 * They stand in the fourth megabyte. Where the script comes to the beginning of a changed message, it goes on there, and
 * at its end it comes back. So all the game's addresses stay as they are. text_moves is made by tools/assets.py. */
static uint32_t moved_to(uint32_t at) {
    int lo = 0, hi = text_move_count;
    while (lo < hi) {
        int m = (lo + hi) / 2;
        if (text_moves[m].from < at) lo = m + 1; else hi = m;
    }
    return lo < text_move_count && text_moves[lo].from == at ? text_moves[lo].to : 0;
}

uint32_t follow(uint32_t at) {
    at &= 0xFFFFFF;
    for (uint32_t to; ;) {
        if (ARABIC && (to = choose_words(at))) at = to;
        else if ((to = moved_to(at))) at = to;
        else return at;
    }
}

void hook_unpack(void) {                /* D + $0E: place of a packed picture */
    uint32_t at = follow(WORD(cpu.d + 0x0E) | BYTE(cpu.d + 0x10) << 16);
    WORD(cpu.d + 0x0E) = at;
    BYTE(cpu.d + 0x10) = at >> 16;
}

/* before the script's next byte is read: its place is in the variable that D + $12 points to */
#define script_place LONG(WORD((uint16_t)(cpu.d + 0x12)))
static uint16_t command_place;          /* the variable with the place, while a command of the script may print a name */
int text_begins;                        /* the letter is the first one of a changed text */
void hook_text(void) {
    if (text_move_count) {
        uint32_t at = script_place;
        text_begins = (script_place = follow(at)) != at;
    }
    if (ARABIC && mem_peek(script_place) == 0x1C) command_place = WORD((uint16_t)(cpu.d + 0x12));
}
void hook_letter(void) {
    if (ARABIC) text_ahead = script_place;
}

void hook_single_letter(void) {         /* the letters of the player's name are printed one by one: join them, too */
    if (!ARABIC || current_window == NONE) return;
    int n = WINDOWS[slot_of(current_window)].counter;
    text_ahead = n > 0 && n < 24 && BYTE(PLAYER_NAME + n - 1) == (cpu.a & 0xFF) ? 0x7E0000 + PLAYER_NAME + n : 0;
}

/* ---- words ---- */
#define DIGITS_END 0x8960                       /* the last digit stands there */
static int digits(uint32_t number) {
    int n = 0;
    do BYTE(DIGITS_END - n++) = number % 10; while (number /= 10);
    return n;
}

static int letters_width(const uint8_t *c, int n, uint16_t font) {
    int width = 0;
    if (ARABIC) return arabic_width(c, n, font);
    while (n--) width += width_of_letter(*c++, font);
    return width;
}

/* Arabic: the width of what the script prints from here up to the next space: letters, numbers, enemies' names */
static int width_ahead(uint32_t at, uint16_t font) {
    uint8_t word[64];
    int n = 0;
    for (;;) {
        uint8_t c = mem_peek(at = follow(at)), command = mem_peek(at + 1);
        if (c == 0x1C && (command == 0x0A || command == 0x0F)) {
            uint32_t number = LONG(0x9D12);
            at += 2;
            if (command == 0x0A) {
                number = mem_peek(at) | mem_peek(at + 1) << 8 | mem_peek(at + 2) << 16;
                if (!number) number = the_window()->argument;
                at += 4;
            }
            for (int i = digits(number); i && n < 64; i--) word[n++] = LETTER_0;
        } else if (c == 0x1C && (command == 0x0D || command == 0x0E)) {
            const uint8_t *name = wram + (command == 0x0D ? 0x9CD7 : 0x9CF5);
            while (*name && *name != C_SPACE && n < 64) word[n++] = *name++;
            if (*name) break;
            at += 2;
        } else if (c == C_SPACE || c < C_BLANK || n >= 64) break;
        else { word[n++] = c; at++; }
    }
    return letters_width(word, n, font);
}

/* what the script prints directly behind the name or number that a command prints now */
static int width_behind(uint16_t font) {
    if (!ARABIC || !command_place) return 0;
    uint16_t place = command_place;
    command_place = 0;
    return width_ahead(LONG(place), font);
}

/* Begins a new line if the word that comes next does not fit. text: address of the variable with the place;
 * dictionary: the rest of an entry that is being printed */
static void break_line(uint16_t text, uint32_t dictionary) {
    if (current_window == NONE) return;
    window_t *w = &WINDOWS[slot_of(current_window)];
    uint32_t at = follow(LONG(text));
    uint8_t word[256];
    int n = 0, width = 0;
    uint32_t rest = 0;
    for (;;) {
        uint8_t c = mem_peek(dictionary);
        if (c) dictionary++;
        else {
            c = mem_peek(at++);
            if (c >= 0x15 && c <= 0x17) {
                static const uint32_t tables[3] = {0xC8CDED, 0xC8D1ED, 0xC8D5ED};
                dictionary = peek24(tables[c - 0x15] + 4 * mem_peek(at++));
                c = mem_peek(dictionary++);
            }
            if (c == 0x1C) rest = at - 1;
            if (text_move_count) at = follow(at);
        }
        int initial = ARABIC && n == 2 && word[0] >= FIRST_ARABIC && word[1] == '.' + 0x30;    /* stays with the name behind it */
        if ((c == C_SPACE && !initial) || c < C_BLANK) break;
        WORD(0x9660)++;                         /* so many letters need no other look */
        if (c == C_BULLET) width += 8;
        else if (n < 255) word[n++] = c;
    }
    width += letters_width(word, n, w->font) + (pen_x & 7);
    if (ARABIC && rest) width += width_ahead(rest, w->font);
    if (w->column) width += (w->column - 1) * 8;
    if (w->width * 8 < width) {
        new_line();
        line_was_full = 1;
    }
}

/* a name, in a new line if it does not fit into this one */
static void print_word(uint32_t text, uint16_t most) {
    window_t *w = &WINDOWS[slot_of(current_window)];
    uint16_t end = width_of(text, most) + (w->column - 1) * 8 + (pen_x & 7) + width_behind(w->font);
    if (w->width * 8 < end) {
        new_line();
        line_was_full = 1;
    }
    print_string(text, most);
}

/* ---- numbers ---- */
static void print_number(uint32_t number) {
    if (current_window == NONE) return;
    if (number > 9999999) number = 9999999;
    int n = digits(number), look = WINDOWS[slot_of(current_window)].digits;
    if (!(look & 0x80) && (look & 15) + 1 > n && !ARABIC) {      /* aligned at its end; in Arabic it is so without this */
        cpu.a = ((look & 15) + 1 - n) * 6;
        call_game(0xC43D95);
    }
    if (ARABIC) {
        uint8_t c[8];
        for (int i = 0; i < n; i++) c[i] = BYTE(DIGITS_END + 1 - n + i) + LETTER_0;
        window_t *w = &WINDOWS[slot_of(current_window)];
        int width = arabic_width(c, n, w->font) + width_behind(w->font);
        if (w->width * 8 < width + (w->column - 1) * 8 + (pen_x & 7)) {
            new_line();
            line_was_full = 1;
        }
        print_left_to_right(c, n);
        return;
    }
    for (int i = n - 1; i >= 0; i--) print(BYTE(DIGITS_END - i) + LETTER_0);
}

/* "$", the number and the sign for cents, at the end of the line; the next text goes on where it was */
static void print_money(uint32_t money) {
    if (current_window == NONE) return;
    uint8_t before = BYTE(0x5E75), c[9] = {'$' + 0x30};
    BYTE(0x5E75) = 0;
    window_t *w = &WINDOWS[slot_of(current_window)];
    int n = digits(money), row = w->row, before_column = w->column;
    for (int i = 0; i < n; i++) c[1 + i] = BYTE(DIGITS_END + 1 - n + i) + LETTER_0;
    int width = letters_width(c, n + 1, w->font) + letter_gap;
    in_pixels = 1;
    if (ARABIC) {
        int column = w->width - 1 - (width + 7) / 8;
        move_to(column, row);
        print_sign(C_CENTS);
        move_to(column + 1, row);
        print_left_to_right(c, n + 1);
        in_pixels = 0;
    } else {
        move_to_pixel(8 * (w->width - 1) - width, row);
        for (int i = 0; i <= n; i++) print(c[i]);
        in_pixels = 0;
        move_to(w->width - 1, row);
        print_sign(C_CENTS);
    }
    move_to(before_column, row);
    BYTE(0x5E75) = before;
}

ENTRY(f_C4507C) { print_money(ARGUMENT(long_t, 0x0E)); }
ENTRY(f_C445E1) { break_line(cpu.a, POINTER_ARGUMENT); }
ENTRY(f_C447FB) { print_word(POINTER_ARGUMENT, cpu.a); }
ENTRY(f_C10D7C, .keeps = A) { cpu.a = digits(ARGUMENT(long_t, 0x0E)); }
ENTRY(f_C10DF6) { print_number(ARGUMENT(long_t, 0x0E)); }
