/* Runs hand-written C in place of recompiled functions, and proves it equivalent.
 *
 * Normal play uses the C version, which takes no time on the emulated machine. --original uses the recompiled
 * function, cycle for cycle.
 *
 * --verify does both. For every call, while time stands still:
 *   1. run the original, keep the result, roll back
 *   2. run the C version, compare, roll back
 * then the original runs for real, so the game itself stays exact and its frame logs must be those of --original.
 * Registers that the C version does not claim to set are filled with rubbish afterwards: if a caller did need one,
 * the frame logs show it.
 *
 * A function that waits for the next picture is compared as if the picture were dark and text appeared at once. */
#include <stdlib.h>
#include <string.h>
#include "decomp.h"
#include "runtime.h"

int run_mode, suspended, c_depth;
const char *verify_only;

static enum { NONE, TRIAL_ORIGINAL, TRIAL_C } trial;
static jmp_buf trial_abort;
static int originals;                   /* originals of C functions that are running for real */

#define MAX_ENTRIES 1024
#define OFTEN 400                       /* after so many calls only every 16th is compared */
static struct { const entry_t *e; long calls, checked, skipped, failed; } stats[MAX_ENTRIES];
static int nstats;

static int stat_of(const entry_t *e) {
    for (int i = 0; i < nstats; i++)
        if (stats[i].e == e) return i;
    if (nstats == MAX_ENTRIES) fatal("raise MAX_ENTRIES");
    stats[nstats].e = e;
    return nstats++;
}

int verify_report(void) {
    int failed = 0;
    for (int i = 0; i < nstats; i++) {
        fprintf(stderr, "verify %s: %ld calls, %ld checked, %ld skipped, %ld failed\n", stats[i].e->name, stats[i].calls,
                stats[i].checked, stats[i].skipped, stats[i].failed);
        failed += stats[i].failed > 0;
    }
    return failed;
}

/* ---- results ---- */
#define SHADOW_KEPT 4                   /* return addresses that a function may use up */
#define MAX_SOUNDS 256
#define PPU_MOST 0x11000
typedef struct {
    regs_t cpu;
    uint8_t wram[WRAM_SIZE], sram[SRAM_SIZE], ppu[PPU_MOST];
    uint16_t sound[MAX_SOUNDS];
    int sounds;
} result_t;
static result_t *trial_result;

void trial_failed(void) {
    longjmp(trial_abort, 1);
}
void trial_sound(int port, uint8_t v) {
    if (trial_result->sounds == MAX_SOUNDS) trial_failed();
    trial_result->sound[trial_result->sounds++] = port << 8 | v;
}

static void collect(result_t *r) {
    r->cpu = cpu;
    memcpy(r->wram, wram, sizeof wram);
    memcpy(r->sram, sram, sizeof sram);
    ppu_trial_state(r->ppu, 1);
}

/* Left over by the game's arithmetic and copying routines ($C0:85B7..., $8FF7...), which nobody reads later */
static int is_scratch(int a) { return (a >= 0x91 && a <= 0x99) || (a >= 0xB0 && a <= 0xB7) || a == 0xC4 || a == 0xC5 || a == 0x288E || a == 0x288F; }

static int differ(const entry_t *e, const result_t *o, const result_t *c, uint16_t s, uint16_t d) {
    int bad = 0;
    char where[1024] = "";
#define DIFFER(...) do { if (bad++ < 10) snprintf(where + strlen(where), sizeof where - strlen(where), __VA_ARGS__); } while (0)
#define SAME(bit, name, field) if ((e->keeps & (bit)) && o->cpu.field != c->cpu.field) DIFFER(" " name "=%X/%X", o->cpu.field, c->cpu.field)
    SAME(A, "A", a); SAME(X, "X", x); SAME(Y, "Y", y);
    SAME(CARRY, "carry", fc); SAME(ZERO, "zero", fz); SAME(NEGATIVE, "negative", fn); SAME(OVERFLOW_FLAG, "overflow", fv);
#undef SAME
#define SAME(name, field) if (o->cpu.field != c->cpu.field) DIFFER(" " name "=%X/%X", o->cpu.field, c->cpu.field)
    SAME("S", s); SAME("D", d); SAME("bank", db); SAME("PC", pc); SAME("PB", pb); SAME("M", fm); SAME("X-width", fx); SAME("I", fi);
#undef SAME
    for (int a = 0; a < WRAM_SIZE; a++) {
        if (o->wram[a] == c->wram[a] || is_scratch(a)) continue;
        if (a <= s && a > s - 0x180) continue;                  /* what is left on the stack */
        if (a < d && a >= d - 0x180) continue;                  /* the variables of functions that have ended */
        int ok = 0;
        for (int i = 0; i < 4; i += 2) ok |= e->differs[i + 1] && (uint32_t)a + 0x7E0000 >= e->differs[i] && (uint32_t)a + 0x7E0000 <= e->differs[i + 1];
        if (!ok) DIFFER(" %06X=%02X/%02X", 0x7E0000 + a, o->wram[a], c->wram[a]);
    }
    for (int a = 0; a < SRAM_SIZE; a++)
        if (o->sram[a] != c->sram[a]) DIFFER(" save[%04X]=%02X/%02X", a, o->sram[a], c->sram[a]);
    size_t n = ppu_trial_state(NULL, 1);
    for (size_t i = 0; i < n; i++)
        if (o->ppu[i] != c->ppu[i]) DIFFER(" ppu[%d]=%02X/%02X", (int)i, o->ppu[i], c->ppu[i]);
    if (o->sounds != c->sounds || memcmp(o->sound, c->sound, o->sounds * 2)) DIFFER(" sounds: %d/%d", o->sounds, c->sounds);
    if (bad) fprintf(stderr, "MISMATCH %s frame %ld: %d values, original/C:%s\n", e->name, frame_no, bad, where);
    return bad;
}

