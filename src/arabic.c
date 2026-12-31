/* Arabic letters. A text has one byte for each letter, in the order it is spoken; the shapes that join are chosen here.
 *
 * Everything in a window is mirrored: letters are drawn from left to right as the game does it, but as in a mirror, and
 * windows.c puts the window into the picture as in a mirror, too. So text runs from right to left, and all that is
 * aligned, centered, scrolled or pointed at comes out right by itself. Only numbers and Latin words need care: they
 * are drawn at once, from their end to their beginning. */
#include <string.h>
#include "game.h"
#include "texts.h"
#if ARABIC

enum { QUESTION_MARK = FIRST_ARABIC + 38, ALEFS = 4, LAM = FIRST_ARABIC + 29, ALONE = 0, LAST = 1, FIRST = 2 };
enum { JUMP = 0x23, WHO = 0x24, COUNT = 0x25 };         /* only in our own texts: see choose_words, hook_long_word */

static int is_letter(uint8_t c) { return c >= FIRST_ARABIC && c < FIRST_ARABIC + ARABIC_LETTERS; }
static int joins_next(uint8_t c) { return is_letter(c) && arabic_pictures_forms[c - FIRST_ARABIC][FIRST]; }
static int joins_last(uint8_t c) { return is_letter(c) && arabic_pictures_forms[c - FIRST_ARABIC][LAST]; }

/* ---- what runs from left to right ---- */
static int is_latin(uint8_t c) { int a = c - 0x30; return (a >= '0' && a <= '9') || (a >= 'A' && a <= 'Z') || (a >= 'a' && a <= 'z') || (c >= 0x8B && c <= 0x8E) || c == 0xAC; }
static int run_length(const uint8_t *c, int n) {
    int length = 0;
    if (!is_latin(c[0]) && !(c[0] == '$' + 0x30 && n > 1 && is_latin(c[1]))) return 0;
    for (int i = 0; i < n && c[i] >= C_SPACE && c[i] < FIRST_ARABIC && c[i] != C_SPACE; i++) {
        if (is_latin(c[i]) || c[i] == '%' + 0x30) length = i + 1;
        else if (!strchr(".,:/'-$+", c[i] - 0x30)) break;
    }
    return length;
}

/* ---- pieces: one picture for one or two letters ---- */
typedef struct { const arabic_picture_t *arabic; uint8_t latin; int joined, gap; } piece_t; /* joined: with the next; gap: empty columns behind it */

/* the letters at c and behind it are not joined: how far apart they stand. An alef and a lam look crowded with one column (gaps() in arabic.py) */
static int is_alef(uint8_t c) { return c >= FIRST_ARABIC && c < FIRST_ARABIC + ALEFS; }
static int gap_behind(const uint8_t *c, int n, uint16_t font) {
    return 1 + (font != TINY_FONT && n > 1 && is_letter(c[1]) && (is_alef(c[0]) || is_alef(c[1]) || c[1] == LAM));
}

static int next_piece(const uint8_t *c, int n, int joined, uint16_t font, piece_t *p) {
    const uint8_t (*forms)[4] = font == TINY_FONT ? arabic_tiny_forms : font == SATURN_FONT ? arabic_saturn_forms : arabic_pictures_forms;
    const arabic_picture_t *pictures = font == TINY_FONT ? arabic_tiny : font == SATURN_FONT ? arabic_saturn : arabic_pictures;
    p->latin = 0;
    p->joined = 0;
    if (c[0] == LAM && n > 1 && is_alef(c[1])) {
        p->arabic = &pictures[forms[ARABIC_LETTERS + c[1] - FIRST_ARABIC][joined ? LAST : ALONE]];
        p->gap = gap_behind(c + 1, n - 1, font);
        return 2;
    }
    if (is_letter(c[0])) {
        p->joined = joins_next(c[0]) && n > 1 && joins_last(c[1]);
        int form = (joined && joins_last(c[0]) ? LAST : ALONE) + (p->joined ? FIRST : 0);
        p->arabic = &pictures[forms[c[0] - FIRST_ARABIC][form]];
        p->gap = p->joined ? 0 : gap_behind(c, n, font);
        return 1;
    }
    p->arabic = NULL;
    p->latin = c[0];
    return 1;
}

