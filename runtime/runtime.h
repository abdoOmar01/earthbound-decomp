/* Internal interfaces between runtime modules. */
#ifndef RUNTIME_H
#define RUNTIME_H

#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>
#include <setjmp.h>
#include <string.h>
#include "snes.h"

/* save states: each module serializes its state into buf (save=1) or
 * restores it from buf (save=0); buf==NULL just returns the size. */
#define STATE_FIELD(buf, off, save, var) do {                         \
    if (buf) { if (save) memcpy((buf) + (off), &(var), sizeof(var));  \
               else memcpy(&(var), (buf) + (off), sizeof(var)); }      \
    (off) += sizeof(var); } while (0)
size_t ppu_state(uint8_t *buf, int save);
size_t apu_state(uint8_t *buf, int save);
size_t cpu_state(uint8_t *buf, int save);
size_t io_state(uint8_t *buf, int save);

/* cpu.c */
extern jmp_buf top_jmp;                 /* begin again at the registers: a save state was loaded */
extern int attention;                   /* something has to be done before the next instruction, see between() */
void between(uint32_t pc);
void interrupt_to(uint32_t handler);
void cpu_reset(void);
void cpu_step(void);
uint64_t cpu_time(void);
extern FILE *cpu_trace;                 /* every instruction goes there (interpreter only) */
int scan_line(void);
int scan_dot(void);
int picture_state(void);                /* 0 = late */
extern int steady;                      /* the end of a picture waits when the game is late */

/* native.c */
extern int opt_interp;                  /* never use recompiled code */
extern uint64_t interpreted, recompiled;        /* instructions */
void native_init(void);
void native_run(void) __attribute__((noreturn));
void native_interrupt(uint32_t pc, void (*begin)(void));
void coverage_init(void);
int coverage_write(const char *path);
void misses_init(void);
int misses_write(const char *path);

/* ppu.c */
#define PIC_W 256
#define PIC_H 224
extern uint32_t framebuffer[PIC_W * PIC_H];
void ppu_reset(void);
void ppu_draw_line(int row);
extern int all_sprites;                 /* no limit on a line */
extern int counting_sprites, most_sprites, most_tiles;     /* for --stats */
void ppu_vblank(void);
uint8_t ppu_read(uint16_t a);
void ppu_write(uint16_t a, uint8_t v);

/* sound.c */
#define APU_RATE 48000
extern int apu_silent;
extern double apu_stretch;              /* samples made per sample due; keeps sound and picture in step */
void apu_reset(void);
void apu_catchup(uint64_t to);
uint8_t apu_read(int port);
void apu_write(int port, uint8_t v);
void apu_let_read(int port, uint64_t now);
extern uint8_t apu_unread[4];
int apu_take_samples(int16_t *out, int max);        /* stereo pairs */

/* fixes.c */
extern int fixes, fix_defense;

/* testing.c */
int testing_add(const char *spec);

/* state.c */
size_t state_size(void);
void state_capture(uint8_t *buf);
void state_restore(const uint8_t *buf) __attribute__((noreturn));
int state_save_file(const char *path);
uint8_t *state_load_file(const char *path);

/* main.c */
extern long frame_no;
/* bit 0-11: B Y Select Start Up Down Left Right A X L R, as the controller sends them */
extern uint16_t pad_state[2];
void frame_complete(void);              /* at the beginning of the vertical blank */
void frame_boundary(void);              /* before the next instruction: states can be saved and loaded */
extern int boundary_pending;
void runtime_shutdown(void);
void show_fatal(const char *fmt, va_list ap);       /* a message box, for players without a console */

#endif