/* ---- running ---- */
static void run_c(const entry_t *e, int how) {
    c_depth++;
    e->body();
    c_depth--;
    cpu.fm = how >> 2 & 1;
    cpu.fx = how >> 1 & 1;
    if (how & 1) i_rtl(); else i_rts();
    returns();
}

static uint8_t rubbish(void) {
    static uint32_t seed = 0x1234567;
    seed = seed * 1664525u + 1013904223u;
    return seed >> 24;
}

/* dark: as if the picture were dark and text appeared at once, for functions that wait otherwise */
static int verify(const entry_t *e, int how, fn_t original, int i, int dark) {
    static uint8_t *before;
    static result_t by_original, by_c;
    static shadow_t kept[SHADOW_KEPT];
    size_t n = cpu_trial_state(NULL, 1);
    if (!before) {
        before = malloc(n + ppu_trial_state(NULL, 1));
        if (ppu_trial_state(NULL, 1) > PPU_MOST) fatal("raise PPU_MOST");
    }
    cpu_trial_state(before, 1);
    ppu_trial_state(before + n, 1);
    int level = ssp, first = level > SHADOW_KEPT ? level - SHADOW_KEPT : 0, depth = c_depth;
    memcpy(kept, shadow + first, sizeof kept);
    uint16_t s = cpu.s, d = cpu.d;
    volatile int done = 0;
    for (volatile int pass = 0; pass < 2 && done == pass; pass++) {
        trial_result = pass ? &by_c : &by_original;
        trial_result->sounds = 0;
        trial = pass ? TRIAL_C : TRIAL_ORIGINAL;
        suspended = 1;
        cpu_trial_begin();
        if (dark) {
            wram[0x0D] = 0x80;
            wram[0x9622] = 1;
            wram[0x9E2B] = wram[0x9E2C] = 0;
        }
        if (setjmp(trial_abort) == 0) {
            if (pass) run_c(e, how);
            else { original(); run_trampoline(); }
            if (ssp == level - 1 && !next_fn) { collect(trial_result); done++; }
        }
        suspended = 0;
        c_depth = depth;
        next_fn = NULL;
        ssp = level;
        memcpy(shadow + first, kept, sizeof kept);
        cpu_trial_state(before, 0);
        ppu_trial_state(before + n, 0);
    }
    trial = NONE;
    if (done < 2) return 0;
    stats[i].checked++;
    if (differ(e, &by_original, &by_c, s + 2 + (how & 1), d)) stats[i].failed++;
    return 1;
}

void decompiled(const entry_t *e, uint32_t at, int how, fn_t original) {
    if (run_mode == RUN_ORIGINAL || trial == TRIAL_ORIGINAL) { original(); return; }
    if (run_mode == RUN_C || trial == TRIAL_C) { run_c(e, how); return; }
    if (verify_only && !strstr(verify_only, e->name)) { original(); return; }
    int i = stat_of(e);
    if (stats[i].calls++ < OFTEN || stats[i].calls % 16 == 0)
        if (!verify(e, how, original, i, 0) && !verify(e, how, original, i, 1)) stats[i].skipped++;
    int level = ssp;
    originals++;
    original();
    run_trampoline();
    originals--;
    /* inside the original of another C function: its C version does not use the results */
    if (ssp != level - 1 || next_fn || originals) return;
    if (!(e->keeps & A)) cpu.a = rubbish() << 8 | rubbish();
    if (!(e->keeps & X)) cpu.x = cpu.fx ? rubbish() : rubbish() << 8 | rubbish();
    if (!(e->keeps & Y)) cpu.y = cpu.fx ? rubbish() : rubbish() << 8 | rubbish();
    if (!(e->keeps & CARRY)) cpu.fc = rubbish() & 1;
    if (!(e->keeps & ZERO)) cpu.fz = rubbish() & 1;
    if (!(e->keeps & NEGATIVE)) cpu.fn = rubbish() & 1;
    if (!(e->keeps & OVERFLOW_FLAG)) cpu.fv = rubbish() & 1;
}

/* ---- services for src/ ---- */
/* The return address is in an unused place, so nothing else can match it. Both kinds of functions can be
 * called: what RTS leaves of the three bytes is taken away here. */
#define FROM_C 0xFFF0
void call_game(uint32_t at) {
    uint16_t s = cpu.s;
    uint8_t bank = cpu.pb;
    cpu.pb = at >> 16;
    cpu.pc = FROM_C;
    cpu.fm = cpu.fx = 0;
    if (ends_far(at)) i_jsl(at); else i_jsr(at);
    /* i_jsl and i_jsr push the address of their last byte; make it ours */
    wram[(uint16_t)(cpu.s + 1)] = (FROM_C - 1) & 0xFF;
    wram[(uint16_t)(cpu.s + 2)] = (FROM_C - 1) >> 8;
    int level = enter((at & 0xFF0000) | FROM_C, s);
    dispatch();
    if (!returned(level) || cpu.s != s) fatal("the function at %06X did not return to C", at);
    cpu.pb = bank;
    cpu.fm = cpu.fx = 0;
}