static int latin_width(uint8_t c, uint16_t font) { return width_of_letter(c, font == TINY_FONT ? NORMAL_FONT : font); }

int arabic_width(const uint8_t *c, int n, uint16_t font) {
    int width = 0, joined = 0;
    piece_t p;
    for (int i = 0; i < n; ) {
        i += next_piece(c + i, n - i, joined, font == TINY_FONT ? NORMAL_FONT : font, &p);
        joined = p.joined;
        width += p.arabic ? p.arabic->width + p.gap : latin_width(p.latin, font);
    }
    return width;
}

/* ---- drawing ---- */
/* bits: the column of a picture, the upper line in bit 0 */
static void draw_column(uint32_t bits) {
    uint8_t *column = letter_columns(pen_column);
    int at = pen_x & 7;
    if (!at) memset(column, 0xFF, 32);
    for (int y = 0; y < 16; y++)
        if (bits >> y & 1) column[2 * y + 1] &= ~(0x80 >> at);
    if (++pen_x == 8 * LETTER_COLUMNS) pen_x = 0;
    if (pen_x >> 3 != pen_column) {
        pen_column = pen_x >> 3;
        memset(letter_columns(pen_column), 0xFF, 32);
    }
}

static void draw_picture(const arabic_picture_t *p, int gap) {
    for (int x = p->width - 1; x >= 0; x--) {
        uint32_t bits = 0;
        for (int y = 0; y < 16; y++) bits |= (uint32_t)(p->rows[y] >> (15 - x) & 1) << y;
        draw_column(bits);
    }
    while (gap--) draw_column(0);
}

static void draw_latin(uint8_t c, uint16_t font, int as_it_is) {
    font_t f = font_of(font);
    int n = (c - FIRST_LETTER) & 0x7F, width = mem_peek(f.widths + n);
    for (int i = 0; i < width; i++) {
        int x = as_it_is ? i : width - 1 - i;           /* as it is: it will be mirrored in the window */
        uint32_t bits = 0;
        for (int y = 0; y < f.height && y < 16; y++)
            bits |= (uint32_t)(~mem_peek(f.pictures + n * f.size + x / 8 * f.height + y) >> (7 - x % 8) & 1) << y;         /* 0 is ink */
        draw_column(bits);
    }
    for (int i = 0; i < letter_gap; i++) draw_column(0);
}
static int turns(uint8_t c) { return strchr("()<>[]", c - 0x30) && c != 0x30; }       /* these face the other way */

/* ---- printing letter by letter ---- */
uint32_t text_ahead;
static int joined, printed;             /* the last letter is joined to the next; so many are in the picture already */

void arabic_begins(void) { joined = 0; }

void print_arabic(uint16_t font, uint8_t c) {
    if (printed) { printed--; return; }
    uint8_t word[32] = {c};
    int n = 1;
    for (uint32_t at = text_ahead; at && n < 32; n++, at++) {
        uint8_t next = mem_peek(at = follow(at));
        if (next <= C_SPACE) break;
        word[n] = next;
    }
    int run = run_length(word, n);
    if (run) {
        joined = 0;
        for (int i = run - 1; i >= 0; i--) draw_latin(word[i], font, 0);
        printed = run - 1;
        return;
    }
    piece_t p;
    printed = next_piece(word, n, joined, font == TINY_FONT ? NORMAL_FONT : font, &p) - 1;
    joined = p.joined;
    if (p.arabic) draw_picture(p.arabic, p.gap);
    else draw_latin(p.latin, font, turns(p.latin));
}

void print_left_to_right(const uint8_t *c, int n) {
    while (n--) print(c[n]);
}

/* ---- a name that is being typed ---- */
void draw_sign(uint8_t c) { draw_latin(c, NORMAL_FONT, turns(c)); }

