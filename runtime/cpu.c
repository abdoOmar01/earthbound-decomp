/* The processor: memory, DMA, the timing of picture lines, single instructions. */
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include "snes.h"
#include "native.h"
#include "runtime.h"
#include "wide.h"
#include "decomp.h"

regs_t cpu;
uint8_t wram[WRAM_SIZE], sram[SRAM_SIZE];
int verbose, attention;
jmp_buf top_jmp;

#define LINE_CLOCKS 1364
#define LINES 262
#define H_BLANK 1104
#define VBLANK_LINE (PIC_H + 1)
#define NEVER UINT64_MAX

FILE *cpu_trace;
static uint64_t clk;                    /* master clocks */
static uint64_t event_at;               /* the next of these: */
static struct {
    uint64_t line_start, irq_at, pads_ready;
    int line, in_hblank;
    uint8_t nmi_flag, nmi_pending, irq_flag;    /* $4210, $4211 */
    uint8_t nmitimen, wrio, hdma_on, fast_rom;
    uint16_t h_time, v_time;
    uint8_t factor;
    uint16_t dividend, quotient, product;       /* product: also the rest of a division */
    uint32_t wram_port;
    uint16_t pads[2];                   /* as read at the beginning of the vertical blank */
    uint8_t strobe, shifted[2];         /* $4016, $4017 */
    uint8_t bus;                        /* the last value on it, for addresses where nothing is */
} io;
typedef struct {
    uint8_t mode, port, bank, bank_2, lines, unused;
    uint16_t address, count, table;     /* count: also the address of an indirect HDMA */
    uint8_t active, transfers;
} dma_t;
static dma_t dma[8];
static struct { uint64_t clocks; int lines, loading, recent; } held;        /* the picture's end, see hold() */

uint64_t cpu_time(void) { return clk; }
int scan_line(void) { return io.line; }
int scan_dot(void) { return (int)(clk - io.line_start) / 4; }

/* what between() looks at */
static void look(void) { attention = !suspended && (io.nmi_pending || io.irq_flag || boundary_pending); }

/* ---- memory ---- */
static uint8_t dma_register(uint16_t a) {
    const dma_t *d = &dma[a >> 4 & 7];
    switch (a & 15) {
    case 0: return d->mode;
    case 1: return d->port;
    case 2: return d->address;
    case 3: return d->address >> 8;
    case 4: return d->bank;
    case 5: return d->count;
    case 6: return d->count >> 8;
    case 7: return d->bank_2;
    case 8: return d->table;
    case 9: return d->table >> 8;
    case 10: return d->lines;
    case 11: case 15: return d->unused;
    }
    return io.bus;
}
static void set_dma_register(uint16_t a, uint8_t v) {
    dma_t *d = &dma[a >> 4 & 7];
    switch (a & 15) {
    case 0: d->mode = v; break;
    case 1: d->port = v; break;
    case 2: d->address = (d->address & 0xFF00) | v; break;
    case 3: d->address = (d->address & 0xFF) | v << 8; break;
    case 4: d->bank = v; break;
    case 5: d->count = (d->count & 0xFF00) | v; break;
    case 6: d->count = (d->count & 0xFF) | v << 8; break;
    case 7: d->bank_2 = v; break;
    case 8: d->table = (d->table & 0xFF00) | v; break;
    case 9: d->table = (d->table & 0xFF) | v << 8; break;
    case 10: d->lines = v; break;
    case 11: case 15: d->unused = v; break;
    }
}

static void find_event(void) {
    if (suspended) return;
    event_at = io.line_start + (io.in_hblank ? LINE_CLOCKS : H_BLANK);
    if (io.irq_at < event_at) event_at = io.irq_at;
}

/* when the H/V timer strikes in this line, if it still will */
static void set_timer(void) {
    int mode = io.nmitimen >> 4 & 3;
    io.irq_at = NEVER;
    if (mode && (mode == 1 || io.line == io.v_time)) {
        uint64_t t = io.line_start + (mode == 2 ? 10 : io.h_time * 4 + 14);
        if (t >= clk && io.h_time < 340) io.irq_at = t;
    }
    find_event();
}

