/* Small services of the game's core that the other files use. */
#include "game.h"

void wait_frame(void) { call_game(0xC12DD5); }                          /* and draws the windows */
void play_sound(int n) { cpu.a = n; call_game(0xC0ABE0); }

/* $C0:8643: now if the picture is dark, else in the next vertical blank. `from` is in $7E */
void copy_to_picture(uint16_t to, uint16_t from, uint16_t size) {
    BYTE(0x91) = 0;
    WORD(0x92) = size;
    WORD(0x94) = from;
    BYTE(0x96) = 0x7E;
    WORD(0x97) = to;
    call_game(0xC08643);
}