int draw_word(const uint8_t *c, int n) {
    int before = 0;
    for (int i = 0; i < n; ) {
        int run = run_length(c + i, n - i);
        if (run) {
            for (int k = run - 1; k >= 0; k--) draw_latin(c[i + k], NORMAL_FONT, 0);
            i += run;
            before = 0;
            continue;
        }
        piece_t p;
        i += next_piece(c + i, n - i, before, NORMAL_FONT, &p);
        before = p.joined;
        if (p.arabic) draw_picture(p.arabic, p.gap);
        else draw_sign(p.latin);
    }
    return n;
}

/* the keys: four rows of 9 letters, 3 columns each, and a row with digits and signs, 2 columns each */
uint8_t arabic_key(int column, int row) {
    static const uint8_t order[36] = {0, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
                                      25, 26, 27, 28, 29, 30, 31, 32, 33, 35, 34, 8, 4, 1, 2, 3, 5, 6};      /* see keyboard() in translation.py */
    static const char last_row[] = "123 4567890 ";                  /* the last one is a space */
    if (row < 4) return FIRST_ARABIC + order[9 * row + (2 * column + 1) / 3];
    return column == 12 ? QUESTION_MARK : last_row[column] + 0x30;
}

/* ---- a whole line at once: titles of windows, names under the numbers, texts over the picture ---- */
typedef struct { arabic_picture_t picture; int gap; } drawn_t;          /* gap: empty columns behind it */
enum { MOST_PIECES = 64 };

static drawn_t latin_piece(uint8_t c, uint16_t font) {
    font_t f = font_of(font);
    int n = (c - FIRST_LETTER) & 0x7F, tiny = font == TINY_FONT;
    drawn_t d = {{.width = tiny ? c == C_SPACE ? 2 : 5 : mem_peek(f.widths + n)}, tiny ? c != C_SPACE : letter_gap};
    if (c == C_SPACE) return d;
    for (int x = 0; x < d.picture.width; x += 8)
        for (int y = 0; y < f.height && y < 16; y++)
            d.picture.rows[y] |= (uint8_t)~mem_peek(f.pictures + n * f.size + x / 8 * f.height + y) << 8 >> x;
    return d;
}

static uint8_t partner(uint8_t c) {                     /* the other bracket of the pair */
    static const char pairs[] = "()<>[]";
    const char *at = turns(c) ? strchr(pairs, c - 0x30) : NULL;
    return at ? pairs[(at - pairs) ^ 1] + 0x30 : c;
}

/* c: n letters. -> number of pieces, in the order they are read */
static int lay_out(const uint8_t *c, int n, uint16_t font, drawn_t *line) {
    int pieces = 0, before = 0, tiny = font == TINY_FONT;
    for (int i = 0; i < n && pieces < MOST_PIECES - 8; ) {
        int run = run_length(c + i, n - i);
        if (run) {
            for (int k = run - 1; k >= 0 && pieces < MOST_PIECES; k--) line[pieces++] = latin_piece(c[i + k], font);
            i += run;
            before = 0;
            continue;
        }
        piece_t p;
        i += next_piece(c + i, n - i, before, font, &p);
        before = p.joined;
        if (p.arabic) {
            line[pieces] = (drawn_t){*p.arabic, p.gap};
            if (tiny) memset(line[pieces].picture.rows + 8, 0, 16);
            pieces++;
        } else line[pieces++] = latin_piece(partner(p.latin), font);
    }
    return pieces;
}
static int width_of_line(const drawn_t *line, int pieces) {
    int width = 0;
    while (pieces--) width += line[pieces].picture.width + line[pieces].gap;
    return width;
}

typedef void put_t(int x, uint32_t bits);               /* a column of the line, the upper pixel in bit 0 */
/* mirrored: for a window, or for anything else that is shown as in a mirror */
static void draw_line(const drawn_t *line, int pieces, int mirrored, put_t *put) {
    int width = width_of_line(line, pieces), at = 0;
    for (int i = 0; i < pieces; i++) {
        const arabic_picture_t *p = &line[i].picture;
        for (int x = p->width - 1; x >= -line[i].gap; x--, at++) {
            uint32_t bits = 0;
            if (x >= 0)
                for (int y = 0; y < 16; y++) bits |= (uint32_t)(p->rows[y] >> (15 - x) & 1) << y;
            put(mirrored ? at : width - 1 - at, bits);
        }
    }
}