static uint8_t register_read(uint16_t a) {
    uint8_t v;
    switch (a) {
    case 0x4016: case 0x4017: {
        int n = a & 1;
        v = io.shifted[n] < 12 ? pad_state[n] >> io.shifted[n] & 1 : io.shifted[n] < 16 ? 0 : 1;
        if (!io.strobe && io.shifted[n] < 16) io.shifted[n]++;
        return v | (n ? 0x1C : 0);
    }
    case 0x4210: v = io.nmi_flag << 7 | 2; io.nmi_flag = 0; return v;
    case 0x4211: v = io.irq_flag << 7; io.irq_flag = 0; look(); return v;
    case 0x4212: {
        int dot = scan_dot();
        return (io.line >= VBLANK_LINE) << 7 | (dot < 1 || dot >= 274) << 6 | (clk < io.pads_ready);
    }
    case 0x4213: return io.wrio;
    case 0x4214: return io.quotient;
    case 0x4215: return io.quotient >> 8;
    case 0x4216: return io.product;
    case 0x4217: return io.product >> 8;
    case 0x4218: case 0x4219: case 0x421A: case 0x421B: {
        /* the first button that arrives is the highest bit */
        uint16_t p = io.pads[a >> 1 & 1], w = 0;
        for (int i = 0; i < 12; i++) w |= (p >> i & 1) << (15 - i);
        return a & 1 ? w >> 8 : w;
    }
    case 0x421C: case 0x421D: case 0x421E: case 0x421F: return 0;
    }
    return a >= 0x4300 && a < 0x4380 ? dma_register(a) : io.bus;
}

static uint8_t b_bus_read(uint8_t a) {
    if (a < 0x40) return ppu_read(a);
    if (a < 0x80) { apu_catchup(clk - held.clocks); return apu_read(a); }
    if (a == 0x80) { uint8_t v = wram[io.wram_port]; io.wram_port = (io.wram_port + 1) & 0x1FFFF; return v; }
    return io.bus;
}
static void b_bus_write(uint8_t a, uint8_t v) {
    if (a < 0x40) ppu_write(a, v);
    else if (a < 0x80) {
        apu_catchup(clk - held.clocks);
        if (held.recent) apu_let_read(a, clk - held.clocks);
        apu_write(a, v);
    }
    else switch (a) {
    case 0x80: wram[io.wram_port] = v; io.wram_port = (io.wram_port + 1) & 0x1FFFF; break;
    case 0x81: io.wram_port = (io.wram_port & 0x1FF00) | v; break;
    case 0x82: io.wram_port = (io.wram_port & 0x100FF) | v << 8; break;
    case 0x83: io.wram_port = (io.wram_port & 0xFFFF) | (v & 1) << 16; break;
    }
}

uint8_t mem_read(uint32_t address) {
    uint8_t b = address >> 16;
    uint16_t a = address;
    if (b == 0x7E || b == 0x7F) return wram[address & 0x1FFFF];
    if ((b & 0x40) || a >= 0x8000) return rom[rom_offset(address)];
    if (a < 0x2000) return wram[a];
    if (a < 0x2200) return a >= 0x2100 ? b_bus_read(a) : io.bus;
    if (a >= 0x4000 && a < 0x4400) return register_read(a);
    if (a >= 0x6000 && (b & 0x20)) return sram[a & 0x1FFF];
    return io.bus;
}

uint8_t mem_peek(uint32_t address) {
    uint8_t b = address >> 16;
    uint16_t a = address;
    if (b == 0x7E || b == 0x7F) return wram[address & 0x1FFFF];
    if ((b & 0x40) || a >= 0x8000) return rom[rom_offset(address)];
    return a < 0x2000 ? wram[a] : a >= 0x6000 && (b & 0x20) ? sram[a & 0x1FFF] : 0;
}

static void run_dma(uint8_t channels);

