/* The wide picture: what the console shows, and more to the left and right of it. */
#include <string.h>
#include "snes.h"
#include "wide.h"

int wide_width = PIC_W;
uint32_t wide_fb[WIDE_MAX * PIC_H];
int wide_unseen;
far_sprite_t wide_sprites[MOST_FAR];
int wide_nsprites;

uint16_t wide_tile(const ppu_regs_t *r, int bg, int x, int y) { return ppu_map_entry(r, bg, x >> 3, y >> 3); }

void wide_set_width(int w) {
    if (w == wide_width) return;
    wide_width = w;
    memset(wide_fb, 0, sizeof wide_fb);
}

void wide_line(int row) {
    if (wide_width == PIC_W || wide_unseen) return;
    int at = (wide_width - PIC_W) / 2;
    ppu_render(row, -at, wide_width - at, wide_fb + row * wide_width);
}

void wide_loaded(void) {}