static int strip_x;
static void put_in_strip(int x, uint32_t bits) {
    x += strip_x;
    if (x < 0 || x >= 8 * LETTER_COLUMNS) return;
    uint8_t *column = letter_columns(x >> 3);
    for (int y = 0; y < 16; y++)
        if (bits >> y & 1) column[2 * y + 1] &= ~(0x80 >> (x & 7));
}

/* mirrored: for a window. -> width in pixels */
int draw_small(uint32_t text, int mirrored, int draw) {
    uint8_t c[40];
    int n = 0;
    drawn_t line[MOST_PIECES];
    while (n < 39 && (c[n] = mem_peek(text + n))) n++;
    int pieces = lay_out(c, n, TINY_FONT, line), width = width_of_line(line, pieces);
    if (!draw) return width;
    for (int k = 0; k <= width >> 3; k++) memset(letter_columns((pen_column + k) % LETTER_COLUMNS), 0xFF, 32);
    strip_x = pen_x;
    draw_line(line, pieces, mirrored, put_in_strip);
    pen_x += width;
    if (pen_x >= 8 * LETTER_COLUMNS) pen_x -= 8 * LETTER_COLUMNS;
    pen_column = pen_x >> 3;
    return width;
}

/* ---- names and texts outside of windows ----
 * The game draws them letter by letter; here the whole line is drawn before the first one, and the loop finds no more. */
static int name_at(uint32_t at, uint8_t *c, int most) {
    int n = 0;
    while (n < most && (c[n] = mem_peek(at + n))) n++;
    return n;
}

/* in the strip, which is empty: its right end is at x */
static void name_in_strip(uint32_t at, uint16_t font, int right) {
    uint8_t c[32];
    drawn_t line[MOST_PIECES];
    int pieces = lay_out(c, name_at(at, c, 32), font, line);
    strip_x = right - width_of_line(line, pieces);
    draw_line(line, pieces, 0, put_in_strip);
}

void hook_box_name(void) {              /* a hero's name in the boxes of a battle: 4 tiles */
    uint32_t at = LONG(cpu.d + 0x0A);
    if (!mem_peek(at)) return;
    name_in_strip(at, TINY_FONT, 31);
    while (mem_peek(at)) at++;
    LONG(cpu.d + 0x0A) = at;
}
void hook_sign_tiles(void) { if (ARABIC) cpu.x = 0x4C0; }      /* bytes; config/arabic_pictures.txt uses tiles 4A and 4B */
/* is this tile of the map in front of people? $12: its number and colors for the front layer, whose tiles are $200 later */
void hook_front(void) {
    if (!ARABIC || cpu.a < FIRST_SIGN) return;
    int sign = sign_in_front(cpu.a);
    if (sign) WORD(cpu.d + 0x12) -= 0x200;
    cpu.a = sign ? 0 : 0x180;
}
void hook_box_width(void) { cpu.a = 4; }                /* all of the 4 tiles are shown */

/* "Paula's mother": the game puts the word behind the name, here it stands before it */
static int turn_family(uint8_t *c, int n) {
    for (int hero = 1; hero <= 4; hero++)               /* just a name; one may be the beginning of another */
        if (strnlen((char *)wram + HERO(hero), 5) == n && !memcmp(c, wram + HERO(hero), n)) return n;
    for (int hero = 1; hero <= 4; hero++) {
        int length = strnlen((char *)wram + HERO(hero), 5);
        if (!length || length >= n || n > 24 || memcmp(c, wram + HERO(hero), length)) continue;
        uint8_t name[5];
        memcpy(name, c, length);
        memmove(c, c + length, n - length);
        while (n > length && c[n - length - 1] == C_SPACE) n--;
        c[n - length] = C_SPACE;
        memcpy(c + n - length + 1, name, length);
        return n + 1;
    }
    return n;
}

