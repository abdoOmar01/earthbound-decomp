/* The wide picture: what the console shows, and more to the left and right of it.
 *
 * Where someone walks around, the sides come from the map of the world in the ROM, drawn with the tiles that are
 * loaded at the moment. Everything else continues what is in the video memory, and windows are only in the middle. */
#include <string.h>
#include "snes.h"
#include "wide.h"

int wide_width = PIC_W;
uint32_t wide_fb[WIDE_MAX * PIC_H];
int wide_unseen;
far_sprite_t wide_sprites[MOST_FAR];
int wide_nsprites;

static inline uint16_t w16(int a) { return wram[a] | wram[a + 1] << 8; }
static inline uint32_t rom24(uint32_t a) { const uint8_t *p = rom + rom_offset(a); return p[0] | p[1] << 8 | p[2] << 16; }

/* ---- the map of the world ----
 * 256 x 320 blocks of 4 x 4 tiles. Areas of 8 x 4 blocks have a tileset; the game shows only those with the one it has loaded. */
#define BLOCKS_X 256
#define BLOCKS_Y 320
enum { TILESET = 0x436E, ARRANGEMENTS = 0x18000 };

/* -1 = another tileset, or outside the world */
static int block_at(int x, int y) {
    if (x < 0 || y < 0 || x >= BLOCKS_X || y >= BLOCKS_Y) return -1;
    if (rom[rom_offset(0xD7A800 + (y >> 2) * 32 + (x >> 3))] >> 3 != w16(TILESET)) return -1;
    int at = (y >> 3) << 8 | x;
    int high = rom[rom_offset((y & 4 ? 0xD78000 : 0xD75000) + at)] >> (y & 3) * 2 & 3;
    return high << 8 | rom[rom_offset(rom24(0xC42F64 + (y & 7) * 4) + at)];
}

/* the first layer; x, y in tiles */
static uint16_t tile_at(int x, int y, uint8_t *empty) {
    int block = block_at(x >> 2, y >> 2), at = ((block < 0 ? 0 : block) * 16 + (y & 3) * 4 + (x & 3)) * 2;
    *empty = block < 0 || (!block && !cgram[0]);        /* with another colour behind everything it is the sea */
    return w16(ARRANGEMENTS + at);
}
/* the second one, in front of people, is made from it */
static int tile_above(uint16_t t) {
    if (ARABIC && sign_in_front(t & 0x3FF)) return (t - 0x200) | 0x2000;
    return (t & 0x3FF) < (ARABIC ? FIRST_SIGN : 0x180) ? t | 0x2000 : -1;
}

/* ---- what the picture shows ---- */
#define MARGIN 24                       /* tiles beyond the picture at the left and right... */
#define ABOVE 16                        /* ...and above and below, where rooms may be connected */
#define COLUMNS (33 + 2 * MARGIN)
#define ROWS (29 + 2 * ABOVE)
static struct {
    int is_map;
    int x, y;                           /* tile of the world in the upper left corner */
    int left, top;                      /* the same tile in the layer's own numbers */
    uint16_t tile[ROWS][COLUMNS];
    uint8_t empty[ROWS][COLUMNS];       /* nothing is there on the map */
    uint8_t seen[ROWS][COLUMNS];        /* belongs to the place in the middle */
} view;

/* the number nearest to `near` that ends like the scroll register */
static int whole(int near, int scroll) { return near + (((scroll - near + 512) & 1023) - 512); }

