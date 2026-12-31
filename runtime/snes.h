/* Shared state and helpers for the EarthBound runtime.
 *
 * The machine
 * -----------
 *   cpu.c    the processor: memory, DMA, timing of the picture lines, interpreter
 *   native.c runs the recompiled code (gen/), or the interpreter where there is none
 *   ppu.c    picture
 *   sound.c  sound, with the SPC700 and DSP in apu/
 *
 * Time is counted in master clocks (21.477 MHz). The processor is the clock: each
 * access to memory takes its time, and what falls due meanwhile (the end of a line,
 * a timer) happens at that moment. Interrupts are taken between instructions.
 *
 * Code and data locations are 24-bit addresses. The ROM is seen as a whole from
 * $C0:0000 on, and the upper halves of its banks also in $00-$3F and $80-$BF.
 */
#ifndef EB_SNES_H
#define EB_SNES_H

#include <stdint.h>
#include <stdio.h>
#include <setjmp.h>

/* ---- processor ---- */
typedef struct {
    uint16_t a, x, y, s, d, pc;
    uint8_t db, pb;
    uint8_t fc, fz, fi, fd, fx, fm, fv, fn;     /* 0 or 1 */
    uint8_t e;                                  /* emulation mode */
    uint8_t waiting, stopped;                   /* WAI, STP */
} regs_t;
extern regs_t cpu;

/* ---- memory ---- */
#ifndef ARABIC
#define ARABIC 0                        /* 1: the Arabic version */
#endif
/* In the Arabic version the tiles of the map from FIRST_SIGN on are not in front of people. The second pictures of those tiles,
   $200 later, are signs (tools/editable/arabic_signs.py), and these are in front, but not the ones from FLAT_SIGN on, nor any of
   the picture set for shops. */
enum { FIRST_SIGN = 0x114, FLAT_SIGN = 0x356, SHOPS = 12 };
#define ROM_SIZE 0x400000               /* the last quarter is empty in the original (it repeats the third) */
#define WRAM_SIZE 0x20000
#define SRAM_SIZE 0x2000
extern const uint8_t rom[ROM_SIZE];
extern uint8_t wram[WRAM_SIZE];         /* $7E-$7F, the first 8 KB also at $0000 */
extern uint8_t sram[SRAM_SIZE];         /* battery save, $6000-$7FFF of the banks $20-$3F: the same in each of them */

/* is this tile of the map a sign in front of people? $4372: the picture set */
static inline int sign_in_front(int tile) { return tile >= 0x200 + FIRST_SIGN && tile < FLAT_SIGN && wram[0x4372] != SHOPS; }

uint8_t mem_read(uint32_t a);
void mem_write(uint32_t a, uint8_t v);
uint8_t mem_peek(uint32_t a);           /* ROM and RAM only, without taking time */
static inline uint32_t rom_offset(uint32_t a) { return a & 0x3FFFFF; }

void fatal(const char *fmt, ...) __attribute__((noreturn));
extern int verbose;

#endif