void mem_write(uint32_t address, uint8_t v) {
    uint8_t b = address >> 16;
    uint16_t a = address;
    if (b == 0x7E || b == 0x7F) { wram[address & 0x1FFFF] = v; return; }
    if ((b & 0x40) || a >= 0x8000) return;
    if (a < 0x2000) { wram[a] = v; return; }
    if (a >= 0x6000) { if (b & 0x20) sram[a & 0x1FFF] = v; return; }
    if (a >= 0x2100 && a < 0x2200) { b_bus_write(a, v); return; }
    if (a >= 0x4300 && a < 0x4380) { set_dma_register(a, v); return; }
    switch (a) {
    case 0x4016:
        io.strobe = v & 1;
        if (io.strobe) io.shifted[0] = io.shifted[1] = 0;
        break;
    case 0x4200:
        if ((v & 0x80) && !(io.nmitimen & 0x80) && io.nmi_flag) io.nmi_pending = 1;
        io.nmitimen = v;
        if (!(v & 0x30)) io.irq_flag = 0;
        look();
        set_timer();
        break;
    case 0x4201: io.wrio = v; break;
    case 0x4202: io.factor = v; break;
    case 0x4203: io.product = io.factor * v; io.quotient = v; break;
    case 0x4204: io.dividend = (io.dividend & 0xFF00) | v; break;
    case 0x4205: io.dividend = (io.dividend & 0xFF) | v << 8; break;
    case 0x4206:
        io.quotient = v ? io.dividend / v : 0xFFFF;
        io.product = v ? io.dividend % v : io.dividend;
        break;
    case 0x4207: io.h_time = (io.h_time & 0x100) | v; set_timer(); break;
    case 0x4208: io.h_time = (io.h_time & 0xFF) | (v & 1) << 8; set_timer(); break;
    case 0x4209: io.v_time = (io.v_time & 0x100) | v; set_timer(); break;
    case 0x420A: io.v_time = (io.v_time & 0xFF) | (v & 1) << 8; set_timer(); break;
    case 0x420B: run_dma(v); break;
    case 0x420C: io.hdma_on = v; break;
    case 0x420D: io.fast_rom = v & 1; break;
    }
}

/* ---- time ---- */
static void hdma_begin(void);
static void hdma_line(void);

/* On the console the old picture stays when the game has not finished a new one in time. Here the
 * end of the picture waits for it instead, while the processor goes on and all else stands still.
 * When even that does not help, it is loading, and gets no more time until it has a picture again. */
#define MOST_HELD (2 * LINES)
int steady;
static uint64_t waited_at;               /* when the game last looked whether the next picture has begun */
void hook_waiting(void) { waited_at = clk; }

/* 1 = everything is done, the game waits for the next picture; 2 = nobody asks for one */
int picture_state(void) { return !(io.nmitimen & 0x80) ? 2 : clk - waited_at < LINE_CLOCKS; }

static int hold(void) {
    if (!steady) return 0;
    if (picture_state() == 1) held.loading = 0;
    if (picture_state() || held.loading || (wram[0x0D] & 0x80)) return 0;   /* or dark */
    if (held.lines == MOST_HELD) { held.loading = 1; return 0; }
    return 1;
}

static void events(void) {
    if (suspended) trial_failed();          /* it takes too long, or waits */
    while (clk >= event_at) {
        if (io.irq_at <= event_at) {
            io.irq_flag = attention = 1;
            io.irq_at = NEVER;
        } else if (!io.in_hblank) {
            io.in_hblank = 1;
            if (io.line >= 1 && io.line <= PIC_H && !held.lines) ppu_draw_line(io.line - 1);
            if (io.line <= PIC_H && !held.lines) hdma_line();
            clk += 40;                          /* the memory is refreshed */
        } else {
            io.in_hblank = 0;
            io.line_start += LINE_CLOCKS;
            if (io.line == VBLANK_LINE - 1 && hold()) {
                held.lines++;
                held.recent = 3;
                held.clocks += LINE_CLOCKS;
                find_event();
                continue;
            }
            held.lines = 0;
            if (++io.line == LINES) {
                io.line = 0;
                io.nmi_flag = 0;
                hdma_begin();
            }
            if (io.line == VBLANK_LINE) {
                ppu_vblank();
                apu_catchup(clk - held.clocks);
                if (held.recent) held.recent--;
                frame_complete();               /* and new buttons */
                io.nmi_flag = 1;
                if (io.nmitimen & 0x80) io.nmi_pending = attention = 1;
                if (io.nmitimen & 1) {
                    io.pads[0] = pad_state[0];
                    io.pads[1] = pad_state[1];
                    io.pads_ready = io.line_start + 4224;
                    io.shifted[0] = io.shifted[1] = 16;
                }
            }
            uint64_t now = clk;
            clk = io.line_start;                /* (it may be a little later already) */
            set_timer();
            clk = now;
        }
        find_event();
    }
}
static inline void tick(int n) {
    clk += n;
    if (clk >= event_at) events();
}

