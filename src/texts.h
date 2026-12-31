/* Changed texts, and the Arabic version */
#ifndef TEXTS_H
#define TEXTS_H
#include <stdint.h>

#ifndef ARABIC
#define ARABIC 0
#endif

typedef struct { uint32_t from, to; } text_move_t;
extern const text_move_t text_moves[];          /* sorted; made by tools/assets.py */
extern const int text_move_count;

#define LETTER_0 0x60

/* arabic.c */
extern uint32_t text_ahead;                     /* what is printed after this letter stands there; 0 = nothing */
uint32_t choose_words(uint32_t at);             /* {who:m/f}, {number:one/two/few/many}: -> where the right words are */
int arabic_width(const uint8_t *c, int n, uint16_t font);
void print_arabic(uint16_t font, uint8_t c);
void print_left_to_right(const uint8_t *c, int n);
void arabic_begins(void);                       /* the next letter is joined to nothing */
#endif
