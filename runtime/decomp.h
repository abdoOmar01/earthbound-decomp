/* Hand-written C (src/) in place of recompiled functions, see decomp.c.
 *
 *   ENTRY(f_C44E4D, .keeps = 0) { let_tile_go(cpu.a & 0x3FF); }
 *
 * replaces the function at $C4:4E4D. The body passes the registers to a normal C function and puts the result
 * back. tools/recomp.py finds these lines and leads every call here. */
#ifndef DECOMP_H
#define DECOMP_H
#include "native.h"

enum { A = 1, X = 2, Y = 4, CARRY = 8, ZERO = 16, NEGATIVE = 32, OVERFLOW_FLAG = 64 };

typedef struct {
    const char *name;
    void (*body)(void);
    int keeps;              /* registers and flags that callers rely on: results, or left unchanged */
    uint32_t differs[4];    /* addresses in $7E and $7F that may differ: pairs, from and to */
} entry_t;

#define ENTRY(fn, ...)                                                        \
    static void fn##_body(void);                                              \
    const entry_t fn##_entry = {.name = #fn, .body = fn##_body, __VA_ARGS__}; \
    static void fn##_body(void)

enum { RUN_C, RUN_ORIGINAL, RUN_VERIFY };
extern int run_mode;
extern const char *verify_only;         /* names of the functions to compare, NULL = all */
extern int c_depth;                     /* C functions on the stack: no save state can hold them */
int verify_report(void);                /* number of functions that differ */

/* called by generated code. how: 1 = ends with RTL; + 2 * (widths of the registers at the end) */
void decompiled(const entry_t *e, uint32_t at, int how, fn_t original);

/* a trial run: rolled back afterwards; time stands still, and nothing is heard */
extern int suspended;
void trial_failed(void) __attribute__((noreturn));      /* something in it cannot be compared */
void trial_sound(int port, uint8_t v);
size_t cpu_trial_state(uint8_t *buf, int save);         /* cpu.c */
void cpu_trial_begin(void);
size_t ppu_trial_state(uint8_t *buf, int save);         /* ppu.c */

/* ---- for src/ ---- */
void call_game(uint32_t at);            /* a function of the game, with the registers as they are */

#endif
