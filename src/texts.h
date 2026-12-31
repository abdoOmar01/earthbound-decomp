/* Changed texts, and the Arabic version */
#ifndef TEXTS_H
#define TEXTS_H
#include <stdint.h>
#include "game.h"

typedef struct { uint32_t from, to; } text_move_t;
extern const text_move_t text_moves[];          /* sorted; made by tools/assets.py */
extern const int text_move_count;
extern const uint32_t text_choices[];           /* sorted: where there are words to choose from, see arabic.c */
extern const int text_choice_count;
uint32_t follow(uint32_t at);                   /* text.c: where the script goes on */

#define LETTER_0 0x60
#define FIRST_ARABIC 0xB0               /* tools/editable/arabic.py: LETTERS and SIGNS */
#define ARABIC_LETTERS 40

typedef struct { uint8_t width; uint16_t rows[16]; } arabic_picture_t;
extern const arabic_picture_t arabic_pictures[], arabic_saturn[], arabic_tiny[];
extern const uint8_t arabic_pictures_forms[][4], arabic_saturn_forms[][4], arabic_tiny_forms[][4];       /* alone, last, first, middle; 0 = none */
extern const uint8_t feminine_names[];                                          /* each with a 0 behind it, and one more */

/* arabic.c */
extern int text_begins;
extern uint32_t text_ahead;                     /* what is printed after this letter stands there; 0 = nothing */
uint32_t choose_words(uint32_t at);             /* {who:m/f}, {number:one/two/few/many}: -> where the right words are */
int arabic_width(const uint8_t *c, int n, uint16_t font);
void print_arabic(uint16_t font, uint8_t c);
void print_left_to_right(const uint8_t *c, int n);
int draw_small(uint32_t text, int mirrored, int draw);
int draw_word(const uint8_t *c, int n);           /* a name, at once. -> n */
void draw_sign(uint8_t c);
uint8_t arabic_key(int column, int row);
void arabic_begins(void);                       /* the next letter is joined to nothing */
#endif
