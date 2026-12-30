/* sys.c - texte, temporisation, entrees, son, hasard */
#include "cpc.h"
#include "assets.h"

extern void vid_wait(void);
extern void vid_tiles(void);
extern void vid_block(byte x, byte y, byte type);
extern void vid_flip(void);
extern void vid_invalidate(void);
extern void bank_copy(byte config, unsigned src, unsigned dst, unsigned len);
extern void psg_write(byte reg, byte val);
extern void kbd_scan(void);
extern byte keymap[10];

volatile byte joypad_1;
volatile byte keypad_1;
volatile unsigned ticks;            /* 60 par seconde */
byte dirty;
byte spr_on, spr_x, spr_y;
byte *spr_piece;                    /* 25 octets ranges [x][y] */

/* ------------------------------------------------------------- affichage */

/* banque 4 : jeux 0 a 3 ; banque 5 : jeux 4 et 5 puis les 6 decors */
void load_set(byte set)
{
	/* pas de "set - 4" : SDCC 3.0 le calcule faux une fois elargi a 16 bits */
	byte page = set & 3;
	bank_copy(set < 4 ? 0xC4 : 0xC5, 0x4000 + ((unsigned)page << 12), 0x8000, 4096);
	vid_invalidate();
	vid_palette(palettes[set]);
	dirty = 1;
}

void load_map(byte set)
{
	bank_copy(0xC5, 0x6000 + set * 768, (unsigned)scr, 768);
	dirty = 1;
}

/* noir jusqu'au prochain load_set */
void screen_off(void)
{
	spr_on = 0;
	vid_black();
}

/* dessine l'ecran cache (cases changees puis piece) et le montre */
void present(void)
{
	byte x, y, c, sx, sy;
	byte *p;

	dirty = 0;
	vid_tiles();
	if (spr_on) {
		/* copies locales : SDCC 3.0 se trompe en additionnant des globales */
		p = spr_piece;
		sx = spr_x;
		sy = spr_y;
		for (x = 0; x < 5; x++)
			for (y = 0; y < 5; y++) {
				c = *p++;
				if (c) vid_block(sx + x * 4, sy + y * 8, c == 2);
			}
	}
	vid_flip();
}

/* fin d'un tour de boucle : une image */
void frame_end(void)
{
	if (dirty) present();
	else vid_wait();
}

void put_char(byte x, byte y, byte c)
{
	scr[(unsigned)y * 32 + x] = c;
	dirty = 1;
}

void print_at(byte x, byte y, const char *s)
{
	byte *p = scr + (unsigned)y * 32 + x;
	while (*s) *p++ = *s++;
	dirty = 1;
}

void center_string(byte y, const char *s)
{
	byte n = 0;
	while (s[n]) n++;
	print_at((32 - n) >> 1, y, s);
}

/* 5 chiffres avec les zeros, comme str() de la ColecoVision */
static char digits[6];
static const unsigned powers[5] = {10000, 1000, 100, 10, 1};

char *str(unsigned value)
{
	byte i, d;
	for (i = 0; i < 5; i++) {
		d = '0';
		while (value >= powers[i]) { value -= powers[i]; d++; }
		digits[i] = d;
	}
	digits[5] = 0;
	return digits;
}

void cls(void)
{
	unsigned i;
	for (i = 0; i < 768; i++) scr[i] = 32;
	spr_on = 0;
	dirty = 1;
}

/* n soixantiemes de seconde */
void delay(unsigned n)
{
	unsigned start = ticks;
	while ((ticks - start) < n) ;
}

/* attend un appui sur un feu (apres relachement) */
void pause(void)
{
	while (joypad_1 & (FIRE1 | FIRE2)) ;
	delay(2);
	while (!(joypad_1 & (FIRE1 | FIRE2))) ;
}

/* ------------------------------------------------------------- hasard */

static unsigned seed;

byte rnd_byte(byte a, byte b)
{
	/* le moment ou le joueur appuie melange la suite */
	seed += ticks;
	if (seed == 0) seed = 0xACE1;
	seed ^= seed << 7;
	seed ^= seed >> 9;
	seed ^= seed << 8;
	return a + (byte)(seed % (unsigned)(b - a + 1));
}

/* ------------------------------------------------------------- entrees */