void hook_cast_name(void) {             /* D + 2: place of the name, D + $26: columns; the pen is where it begins */
    uint16_t at = WORD(cpu.d + 2);
    if (!BYTE(at)) return;
    uint8_t c[32];
    drawn_t line[MOST_PIECES];
    int pieces = lay_out(c, turn_family(c, name_at(0x7E0000 | at, c, 24)), NORMAL_FONT, line);
    strip_x = pen_x;
    draw_line(line, pieces, 0, put_in_strip);
    WORD(cpu.d + 2) = at + strlen((char *)wram + at);
}

void hook_credits_name(void) {          /* D + $1B: place, D + 2: columns, D + $19: those that are copied */
    uint16_t at = WORD(cpu.d + 0x1B);
    if (!WORD(cpu.d + 2)) return;
    name_in_strip(0x7E0000 | at, NORMAL_FONT, 8 * WORD(cpu.d + 2));
    WORD(cpu.d + 0x19) = WORD(cpu.d + 2);
    WORD(cpu.d + 2) = 0;
}

/* ---- the staff ----
 * The lines come up from below. The game's letters for them are tiles; Arabic words get tiles of their own, 16 for a line of
 * tiles, and 8 such rows take turns, as no more are on the screen. The names of the people stay as they are. */
enum { STAFF_TILES = 0x100, STAFF_ROW = 16, STAFF_BUFFER = 0x3492, STAFF_TURN = 0xB510 };
static int staff_color;                 /* 1: color 1, 0x100: color 2 */
static void put_staff(int x, uint32_t bits) {
    x += strip_x;
    if (x < 0 || x >= 8 * STAFF_ROW) return;
    for (int y = 0; y < 16; y++)
        if (bits >> y & 1) WORD(STAFF_BUFFER + y / 8 * 16 * STAFF_ROW + x / 8 * 16 + y % 8 * 2) |= staff_color * (0x80 >> (x & 7));
}
static void put_staff_bold(int x, uint32_t bits) { put_staff(x, bits); put_staff(x + 1, bits); }

/* rows: 1 or 2 lines of tiles, whose places in the tile map are at D + $17 and D + $0A. -> columns */
static int staff_line(uint32_t at, int rows, uint16_t look) {
    uint8_t c[40];
    drawn_t line[MOST_PIECES];
    int n = name_at(at, c, 40), underline = n == 1 && c[0] == '-' + 0x30;
    int pieces = lay_out(c, n, rows == 1 ? TINY_FONT : NORMAL_FONT, line), width = underline ? 56 : width_of_line(line, pieces) + rows - 1;
    int columns = (width + 7) / 8;
    if (columns > STAFF_ROW) columns = STAFF_ROW;
    memset(wram + STAFF_BUFFER, 0, 32 * STAFF_ROW);
    staff_color = rows == 1 ? 0x100 : 1;
    strip_x = (8 * columns - width) / 2;
    if (underline) for (int x = 0; x < width; x++) put_staff(x, 1);
    else draw_line(line, pieces, 0, rows == 1 ? put_staff : put_staff_bold);
    for (int r = 0; r < rows; r++) {
        int tile = STAFF_TILES + STAFF_ROW * (BYTE(STAFF_TURN)++ & 7);
        copy_to_picture(0x6000 + 8 * tile, STAFF_BUFFER + 16 * STAFF_ROW * r, 16 * columns);
        for (int x = 0; x < columns; x++) WORD(WORD(cpu.d + (r ? 0x0A : 0x17)) + 2 * x) = look | (tile + x);
    }
    return columns;
}

static int staff_text(int rows, uint16_t look) {        /* D + $1B: place in the text, D + 2: columns so far */
    uint32_t at = WORD(cpu.d + 0x1B) | BYTE(cpu.d + 0x1D) << 16, to = follow(at);
    if (WORD(cpu.d + 2) || to == at) return 0;
    int columns = staff_line(to, rows, look);
    while (mem_peek(at)) at++;
    WORD(cpu.d + 0x1B) = at;                            /* the loop finds the end */
    return WORD(cpu.d + 2) = columns;
}
void hook_staff_heading(void) { staff_text(1, 0x2000); }
void hook_staff_title(void) {
    int columns = staff_text(2, 0x2400);
    if (columns) WORD(cpu.d + 0x1F) = columns;
}
void hook_staff_player(void) {          /* the player's name, the last line */
    if (WORD(cpu.d + 0x1F) || !BYTE(PLAYER_NAME)) return;
    WORD(cpu.d + 0x1F) = staff_line(0x7E0000 | PLAYER_NAME, 2, 0x2400);
    cpu.y = PLAYER_NAME + strnlen((char *)wram + PLAYER_NAME, 24);
}