static inline int speed(uint32_t address) {
    uint16_t a = address;
    if (address & 0x400000) return address >= 0xC00000 && io.fast_rom ? 6 : 8;
    if (a >= 0x8000) return (address & 0x800000) && io.fast_rom ? 6 : 8;
    if (a < 0x2000 || a >= 0x6000) return 8;
    return a >= 0x4000 && a < 0x4200 ? 12 : 6;
}

/* ---- DMA ---- */

static const uint8_t dma_ports[8][4] = {{0, 0, 0, 0}, {0, 1, 0, 1}, {0, 0, 0, 0}, {0, 0, 1, 1}, {0, 1, 2, 3}, {0, 1, 0, 1}, {0, 0, 0, 0}, {0, 0, 1, 1}};
static const uint8_t dma_units[8] = {1, 2, 2, 4, 4, 4, 2, 4};

static void run_dma(uint8_t channels) {
    if (!channels) return;
    tick(16);
    for (int c = 0; c < 8; c++) {
        if (!(channels >> c & 1)) continue;
        dma_t *d = &dma[c];
        int step = d->mode & 8 ? 0 : d->mode & 0x10 ? -1 : 1, n = 0;
        tick(8);
        do {
            uint32_t a = (uint32_t)d->bank << 16 | d->address;
            uint8_t port = d->port + dma_ports[d->mode & 7][n++ & 3];
            tick(8);
            if (d->mode & 0x80) mem_write(a, b_bus_read(port));
            else b_bus_write(port, mem_read(a));
            d->address += step;
        } while (--d->count);
    }
}

static uint8_t hdma_byte(dma_t *d) { clk += 8; return mem_read((uint32_t)d->bank << 16 | d->table++); }

static void hdma_entry(dma_t *d) {
    d->lines = hdma_byte(d);
    if (!d->lines) d->active = 0;
    if (d->mode & 0x40) { d->count = hdma_byte(d); d->count |= hdma_byte(d) << 8; }
    d->transfers = 1;
}

static void hdma_begin(void) {
    for (int c = 0; c < 8; c++) {
        dma_t *d = &dma[c];
        d->active = io.hdma_on >> c & 1;
        if (!d->active) continue;
        d->table = d->address;
        hdma_entry(d);
    }
}

static void hdma_line(void) {
    if (!io.hdma_on) return;
    clk += 18;
    for (int c = 0; c < 8; c++) {
        dma_t *d = &dma[c];
        if (!(io.hdma_on >> c & 1) || !d->active) continue;
        clk += 8;
        if (d->transfers)
            for (int i = 0; i < dma_units[d->mode & 7]; i++) {
                uint32_t a = d->mode & 0x40 ? (uint32_t)d->bank_2 << 16 | d->count++ : (uint32_t)d->bank << 16 | d->table++;
                uint8_t port = d->port + dma_ports[d->mode & 7][i];
                clk += 8;
                if (d->mode & 0x80) mem_write(a, b_bus_read(port));
                else b_bus_write(port, mem_read(a));
            }
        d->lines--;
        d->transfers = d->lines >> 7;
        if (!(d->lines & 0x7F)) hdma_entry(d);
    }
}

/* ---- processor ---- */
static inline uint8_t timed_read(uint32_t a) { tick(speed(a)); return io.bus = mem_read(a); }
static inline void timed_write(uint32_t a, uint8_t v) { tick(speed(a)); io.bus = v; mem_write(a, v); }
#define R cpu
#define RD(a) timed_read(a)
#define WR(a, v) timed_write(a, v)
#define IDLE() tick(6)
#define OP                              /* the recompiled code uses them, too */
#include "cpu65816.inc"

/* the last instructions, for crash reports */
static struct { uint32_t pc; uint16_t a, x, y, s; } trail[64];
static uint8_t trail_at;

void fatal(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    fprintf(stderr, "fatal: ");
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fprintf(stderr, "\n  frame %ld line %d\n", frame_no, scan_line());
    fprintf(stderr, "  %02X:%04X A=%04X X=%04X Y=%04X S=%04X D=%04X DB=%02X P=%02X\n", cpu.pb, cpu.pc, cpu.a, cpu.x, cpu.y, cpu.s, cpu.d, cpu.db, get_p());
    if (verbose)
        for (int i = 0; i < 64; i++) {
            int k = (trail_at + i) & 63;
            fprintf(stderr, "%s%06X A%04X X%04X Y%04X S%04X", i % 4 ? "  " : "\n  ", trail[k].pc, trail[k].a, trail[k].x, trail[k].y, trail[k].s);
        }
    fputc('\n', stderr);
    runtime_shutdown();
    va_start(ap, fmt);
    show_fatal(fmt, ap);
    va_end(ap);
    exit(1);
}