#ifdef AUTOTEST
/* joueur automatique pour les essais dans l'emulateur (build.py --autotest) */
static const byte bot[] = {
	2,LEFT, 2,0, 2,LEFT, 2,0, 2,LEFT, 30,0, 60,DOWN, 20,0,
	2,RIGHT, 2,0, 2,RIGHT, 2,0, 2,RIGHT, 2,0, 30,0, 60,DOWN, 20,0,
	2,FIRE1, 8,0, 2,LEFT, 30,0, 60,DOWN, 20,0,
	2,RIGHT, 30,0, 60,DOWN, 20,0,
	2,FIRE1, 8,0, 2,RIGHT, 2,0, 2,RIGHT, 2,0, 2,RIGHT, 2,0, 2,RIGHT, 30,0, 60,DOWN, 20,0,
	2,LEFT, 2,0, 2,LEFT, 30,0, 60,DOWN, 20,0,
	0,0
};

static byte bot_input(void)
{
	static byte i, left, bits;
	if (ticks < 120) return 0;
	if (ticks < 130) return FIRE1;      /* titre */
	if (ticks < 400) return 0;
	if (ticks < 410) return FIRE1;      /* fin de l'animation du titre */
	if (ticks < 600) return 0;
	if (ticks < 610) return FIRE1;      /* START */
	if (ticks < 660) return 0;
	if (!left) {
		if (!bot[i]) i = 0;
		left = bot[i];
		bits = bot[i + 1];
		i += 2;
	}
	left--;
	return bits;
}
#endif

static void read_input(void)
{
	byte j = 0, k;

	kbd_scan();
	k = ~keymap[0];             /* fleches */
	if (k & 0x01) j |= UP;
	if (k & 0x02) j |= RIGHT;
	if (k & 0x04) j |= DOWN;
	k = ~keymap[1];
	if (k & 0x01) j |= LEFT;
	if (k & 0x02) j |= FIRE2;   /* Copy */
	if (~keymap[2] & 0x04) j |= FIRE1;  /* Return */
	if (~keymap[5] & 0x80) j |= FIRE1;  /* Espace */
	if (~keymap[7] & 0x80) j |= FIRE2;  /* X */
	k = ~keymap[9];             /* joystick */
	if (k & 0x01) j |= UP;
	if (k & 0x02) j |= DOWN;
	if (k & 0x04) j |= LEFT;
	if (k & 0x08) j |= RIGHT;
	if (k & 0x10) j |= FIRE1;
	if (k & 0x20) j |= FIRE2;
#ifdef AUTOTEST
	j |= bot_input();
#endif
	joypad_1 = j;
	/* pause : P ou Esc */
	keypad_1 = ((~keymap[3] & 0x08) || (~keymap[8] & 0x04)) ? KEY_PAUSE : 0;
}

/* ------------------------------------------------------------- son */
/*
 Les sons ColecoVision sont deja deroules image par image par convert.py.
 Comme dans le BIOS, chaque son occupe une zone ; pour une meme voie du SN76489
 la zone la plus haute l'emporte. Voies : 1 -> AY A, 2 -> AY B, 0 (bruit, qui
 sert de basse) -> AY C, 3 (muette, donne la hauteur de la basse).
*/
typedef struct {
	byte id;            /* 0 = libre */
	byte ch;
	byte left;
	byte b0, b1, b2;
	const byte *ptr;
	const byte *start;
} slot_t;

#define SLOTS 6             /* autant que de zones dans convert.py */
#define MUSIC_SLOTS 4       /* zones videes a chaque mesure et par stop_music */
static slot_t slots[SLOTS];
static const byte *music_ptr;
static unsigned music_timer;

static void start_sound(byte n)
{
	const byte *e = (const byte *)(SOUNDTAB_ADDR + (n - 1) * 4);
	slot_t *s = &slots[e[0]];

	if (s->id == n) return;     /* deja en cours */
	s->id = n;
	s->ch = e[1];
	s->start = (const byte *)(e[2] | ((unsigned)e[3] << 8));
	s->ptr = s->start;
	s->left = 0;
}

static void kill_sound(byte n)
{
	slots[*(const byte *)(SOUNDTAB_ADDR + (n - 1) * 4)].id = 0;
}

/* protege une variable que nmi() modifie aussi */
void disableTick(void)
{
	__asm
	di
	__endasm;
}