/* one line of a text over the picture: up to a sign that is no letter. 8 n = name of a hero */
static int line_at(uint32_t *at, uint8_t *c, int most) {
    int n = 0;
    for (;;) {
        uint8_t next = mem_peek(*at);
        if (next == 8) {
            n += strnlen(strncpy((char *)c + n, (char *)wram + HERO(mem_peek(*at + 1)), 5), 5);
            *at += 2;
        } else if (next >= C_SPACE && n < most - 6) {
            c[n++] = next;
            ++*at;
        } else return n;
    }
}

enum { PICTURE_LINE = 208 };                            /* pixels */
static void put_over_picture(int x, uint32_t bits) {
    x += strip_x;
    if (x < 0 || x >= PICTURE_LINE) return;
    for (int y = 0; y < 16; y++)
        if (bits >> y & 1) {
            uint8_t *at = wram + 0x3492 + y / 8 * 0x1A0 + x / 8 * 16 + y % 8 * 2;
            at[0] &= ~(0x80 >> (x & 7));
            at[1] &= ~(0x80 >> (x & 7));
        }
}

static void text_over_picture(int centered) {           /* D + 6: place in the text */
    uint32_t at = follow(LONG(cpu.d + 6));
    uint8_t c[80];
    drawn_t line[MOST_PIECES];
    int n = line_at(&at, c, sizeof c);
    LONG(cpu.d + 6) = at;
    if (!n) return;
    int pieces = lay_out(c, n, NORMAL_FONT, line), width = width_of_line(line, pieces);
    strip_x = centered ? (PICTURE_LINE - width) / 2 : PICTURE_LINE - WORD(0x9F2F) - width;
    draw_line(line, pieces, 0, put_over_picture);
}
void hook_story_text(void) { text_over_picture(0); }    /* over the coffee and the tea */
void hook_place_text(void) { text_over_picture(1); }    /* where and when, at the beginning */

/* The thoughts on the wall of Lumine Hall: each pixel of the text is a quarter of a tile. A strip of columns with 8 tiles
 * each, and the same strip half a tile further, are shown one after the other. They run to the right here. */
enum { WALL = 0x14000, WALL_HALF = 0x11000, WALL_TILE = 0x0C10, WALL_WIDTH = 30, WALL_MOST = 760 };
static void put_on_wall(int x, uint32_t bits) {
    int column = x / 2 + WALL_WIDTH - 1;
    if (column >= WALL_MOST) return;
    for (int y = 0; y < 16; y++)
        if (bits >> y & 1) WORD(WALL + 16 * column + y / 2 * 2) |= (x & 1 ? 1 : 2) << (y & 1 ? 2 : 0);
}
void hook_wall_text(void) {             /* the strips are made. D + 4: the last column */
    uint32_t at = follow(0xC48037);
    static uint8_t c[400];
    static drawn_t line[400];
    int n = line_at(&at, c, sizeof c), pieces = 0;
    for (int i = 0; i < n; ) {          /* word by word, as a line has not so many pieces */
        int end = i + 1;
        while (end < n && c[end - 1] != C_SPACE) end++;
        pieces += lay_out(c + i, end - i, NORMAL_FONT, line + pieces);
        i = end;
    }
    memset(wram + WALL, 0, 16 * WALL_MOST);
    draw_line(line, pieces, 1, put_on_wall);
    int columns = width_of_line(line, pieces) / 2 + WALL_WIDTH;
    if (columns > WALL_MOST - WALL_WIDTH) columns = WALL_MOST - WALL_WIDTH;
    for (int i = 0; i < 8 * (WALL_MOST - 1); i++) {
        int here = WORD(WALL + 2 * i), next = WORD(WALL + 2 * i + 16);
        WORD(WALL_HALF + 2 * i) = (next >> 1 & 5) + (here << 1 & 10) + WALL_TILE;
        WORD(WALL + 2 * i) = here + WALL_TILE;
    }
    WORD(cpu.d + 4) = columns;
}
void hook_wall_shown(void) {            /* the part that is shown now stands at $7F:0002, line by line */
    for (int y = 0; y < 8; y++) {
        uint16_t line[WALL_WIDTH];
        for (int x = 0; x < WALL_WIDTH; x++) line[x] = WORD(0x10002 + 2 * (WALL_WIDTH * y + x));
        for (int x = 0; x < WALL_WIDTH; x++) {
            int blocks = line[WALL_WIDTH - 1 - x] - WALL_TILE;
            WORD(0x10002 + 2 * (WALL_WIDTH * y + x)) = WALL_TILE + ((blocks & 5) << 1 | (blocks & 10) >> 1);
        }
    }
}