static void look_at_map(const ppu_regs_t *r) {
    view.is_map = 0;
    if ((r->bgmode & 7) != 1 || r->bgsc[0] >> 2 != 0x38 >> 2 || w16(TILESET) > 31) return;
    view.left = r->hofs[0] >> 3;
    view.top = (r->vofs[0] + 1) >> 3;
    view.x = whole((int16_t)w16(0x31), r->hofs[0]) >> 3;
    view.y = (whole((int16_t)w16(0x33), r->vofs[0]) + 1) >> 3;
    int wrong = 0;
    for (int y = 0; y < ROWS; y++)
        for (int x = 0; x < COLUMNS; x++)
            view.tile[y][x] = tile_at(view.x + x - MARGIN, view.y + y - ABOVE, &view.empty[y][x]);
    for (int y = 0; y < 28; y++)
        for (int x = 0; x < 32; x++)
            wrong += view.tile[y + ABOVE][x + MARGIN] != ppu_map_entry(r, 0, view.left + x, view.top + y);
    if (wrong > 100) return;
    view.is_map = 1;

    /* Rooms of different houses lie next to each other, with nothing between them. Only what is connected to something
     * in the middle belongs to it. */
    static uint16_t queue[ROWS * COLUMNS];
    int n = 0;
    memset(view.seen, 0, sizeof view.seen);
    for (int y = ABOVE; y < ABOVE + 29; y++)
        for (int x = MARGIN; x < MARGIN + 33; x++)
            if (!view.empty[y][x]) { view.seen[y][x] = 1; queue[n++] = y * COLUMNS + x; }
    while (n) {
        int at = queue[--n], x = at % COLUMNS, y = at / COLUMNS;
        static const int8_t dx[4] = {1, -1, 0, 0}, dy[4] = {0, 0, 1, -1};
        for (int d = 0; d < 4; d++) {
            int u = x + dx[d], v = y + dy[d];
            if (u < 0 || v < 0 || u >= COLUMNS || v >= ROWS || view.seen[v][u] || view.empty[v][u]) continue;
            view.seen[v][u] = 1;
            queue[n++] = v * COLUMNS + u;
        }
    }
}

int wide_tile(const ppu_regs_t *r, int bg, int x, int y) {
    if (view.is_map) {
        if (bg > 1) return -1;
        int u = (x >> 3) - (r->hofs[bg] >> 3) + MARGIN, v = ((y >> 3) - view.top) + ABOVE;
        if (bg == 1) v = (y >> 3) - ((r->vofs[1] + 1) >> 3) + ABOVE;
        if (u < 0 || v < 0 || u >= COLUMNS || v >= ROWS || !view.seen[v][u]) return -1;
        return bg ? tile_above(view.tile[v][u]) : view.tile[v][u];
    }
    /* the moving backgrounds of battles and menus are made to be repeated; everything else is a picture of its own */
    int base = r->bgsc[bg] & 0xFC, tiles = r->bgnba[0] | r->bgnba[1] << 8;
    if ((base == 0x58 || base == 0x5C || base == 0x0C) && (tiles == 0x0610 || tiles == 0x3106)) return ppu_map_entry(r, bg, x >> 3, y >> 3);
    /* a town map: its checked border goes on. The first row has nothing else */
    if (r->bgsc[0] == 0x30 && bg == 0) return ppu_map_entry(r, bg, (x >> 3 ^ y >> 3) & 1, 0);
    if (ARABIC && r->bgmode == 0x0B && bg == 0) return ppu_map_entry(r, bg, 0, y >> 3);     /* the title: its red bands go on */
    return -1;
}

void wide_set_width(int w) {
    if (w == wide_width) return;
    wide_width = w;
    memset(wide_fb, 0, sizeof wide_fb);
}

void wide_line(int row) {
    if (wide_width == PIC_W || wide_unseen) return;
    if (row == 0) look_at_map(&ppu);
    int at = (wide_width - PIC_W) / 2;
    uint32_t *out = wide_fb + row * wide_width;
    ppu_render(row, -at, wide_width - at, out);
    if (ppu.bgmode == 3)                                /* a picture of 256 colours has nothing behind it */
        for (int x = 0; x < at; x++) out[x] = out[wide_width - 1 - x] = 0;
    if (!view.is_map) return;
    int v = ((row + 1 + ppu.vofs[0]) >> 3) - view.top + ABOVE;
    for (int x = -at; x < wide_width - at; x++) {       /* no people in the house next door, either */
        if (x == 0) x = PIC_W;
        int u = ((x + ppu.hofs[0]) >> 3) - view.left + MARGIN;
        if (u < 0 || v < 0 || u >= COLUMNS || v >= ROWS || !view.seen[v][u]) out[x + at] = 0;
    }
}