void enableTick(void)
{
	__asm
	ei
	__endasm;
}

void play_sound(byte n)
{
	__asm
	di
	__endasm;
	start_sound(n);
	__asm
	ei
	__endasm;
}

void stop_sound(byte n)
{
	__asm
	di
	__endasm;
	kill_sound(n);
	__asm
	ei
	__endasm;
}

/* appele interruptions coupees ou sous interruption */
static void kill_music_slots(void)
{
	byte k;
	for (k = 0; k < MUSIC_SLOTS; k++) slots[k].id = 0;
}

void play_music(void)
{
	__asm
	di
	__endasm;
	music_ptr = (const byte *)MUSICSEQ_ADDR;
	music_timer = 0;
	__asm
	ei
	__endasm;
}

void stop_music(void)
{
	__asm
	di
	__endasm;
	music_ptr = 0;
	kill_music_slots();
	__asm
	ei
	__endasm;
}

static void sound_update(void)
{
	static byte i, n, va, vb, vc, mixer, noise_ctrl, noise_on;
	static unsigned pa, pb, pc, bass;
	slot_t *s;
	const byte *p;

	if (music_ptr) {
		if (music_timer == 0) {
			p = music_ptr;
			if (p[0] == 0 && p[1] == 0) p = (const byte *)MUSICSEQ_ADDR;
			music_timer = p[0] | ((unsigned)p[1] << 8);
			/* comme update_music sur ColecoVision : chaque mesure relance
			   ses trois sons depuis le debut, ils restent ainsi en phase */
			kill_music_slots();
			start_sound(p[2]);
			start_sound(p[3]);
			start_sound(p[4]);
			music_ptr = p + 5;
		}
		music_timer--;
	}

	__asm
	ld	bc,#0x7FC6		; les flux sont en banque 6
	out	(c),c
	__endasm;
	va = vb = vc = 0;
	pa = pb = pc = 0;
	bass = 0;
	noise_on = 0;
	noise_ctrl = 0;
	for (i = 0; i < SLOTS; i++) {
		s = &slots[i];
		if (!s->id) continue;
		if (!s->left) {
			p = s->ptr;
			if (!p[0]) {
				if (p[1]) p = s->start;
				else { s->id = 0; continue; }
			}
			s->left = p[0];
			s->b0 = p[1];
			s->b1 = p[2];
			s->b2 = p[3];
			s->ptr = p + 4;
		}
		s->left--;
		n = s->ch;
		if (n == 1) { pa = s->b0 | ((unsigned)s->b1 << 8); va = s->b2; }
		else if (n == 2) { pb = s->b0 | ((unsigned)s->b1 << 8); vb = s->b2; }
		else if (n == 3) bass = s->b0 | ((unsigned)s->b1 << 8);
		else { vc = s->b0; noise_ctrl = s->b1; noise_on = 1; }
	}

	__asm
	ld	a,(_bank_cfg)
	ld	b,#0x7F
	out	(c),a
	__endasm;

	mixer = 0x38;               /* tons A, B, C ; port A en entree (clavier) */
	if (noise_on) {
		i = noise_ctrl & 3;
		if (noise_ctrl & 4) {   /* bruit blanc sur la voie C */
			mixer = 0x1C;
			/* meme frequence de decalage que le SN76489 (clock/512, /1024, /2048) */
			if (i == 3) n = (bass >> 4) > 31 ? 31 : (byte)(bass >> 4);
			else if (i == 0) n = 9;
			else if (i == 1) n = 18;
			else n = 31;
			psg_write(6, n ? n : 1);
		} else {                /* bruit periodique : un son 15 fois plus grave */
			pc = (i == 3) ? bass : (unsigned)134 << i;
		}
	}
	psg_write(0, (byte)pa);
	psg_write(1, (byte)(pa >> 8));
	psg_write(2, (byte)pb);
	psg_write(3, (byte)(pb >> 8));
	psg_write(4, (byte)pc);
	psg_write(5, (byte)(pc >> 8));
	psg_write(7, mixer);
	psg_write(8, va);
	psg_write(9, vb);
	psg_write(10, vc);
}

/* appele 60 fois par seconde sous interruption */
void tick(void)
{
	ticks++;
	read_input();
	nmi();
	sound_update();
}