/* ---- who and how many ---- */
static int same_name(uint32_t name, const uint8_t *other, int length) {         /* "name A" is the same as "name" */
    for (int i = 0; i < length; i++)
        if (mem_peek(name + i) != other[i]) return 0;
    uint8_t c = mem_peek(name + length);
    return !c || c == C_SPACE;
}

static int is_feminine(int kind) {
    if (kind == 2) return (uint16_t)the_window()->argument == 2;                /* one of the party: Paula */
    uint32_t name = 0x7E0000 | (kind ? 0x9CF5 : 0x9CD7);
    int length = strnlen((char *)wram + HERO(2), 5);
    if (same_name(name, wram + HERO(2), length)) return 1;
    for (const uint8_t *n = feminine_names; *n; n += length + 1) {
        length = strlen((const char *)n);
        if (same_name(name, n, length)) return 1;
    }
    return 0;
}

static uint32_t number_in_text(int kind) { return kind ? the_window()->argument : LONG(0x9D12); }

/* ---- words that depend on something ----
 *   WHO kind, address of one, address of the other         masculine or feminine
 *   COUNT kind, 4 addresses            for 1, 2, 3 to 10 and all other numbers; kind + $80: a fifth one for 100, 101, 200...
 * made by tools/editable/translation.py. These numbers may also be a part of the game's commands, so there is a list */
uint32_t choose_words(uint32_t at) {
    int lo = 0, hi = text_choice_count;
    while (lo < hi) {
        int m = (lo + hi) / 2;
        if (text_choices[m] < at) lo = m + 1; else hi = m;
    }
    if (lo == text_choice_count || text_choices[lo] != at) return 0;
    switch (mem_peek(at)) {
    case WHO: return peek24(at + 2 + 3 * is_feminine(mem_peek(at + 1)));
    case COUNT: {
        int kind = mem_peek(at + 1);
        uint32_t n = number_in_text(kind & 0x7F), rest = n % 100;
        if (kind & 0x80 && n >= 100 && rest < 3) return peek24(at + 2 + 3 * 4);
        return peek24(at + 2 + 3 * (n == 1 ? 0 : n == 2 ? 1 : rest >= 3 && rest <= 10 ? 2 : 3));
    }
    }
    return 0;
}

/* ---- the keyboard, and the sides that change places ---- */
void hook_left_right(void) {            /* before the game asks for left or right in a menu */
    cpu.a = (cpu.a & 0xFCFF) | (cpu.a & 0x100) << 1 | (cpu.a & 0x200) >> 1;
}