/* ---- people at the sides ----
 * The game makes people when they come near the picture, and removes them when they are far from it. These hooks move
 * the limits (config/earthbound.yaml has the places). */
static int more(void) { return (wide_width - PIC_W) / 2; }              /* pixels at each side */
static int more_tiles(void) { return (more() + 7) >> 3; }
static int more_areas(void) { return (more_tiles() + 7) >> 3; }         /* of 8 tiles */

void hook_column_right(void) { cpu.a += more_tiles(); }
void hook_column_left(void) { cpu.a -= more_tiles(); }
void hook_areas_right(void) { cpu.a += more_areas(); }
void hook_areas_left(void) { cpu.a -= more_areas(); }
void hook_limit_right(void) { cpu.a += more(); }
void hook_limit_left(void) { cpu.a -= more(); }
/* walls and blocks: up to 64 tiles from left to right */
void hook_walls(void) { if (more()) cpu.a += 6; }

/* a place in the picture: as if the sides were not there */
void hook_place(void) {
    int x = (int16_t)cpu.a, w = more();
    if (x < 0) x = x + w > 0 ? 0 : x + w;
    else if (x > 255) x = x - w < 255 ? 255 : x - w;
    cpu.a = x;
}

/* sprites that begin at 256 or more, which the console has no numbers for; one list for each of the game's two */
static struct { int n; far_sprite_t s[MOST_FAR]; } far[2];
void hook_sprites_begin(void) { far[wram[0x2E] == 2].n = 0; }
void hook_sprite_piece(void) {
    int second = wram[0x2E] == 2, x = (int16_t)((cpu.a & 0xFF) << 8 | cpu.a >> 8);
    if (x < 256 || x >= 256 + more() || far[second].n == MOST_FAR) return;
    uint32_t piece = (uint32_t)cpu.db << 16 | cpu.y;
    far[second].s[far[second].n++] = (far_sprite_t){x, wram[0x9F], mem_peek(piece + 1), mem_peek(piece + 2),
                                                    mem_peek(piece + 4) & 1, (cpu.x - (second ? 0x800 : 0x500)) >> 2};
}
/* the vertical blank gives the console its list */
void hook_sprites_shown(void) {
    int second = wram[0x2C] == 2;
    wide_nsprites = far[second].n;
    memcpy(wide_sprites, far[second].s, wide_nsprites * sizeof *wide_sprites);
}

/* For tools/widecheck.py, after every frame: who came to be in the middle of the picture, and whether its middle is right */
void wide_check(FILE *f) {
    static uint8_t was[30];
    static int dark = 60;
    if ((wram[0x0D] & 0x8F) != 15 || wram[0x28] || !view.is_map) dark = 60;     /* a new place */
    else if (dark) dark--;
    int w = more();
    for (int i = 0; i < 30; i++) {
        int there = !(wram[0x0A62 + i * 2 + 1] & 0x80), x = (int16_t)w16(0x0B16 + i * 2), y = (int16_t)w16(0x0B52 + i * 2);
        if (there && !was[i] && !dark && x > 8 - w && x < 248 + w && y > 16 && y < 210)
            fprintf(f, "appears %ld person %d number %04X at %d %d\n", frame_no, i, w16(0x2C9A + i * 2), x, y);
        was[i] = there;
        if (there && frame_no % 100 == 0) fprintf(f, "there %ld person %d number %04X at %d %d\n", frame_no, i, w16(0x2C9A + i * 2), x, y);
    }
    for (int row = 0; w && row < PIC_H; row++)
        if (memcmp(framebuffer + row * PIC_W, wide_fb + row * wide_width + w, PIC_W * 4)) { fprintf(f, "middle %ld row %d\n", frame_no, row); break; }
}

void wide_loaded(void) { far[0].n = far[1].n = wide_nsprites = 0; }
