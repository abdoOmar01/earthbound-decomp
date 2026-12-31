/* The wide picture, see wide.c. */
#ifndef WIDE_H
#define WIDE_H
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include "runtime.h"
#include "ppu.h"

/* pixels, always even. The game knows walls only up to 64 tiles around, so people cannot walk about further away */
#define WIDE_MAX 432
extern int wide_width;                  /* PIC_W = only the original picture */
extern uint32_t wide_fb[WIDE_MAX * PIC_H];
extern int wide_unseen;                 /* nobody will look at the next picture */

void wide_set_width(int w);             /* from the next picture on */
void wide_check(FILE *f);
void wide_loaded(void);                 /* a save state */
void wide_line(int row);                /* a line was drawn: draw the wide one, too */
/* the tile at x, y of a layer (scrolling included, 10 bits), which is outside the original picture; -1 = none */
int wide_tile(const ppu_regs_t *r, int bg, int x, int y);

/* 8 points of a layer of 256 colors, there, too; NULL = nothing but tiles */
const uint8_t *wide_points(int bg, int x, int y);

/* the sides of the poster before the title; made by tools/editable/poster.py */
#define POSTER_SIDE 88
extern const uint16_t poster_map[1024];
extern const uint8_t poster_sides[226][2 * POSTER_SIDE];

/* sprites that the console cannot show */
typedef struct { int16_t x; uint8_t y, tile, attr, large, before; } far_sprite_t;
#define MOST_FAR 512
extern far_sprite_t wide_sprites[MOST_FAR];
extern int wide_nsprites;
#endif