/* before a few tiles are copied directly into the window layer: X = bytes, Y = to, from D + $0E */
void hook_window_cells(void) {
    uint32_t from = POINTER_ARGUMENT, to = 0xFFF000 + (cpu.y & 0x3FF) * 2;      /* the copy is made later, so each cell has a place of its own */
    uint16_t n = cpu.x / 2;
    for (int i = 0; i < n; i++) {
        uint16_t tile = peek16(from + 2 * (n - 1 - i));
        if (tile) tile ^= MIRRORED;
        ((uint8_t *)rom)[rom_offset(to + 2 * i)] = tile;
        ((uint8_t *)rom)[rom_offset(to + 2 * i + 1)] = tile >> 8;
    }
    cpu.y = (cpu.y ^ 0x1F) - (n - 1);
    ARGUMENT(long_t, 0x0E) = to;
}
/* status: the number for now and that for the most change places, so that they are read "now / most" from left to right.
 * D + $13: the hero */
void hook_hp_now(void) { cpu.a = WORD(0x99D8 + WORD(cpu.d + 0x13)); }
void hook_hp_most(void) { cpu.a = WORD(0x9A13 + WORD(cpu.d + 0x13)); }
void hook_pp_now(void) { cpu.a = WORD(0x99DA + WORD(cpu.d + 0x13)); }
void hook_pp_most(void) { cpu.a = WORD(0x9A19 + WORD(cpu.d + 0x13)); }
/* "PSI " has been put before the name of the favorite thing */
void hook_thing_name(void) {
    static const uint8_t word[4] = {FIRST_ARABIC + 18, FIRST_ARABIC, FIRST_ARABIC + 35, C_SPACE};        /* sin, alef, ya */
    memcpy(wram + 0x9825, word, 4);
}

void hook_after_to(void) { for (int i = 0; i < 4; i++) draw_column(0); }        /* "To " has 3 letters in Arabic, too, but no space */

/* A number is chosen digit by digit, with the left button for the next higher one. The digits are signs, and have been put
 * into the window as in a mirror. D + $24: column, D + $22: row, D + $26: how many */
void hook_picked_digits(void) {
    window_t *w = &WINDOWS[slot_of(current_window)];
    int n = WORD(cpu.d + 0x26);
    for (int line = 0; line < 2; line++) {
        word_t *cell = (word_t *)(wram + w->tiles + (2 * WORD(cpu.d + 0x22) + line) * w->width * 2 + WORD(cpu.d + 0x24) * 2);
        for (int i = 0; i < n - 1 - i; i++) {
            uint16_t other = cell[i].v;
            cell[i].v = cell[n - 1 - i].v;
            cell[n - 1 - i].v = other;
        }
        for (int i = 0; i < n; i++) cell[i].v ^= MIRRORED;
    }
}

/* where the numbers stand behind longer words */
void hook_level_place(void) { cpu.a = 0x38; }
void hook_next_level_place(void) { cpu.a = 0x61; }

/* what to do in a battle: the third column stands one tile further, as the word for "Goods" in the second one is long */
void hook_battle_column(void) { if (cpu.x == 0x0B) cpu.x++; }

/* before a word of a table becomes a choice: a long one stands elsewhere */
void hook_long_word(void) {
    uint32_t at = POINTER_ARGUMENT;
    if (mem_peek(at) == JUMP) ARGUMENT(long_t, 0x0E) = peek24(at + 1);
}
#else
void hook_picked_digits(void) {}
void hook_after_to(void) {}
void hook_thing_name(void) {}
void hook_level_place(void) {}
void hook_next_level_place(void) {}
void hook_hp_now(void) {}
void hook_hp_most(void) {}
void hook_pp_now(void) {}
void hook_pp_most(void) {}
void hook_box_name(void) {}
void hook_sign_tiles(void) { if (ARABIC) cpu.x = 0x4C0; }      /* bytes; config/arabic_pictures.txt uses tiles 4A and 4B */
void hook_front(void) {}
void hook_box_width(void) {}
void hook_cast_name(void) {}
void hook_credits_name(void) {}
void hook_staff_heading(void) {}
void hook_staff_title(void) {}
void hook_staff_player(void) {}
void hook_story_text(void) {}
void hook_place_text(void) {}
void hook_wall_text(void) {}
void hook_wall_shown(void) {}
void hook_long_word(void) {}
void hook_battle_column(void) {}
void hook_left_right(void) {}
void hook_window_cells(void) {}
#endif
