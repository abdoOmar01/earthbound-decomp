/* The game's variables and tables, for the C functions in this folder.
 * Addresses are those of the original: $7E:xxxx is wram + 0xxxxx. */
#ifndef GAME_H
#define GAME_H
#include "snes.h"
#include "decomp.h"

#define NONE 0xFFFF

/* ---- memory ---- */
typedef struct __attribute__((packed)) { uint16_t v; } word_t;
#define BYTE(at) (wram[(at)])
#define WORD(at) (((word_t *)(wram + (at)))->v)
#define LONG(at) (((long_t *)(wram + (at)))->v)
typedef struct __attribute__((packed)) { uint32_t v; } long_t;
static inline uint16_t peek16(uint32_t a) { return mem_peek(a) | mem_peek(a + 1) << 8; }
static inline uint32_t peek24(uint32_t a) { return peek16(a) | mem_peek(a + 2) << 16; }

/* Arguments that do not fit into the registers are in the caller's variables, from D + $0E on */
#define ARGUMENT(type, at) (((type *)(wram + (uint16_t)(cpu.d + (at))))->v)
#define POINTER_ARGUMENT (ARGUMENT(long_t, 0x0E) & 0xFFFFFF)

/* ---- windows ---- */
typedef struct __attribute__((packed)) {
    uint16_t previous, next;            /* numbers of slots, NONE at the ends */
    uint16_t id;                        /* which of the windows in the table at $C3:E250; NONE = the slot is free */
    uint16_t x, y, width, height;       /* in tiles; width and height without the frame */
    uint16_t column, row;               /* of the cursor, a row is 2 tiles high */
    uint8_t digits;                     /* how numbers are aligned */
    uint16_t look;                      /* color, as in a tile map */
    uint16_t font;
    uint32_t result, argument;          /* registers of the text commands */
    uint16_t counter;
    uint32_t kept_result, kept_argument;
    uint16_t kept_counter;
    uint16_t first_option, last_option, chosen_option;
    uint16_t option_columns, page;
    uint16_t tiles;                     /* address of its tile map */
    uint32_t moved;                     /* called when the cursor of a menu moves */
    uint8_t title_slot, title[22];
} window_t;
_Static_assert(sizeof(window_t) == 82, "window_t");
#define WINDOWS ((window_t *)(wram + 0x8650))
#define WINDOW_SLOTS 8
#define WINDOW_IDS 53
#define NO_WINDOW ((window_t *)(wram + 0x85FE))         /* takes what is written when none is open */
#define first_window WORD(0x88E0)
#define last_window WORD(0x88E2)                        /* the one in front */
#define slot_of(id) WORD(0x88E4 + 2 * (id))             /* which slot a window is in, or NONE */
#define current_window WORD(0x8958)                     /* an id */
#define title_owner(n) WORD(0x894E + 2 * (n))

/* Choices in a menu */
typedef struct __attribute__((packed)) {
    uint16_t kind;                      /* 0 = free, 1 = text, 2 = with a value */
    uint16_t next, previous;
    uint16_t page, column, row;
    uint16_t value;
    uint8_t sound;
    uint32_t script;
    uint8_t text[25];
    uint8_t indent;                     /* pixels */
} option_t;
_Static_assert(sizeof(option_t) == 45, "option_t");

/* ---- letters ---- */
typedef struct __attribute__((packed)) { uint32_t widths, pictures; uint16_t size, height; } font_t;    /* ROM, $C3:F054 */
#define FIRST_LETTER 0x50
enum { NORMAL_FONT, SATURN_FONT, BATTLE_FONT, TINY_FONT, LARGE_FONT };
enum { PLAYER_NAME = 0x9801 };                          /* 24 letters at most */
enum { C_BLANK = 0x20, C_CURSOR = 0x21, C_CURSOR_2 = 0x22, C_CENTS = 0x24, C_BULLET = 0x2F, C_SPACE = 0x50, C_AT = 0x70 };
#define EMPTY_TILE 0x40
#define MIRRORED 0x4000                 /* a tile in a tile map */

#define LETTER_COLUMNS 52
#define letter_columns(n) (wram + 0x3492 + 32 * (n))    /* letters are drawn here, 8 pixels wide and 16 high each */
#define pen_x WORD(0x9E23)                              /* in pixels */
#define pen_column WORD(0x9E25)
#define shown_x WORD(0x9652)                            /* up to there they are in the picture's memory */
#define shown_upper WORD(0x9654)                        /* the tiles of the last column */
#define shown_lower WORD(0x9656)
#define letter_gap BYTE(0x5E6D)
#define line_was_full BYTE(0x5E75)                      /* a new line has begun by itself: no spaces there */
#define last_letter BYTE(0x5E76)
#define HERO(n) (0x99CE + 0x5F * ((n) - 1))             /* their names are at the beginning, 5 letters */
#define pixels_to_skip BYTE(0x5E72)
#define used_tiles(n) WORD(0x1AD6 + 2 * (n))            /* a bit for each of 1024 tiles */

#define windows_changed BYTE(0x9623)
#define no_waiting BYTE(0x9622)
#define in_pixels BYTE(0x5E71)                          /* so the places in the texts are meant, as in a table */
#define text_delay WORD(0x9625)
#define bullets WORD(0x964D)                            /* 0: as written, 1: none, 2: blank */
#define text_sound WORD(0x964F)                         /* 0: unless `bullets`, 2: always, 3: never */

/* ---- functions ---- */
/* letters.c */
font_t font_of(uint16_t n);
void free_tile(uint16_t tile);
void let_tile_go(uint16_t tile);
uint16_t find_tile(void);
void draw_letter(int width, int height, uint32_t picture);
void show_letters(void);
void put_tiles(uint16_t upper, uint16_t lower);
void print_letter(uint16_t font, uint16_t c);
void print(uint16_t c);
void print_sign(uint16_t c);
void print_string(uint32_t text, uint16_t most);
int width_of(uint32_t text, uint16_t most);
int width_of_letter(uint8_t c, uint16_t font);
int width_in_font(uint32_t text, uint16_t count, uint16_t font);
void new_column(void);
void forget_letters(void);
void move_to(uint16_t column, uint16_t row);
void move_to_pixel(uint16_t x, uint16_t row);
void indent(const option_t *o, uint16_t column, uint16_t row);
void begin_option(const option_t *o);

/* windows.c */
window_t *the_window(void);             /* the current one, or NO_WINDOW */
void clear_row(uint16_t id, uint16_t row);
void erase_row(uint16_t id, uint16_t row);
void scroll(uint16_t id);
void new_line(void);
void put_sign(uint16_t id, uint16_t c, uint16_t look);
void put_here(uint16_t c);
void clear_window(uint16_t id);
void forget_options(uint16_t id);
void open_window(uint16_t id);
void close_window(uint16_t id);

/* system.c */
void wait_frame(void);
void play_sound(int n);
void copy_to_picture(uint16_t to, uint16_t from, uint16_t size);
#endif
