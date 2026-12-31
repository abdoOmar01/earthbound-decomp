/* Corrections of mistakes in the original game, see docs/bugs.md. config/earthbound.yaml says where each is called.
 * fixes = no in earthbound.ini, or --original, leaves everything as it was. */
#include "snes.h"
#include "runtime.h"

int fixes, fix_defense;

static inline uint8_t direct(int at) { return wram[(uint16_t)(cpu.d + at)]; }
static inline uint32_t direct24(int at) { return direct(at) | direct(at + 1) << 8 | direct(at + 2) << 16; }

/* 8 bits: A = as much as can be added to `other` without starting again from 0 */
static void limit(uint8_t other) {
    if (fixes && (cpu.a & 0xFF) + other > 255) cpu.a = (cpu.a & 0xFF00) | (255 - other);
}
/* A person's values are bytes. Level, food and capsules can bring them beyond 255 */
void fix_sum(void) { limit(direct(0)); }
void fix_sum_vitality(void) { limit(wram[(uint16_t)(0x9A27 + cpu.x)]); }
void fix_sum_iq(void) { limit(wram[(uint16_t)(0x9A28 + cpu.x)]); }
/* and so is what is worked out from them with 16 */
void fix_total(void) { if (fixes && cpu.a > 255) cpu.a = 255; }

/* Some enemies have a defense of more than 255; the game took only the lower byte of it. Giygas keeps his: nobody could
 * tell whether the story still goes on otherwise */
void fix_enemy_defense(void) {
    uint32_t enemy = direct24(6);
    if (fixes && fix_defense && enemy != 0xD59589 + 34 * 94 && mem_peek(enemy + 0x3B)) cpu.a |= 255;
}

/* The brain stone does what its description says: whoever has it can always concentrate */
void fix_brain_stone(void) {
    const uint8_t *target = wram + (wram[0xA972] | wram[0xA973] << 8);
    if (!fixes || !cpu.a || target[0x0E] || target[0x0F]) return;               /* an enemy, or somebody who follows */
    int who = target[0] - 1;
    if (who < 0 || who > 3) return;
    for (int i = 0; i < 14; i++)
        if (wram[0x99CE + who * 95 + 0x23 + i] == 201) cpu.a = 0;
}

/* When nobody is left on either side, the battle is lost. It was won, with experience for nobody, and then a broken picture */
void fix_nobody_left(void) { if (fixes && !cpu.a && direct(0x17) == 1) cpu.a = 1; }