static inline void remember(uint32_t pc) {
    trail[trail_at].pc = pc;
    trail[trail_at].a = R.a; trail[trail_at].x = R.x; trail[trail_at].y = R.y; trail[trail_at].s = R.s;
    trail_at = (trail_at + 1) & 63;
}

/* as if an interrupt had its handler there; without its time */
void interrupt_to(uint32_t handler) {
    interrupt(0);
    R.pb = handler >> 16;
    R.pc = handler;
}

static void begin_nmi(void) { interrupt(rd16_0(R.e ? 0xFFFA : 0xFFEA)); }
static void begin_irq(void) { interrupt(rd16_0(R.e ? 0xFFFE : 0xFFEE)); }

/* Before an instruction, if `attention` says so: the end of a frame, interrupts. pc: that instruction */
void between(uint32_t pc) {
    R.pb = pc >> 16;
    R.pc = pc;
    if (boundary_pending) { boundary_pending = 0; look(); frame_boundary(); }
    if (io.nmi_pending) { io.nmi_pending = 0; look(); native_interrupt(pc, begin_nmi); }
    else if (io.irq_flag && !R.fi) native_interrupt(pc, begin_irq);
}

void cpu_step(void) {
    if (R.stopped) fatal("the processor stopped");
    if (R.waiting) {                            /* behind WAI, until an interrupt comes, even one that is not taken */
        while (!io.nmi_pending && !io.irq_flag) tick((int)(event_at - clk));
        R.waiting = 0;
        return;
    }
    uint32_t pc = (uint32_t)R.pb << 16 | R.pc;
    if (!mem_peek(pc)) fatal("the game ran into something that is not code");       /* BRK: it has none */
    remember(pc);
    if (cpu_trace) fprintf(cpu_trace, "%ld %llu %06X A%04X X%04X Y%04X S%04X M%dX%d\n", frame_no, (unsigned long long)clk, pc, R.a, R.x, R.y, R.s, R.fm, R.fx);
    step();
}

/* Begins a recompiled instruction: fetches its bytes. Leaves R.pc behind it. */
void insn(uint32_t pc, int size) {
    if (attention) between(pc);
    remember(pc);
    recompiled++;
    R.pb = pc >> 16;
    R.pc = pc + size;
    int each = speed(pc);
    if (clk + size * each < event_at) clk += size * each;
    else for (int i = 0; i < size; i++) tick(each);
    io.bus = rom[rom_offset(pc + size - 1)];
}

void cpu_reset(void) {
    memset(&io, 0, sizeof io);
    memset(&held, 0, sizeof held);
    memset(dma, 0xFF, sizeof dma);
    for (int c = 0; c < 8; c++) dma[c].active = dma[c].transfers = 0;
    memset(wram, 0, sizeof wram);
    memset(&R, 0, sizeof R);
    clk = 0;
    io.irq_at = NEVER;
    io.wrio = 0xFF;
    find_event();
    R.e = R.fi = R.fm = R.fx = 1;
    R.s = 0x1FF;
    R.pc = rom[0xFFFC] | rom[0xFFFD] << 8;
}

/* for trial runs, see decomp.c */
#define TRIAL_CLOCKS (20 * LINES * LINE_CLOCKS)
size_t cpu_trial_state(uint8_t *buf, int save) { return cpu_state(buf, save); }
void cpu_trial_begin(void) {
    attention = 0;
    event_at = clk + TRIAL_CLOCKS;
}

size_t cpu_state(uint8_t *buf, int save) {
    size_t o = 0;
    STATE_FIELD(buf, o, save, cpu);
    STATE_FIELD(buf, o, save, wram);
    STATE_FIELD(buf, o, save, sram);
    STATE_FIELD(buf, o, save, clk);
    STATE_FIELD(buf, o, save, io);
    STATE_FIELD(buf, o, save, dma);
    STATE_FIELD(buf, o, save, held);
    STATE_FIELD(buf, o, save, apu_unread);
    if (buf && !save) { find_event(); look(); }
    return o;
}
