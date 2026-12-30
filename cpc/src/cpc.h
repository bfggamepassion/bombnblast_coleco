/* cpc.h - ce que le jeu utilisait de la ColecoVision, refait pour le CPC */
#ifndef CPC_H
#define CPC_H
#include "coleco.h"

#define UP     0x01
#define RIGHT  0x02
#define DOWN   0x04
#define LEFT   0x08
#define FIRE1  0x40
#define FIRE2  0x80
#define KEY_PAUSE 10

#define SET_TITLE 0
#define SET_1     1
#define SET_2     2
#define SET_3     3
#define SET_4A    4
#define SET_4B    5

extern byte scr[768];               /* ecran logique 32x24 */
extern volatile byte joypad_1;
extern volatile byte keypad_1;
extern volatile unsigned ticks;     /* 60 par seconde */
void disableTick(void);
void enableTick(void);
extern byte dirty;                  /* scr ou la piece ont change */
extern byte spr_on, spr_x, spr_y;   /* piece du joueur, en pixels mode 0 */
extern byte *spr_piece;

void vid_palette(const byte *pal);
void vid_black(void);
void present(void);
void frame_end(void);
extern void put_frame(const void *table, byte x, byte y, byte w, byte h);

void load_set(byte set);            /* tuiles + palette */
void load_map(byte set);            /* decor d'un jeu dans scr */
void screen_off(void);

void put_char(byte x, byte y, byte c);
void print_at(byte x, byte y, const char *s);
void center_string(byte y, const char *s);
char *str(unsigned value);
void cls(void);
void delay(unsigned n);
void pause(void);
byte rnd_byte(byte a, byte b);

void play_sound(byte n);
void stop_sound(byte n);
void play_music(void);
void stop_music(void);

void nmi(void);
#endif
