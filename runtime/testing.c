/* For the tests: text scripts of our own, given to the game in a quiet moment. The commands in them can do nearly
 * everything (go somewhere, begin a battle, give things), so this reaches every corner of the game. */
#include <string.h>
#include "snes.h"
#include "native.h"
#include "runtime.h"

#define STUB 0xFF0000                   /* in the part of the ROM that the original does not have */
#define SCRIPTS 0xFF0100
#define END 0xFFF000                    /* the rest is for hook_window_cells in src/arabic.c */
#define MOST 64
static struct { long from; uint32_t at; } scripts[MOST];
static int count, next;
static uint32_t room = SCRIPTS;

/* as the game itself does when someone is talked to: stop everybody, show the text, close the windows, let them go on.
 * It is an interrupt for the main loop, so nothing of it is on the C stack */
static const uint8_t stub[] = {
    0xC2, 0x30,                         /* REP #$30 */
    0x48, 0xDA, 0x5A, 0x0B,             /* PHA PHX PHY PHD */
    0x7B, 0x38, 0xE9, 0x40, 0x00, 0x5B, /* TDC SEC SBC #$0040 TCD: variables of a function */
    0x22, 0x3C, 0x94, 0xC0,             /* JSL $C0943C */
    0xA5, 0x00, 0x85, 0x0E,             /* the address of the text; filled in below */
    0xA5, 0x00, 0x85, 0x10,
    0x22, 0xB1, 0x86, 0xC1,             /* JSL $C186B1 */
    0x22, 0x5F, 0xDD, 0xC1,             /* JSL $C1DD5F */
    0x22, 0x51, 0x94, 0xC0,             /* JSL $C09451 */
    0x2B, 0x7A, 0xFA, 0x68, 0x40};      /* PLD PLY PLX PLA RTI */

static void put(uint32_t at, const uint8_t *bytes, int n) { memcpy((uint8_t *)rom + rom_offset(at), bytes, n); }

/* "FRAME:HEX", or "FRAME:@ADDRESS" for a text of the game. 0 = not understood */
int testing_add(const char *spec) {
    int at = 0, b;
    long from;
    if (count == MOST || sscanf(spec, "%ld:%n", &from, &at) != 1 || !at) return 0;
    scripts[count].from = from;
    if (spec[at] == '@') { unsigned a; if (sscanf(spec + at + 1, "%x", &a) != 1) return 0; scripts[count++].at = a; return 1; }
    scripts[count++].at = room;
    for (const char *s = spec + at; *s; s += 2) {
        if (sscanf(s, "%2x", &b) != 1 || !s[1] || room >= END - 1) return 0;
        uint8_t v = b;
        put(room++, &v, 1);
    }
    static const uint8_t end[] = {0x02};
    put(room++, end, 1);
    return 1;
}

static void begin(void) {
    uint32_t text = scripts[next++].at;
    uint8_t code[sizeof stub + 4];      /* LDA #$xxxx is one byte longer than LDA $xx */
    int n = 0;
    for (int i = 0; i < (int)sizeof stub; i++) {
        if (stub[i] != 0xA5) { code[n++] = stub[i]; continue; }
        uint16_t v = i < 18 ? text : text >> 16;
        code[n++] = 0xA9; code[n++] = v; code[n++] = v >> 8;
        i++;
    }
    put(STUB, code, n);
    interrupt_to(STUB);
}

void hook_main_loop(void) {
    if (next == count || frame_no < scripts[next].from) return;
    /* not while a door, a battle or something else is about to begin */
    if (wram[0x5D60] | wram[0x4DBA] | wram[0x4DC2] | wram[0x5D9A] | wram[0x5D74]) return;
    if ((wram[0x5E02] | wram[0x5E03] << 8) != (wram[0x5E04] | wram[0x5E05] << 8)) return;
    native_interrupt(0xC0B828, begin);
}
