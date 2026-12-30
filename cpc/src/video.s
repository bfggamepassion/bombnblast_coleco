; video.s - affichage mode 0 en double buffer, PSG, clavier, banques
;
; Ecran de 64 octets x 24 rangees (CRTC R1=32, R6=24). Une case fait 4x8 pixels
; (2 octets x 8 lignes) : la case d'indice i = ligne*32+colonne commence a
; l'octet base + 2*i. Les deux ecrans sont en 0x4000 et 0xC000.
;
; scr[] est l'ecran logique (numeros de tuiles). shown0/shown1 retiennent ce que
; contient chaque ecran : seules les cases differentes sont redessinees.
;
; Convention SDCC 3.0 : parametres sur la pile, l'appelant depile, IX preserve.

	.module video
	.globl _vid_init, _vid_tiles, _vid_block, _vid_flip, _vid_wait
	.globl _vid_palette, _vid_black, _vid_invalidate
	.globl _bank_copy, _psg_write, _kbd_scan, _keymap
	.globl _collide, _put_frame
	.globl _scr, _gameZone, _bank_cfg

TILES    = 0x8000	; jeu de 256 tuiles de 16 octets
SPRITES  = 0x9000	; SPRITES_ADDR de assets.h
ZONEW    = 10
ZONEH    = 22

	.area _CODE

_vid_init:
	ld	bc,#0x7F8C		; mode 0, ROM coupees
	out	(c),c
	ld	a,#0xC0
	ld	(_bank_cfg),a
	call	_vid_black
	ld	hl,#crtc_tab
1$:	ld	a,(hl)
	cp	#0xFF
	jr	z,2$
	ld	b,#0xBC
	out	(c),a
	inc	hl
	ld	a,(hl)
	ld	b,#0xBD
	out	(c),a
	inc	hl
	jr	1$
2$:	ld	hl,#0x4000
	ld	de,#0x4001
	ld	bc,#0x3FFF
	ld	(hl),#0
	ldir
	ld	hl,#0xC000
	ld	de,#0xC001
	ld	bc,#0x3FFF
	ld	(hl),#0
	ldir
	ld	a,#0xC0			; on dessine en 0xC000, 0x4000 est affiche
	ld	(backhi),a
	ld	hl,#shown1
	ld	(shownp),hl
	ret
; largeur 32 mots, 24 rangees, image centree, ecran en 0x4000
crtc_tab:
	.db	1,32, 2,42, 6,24, 7,30, 12,0x10, 13,0, 0xFF

; void vid_tiles(void) : met l'ecran cache a jour d'apres scr[]
_vid_tiles:
	ld	hl,#_scr
	ld	de,(shownp)
	ld	b,#0
	ld	c,#3
vt_loop:
	ld	a,(de)
	cp	(hl)
	jr	nz,vt_dirty
vt_next:
	inc	hl
	inc	de
	djnz	vt_loop
	dec	c
	jr	nz,vt_loop
	ret
vt_dirty:
	ld	a,(hl)
	ld	(de),a
	push	hl
	push	de
	push	bc
	ld	c,a			; numero de tuile
	ld	de,#_scr
	or	a
	sbc	hl,de
	add	hl,hl
	ld	a,(backhi)
	add	a,h
	ld	d,a
	ld	e,l			; de = adresse ecran
	ld	l,c
	ld	h,#0
	add	hl,hl
	add	hl,hl
	add	hl,hl
	add	hl,hl
	ld	bc,#TILES
	add	hl,bc
	ld	b,#8
vt_line:
	ld	a,(hl)
	ld	(de),a
	inc	hl
	inc	e
	ld	a,(hl)
	ld	(de),a
	inc	hl
	dec	e
	ld	a,d
	add	a,#8
	ld	d,a
	djnz	vt_line
	pop	bc
	pop	de
	pop	hl
	jr	vt_next

; void vid_block(char x, char y, char type)
; Dessine une brique (0) ou une bombe (1) au pixel x,y de l'ecran cache.
_vid_block:
	push	ix
	ld	ix,#0
	add	ix,sp
	; source : 40 octets par bloc (16 pairs puis 24 impairs)
	ld	hl,#SPRITES
	ld	a,6 (ix)
	or	a
	jr	z,1$
	ld	hl,#SPRITES+40
1$:	bit	0,4 (ix)
	jr	z,2$
	ld	de,#16
	add	hl,de
2$:	push	hl
	; destination = (y>>3)*64 + x>>1 + (y&7)*0x800 + base
	ld	a,5 (ix)
	and	#0xF8
	ld	l,a
	ld	h,#0
	add	hl,hl
	add	hl,hl
	add	hl,hl
	ld	a,4 (ix)
	srl	a
	add	a,l
	ld	e,a
	ld	a,h
	adc	a,#0
	ld	d,a
	ld	a,5 (ix)
	and	#7
	add	a,a
	add	a,a
	add	a,a
	add	a,d
	ld	d,a
	ld	a,(backhi)
	add	a,d
	ld	d,a
	pop	hl
	ld	b,#8
	bit	0,4 (ix)
	jr	nz,vb_odd
vb_even:
	push	de
	ld	a,(hl)
	ld	(de),a
	inc	hl
	inc	de
	ld	a,(hl)
	ld	(de),a
	inc	hl
	pop	de
	call	vb_down
	djnz	vb_even
	jr	vb_mark
vb_odd:
	push	de
	ld	a,(de)
	and	#0xAA			; garde le pixel de gauche du decor
	or	(hl)
	ld	(de),a
	inc	hl
	inc	de
	ld	a,(hl)
	ld	(de),a
	inc	hl
	inc	de
	ld	a,(de)
	and	#0x55			; garde le pixel de droite du decor
	or	(hl)
	ld	(de),a
	inc	hl
	pop	de
	call	vb_down
	djnz	vb_odd

	; les cases recouvertes devront etre redessinees la prochaine fois
vb_mark:
	ld	a,4 (ix)
	srl	a
	srl	a
	ld	c,a			; premiere colonne
	ld	a,5 (ix)
	rrca
	rrca
	rrca
	and	#0x1F			; premiere rangee
	call	vb_cell
	ld	b,a
	ld	a,4 (ix)
	and	#3
	jr	z,3$			; aligne : une seule colonne
	ld	a,b
	inc	c
	call	vb_cell
	dec	c
3$:	ld	a,5 (ix)
	and	#7
	jr	z,5$
	ld	a,b
	inc	a
	cp	#24
	jr	nc,5$
	call	vb_cell
	ld	b,a
	ld	a,4 (ix)
	and	#3
	jr	z,5$
	ld	a,b
	inc	c
	call	vb_cell
5$:	pop	ix
	ret

; a = rangee, c = colonne : shown = contraire de scr. Preserve a, bc.
vb_cell:
	push	af
	ld	l,a
	ld	h,#0
	add	hl,hl
	add	hl,hl
	add	hl,hl
	add	hl,hl
	add	hl,hl
	ld	e,c
	ld	d,#0
	add	hl,de
	push	hl
	ld	de,#_scr
	add	hl,de
	ld	a,(hl)
	cpl
	pop	hl
	ld	de,(shownp)
	add	hl,de
	ld	(hl),a
	pop	af
	ret

; ligne ecran suivante (ecran de 64 octets de large)
vb_down:
	ld	a,d
	add	a,#8
	ld	d,a
	and	#0x38
	ret	nz
	ld	a,e
	add	a,#0x40
	ld	e,a
	ld	a,d
	adc	a,#0xC0
	ld	d,a
	ret

; void vid_wait(void) : attend le debut du retour de trame
_vid_wait:
	ld	b,#0xF5
1$:	in	a,(c)
	rra
	jr	c,1$
2$:	in	a,(c)
	rra
	jr	nc,2$
	ret

; void vid_flip(void) : montre l'ecran cache au retour de trame
_vid_flip:
	call	_vid_wait
	ld	a,(backhi)
	cp	#0xC0
	ld	a,#0x30
	jr	z,1$
	ld	a,#0x10
1$:	ld	bc,#0xBC0C
	out	(c),c
	ld	b,#0xBD
	out	(c),a
	ld	hl,(palp)
	ld	a,h
	or	l
	jr	z,3$
	ld	de,#0
	ld	(palp),de
	ld	e,#0
	ld	b,#0x7F
2$:	out	(c),e
	ld	a,(hl)
	out	(c),a
	inc	hl
	inc	e
	ld	a,e
	cp	#16
	jr	nz,2$
3$:	ld	a,(backhi)
	xor	#0x80			; 0xC000 <-> 0x4000
	ld	(backhi),a
	cp	#0xC0
	ld	hl,#shown1
	jr	z,4$
	ld	hl,#shown0
4$:	ld	(shownp),hl
	ret

; void vid_palette(const byte *pal) : appliquee au prochain vid_flip
_vid_palette:
	ld	hl,#2
	add	hl,sp
	ld	e,(hl)
	inc	hl
	ld	d,(hl)
	ld	(palp),de
	ret

; void vid_black(void) : tous les pens et le bord en noir, tout de suite
_vid_black:
	ld	b,#0x7F
	xor	a
	ld	e,#0x54
1$:	out	(c),a
	out	(c),e
	inc	a
	cp	#17
	jr	nz,1$
	ld	hl,#0
	ld	(palp),hl
	ret

; void vid_invalidate(void) : tout redessiner (apres un changement de tuiles)
_vid_invalidate:
	ld	hl,#_scr
	ld	de,#shown0
	call	inv768
	ld	hl,#_scr
	ld	de,#shown1
inv768:
	ld	bc,#768
1$:	ld	a,(hl)
	cpl
	ld	(de),a
	inc	de
	cpi
	jp	pe,1$
	ret

; void bank_copy(char config, unsigned src, unsigned dst, unsigned len)
_bank_copy:
	push	ix
	ld	ix,#0
	add	ix,sp
	ld	b,#0x7F
	ld	a,4 (ix)
	ld	(_bank_cfg),a		; l'interruption remet cette configuration
	out	(c),a
	ld	l,5 (ix)
	ld	h,6 (ix)
	ld	e,7 (ix)
	ld	d,8 (ix)
	ld	c,9 (ix)
	ld	b,10 (ix)
	ldir
	ld	a,#0xC0
	ld	(_bank_cfg),a
	ld	bc,#0x7FC0
	out	(c),c
	pop	ix
	ret

; void psg_write(char reg, char val)  (appele sous interruption seulement)
_psg_write:
	ld	hl,#2
	add	hl,sp
	ld	a,(hl)
	inc	hl
	ld	e,(hl)
	ld	b,#0xF4
	out	(c),a
	ld	bc,#0xF6C0
	out	(c),c
	ld	c,#0
	out	(c),c
	ld	b,#0xF4
	out	(c),e
	ld	bc,#0xF680
	out	(c),c
	ld	c,#0
	out	(c),c
	ret

; void kbd_scan(void) : 10 lignes du clavier dans keymap (0 = enfonce)
_kbd_scan:
	ld	hl,#_keymap
	ld	bc,#0xF40E
	out	(c),c
	ld	bc,#0xF6C0
	out	(c),c
	ld	c,#0
	out	(c),c
	ld	bc,#0xF792		; port A en entree
	out	(c),c
	ld	c,#0x40
1$:	ld	b,#0xF6
	out	(c),c
	ld	b,#0xF4
	in	a,(c)
	ld	(hl),a
	inc	hl
	inc	c
	ld	a,c
	cp	#0x4A
	jr	nz,1$
	ld	bc,#0xF782
	out	(c),c
	ld	bc,#0xF600
	out	(c),c
	ret

; void put_frame(const void *table, char x, char y, char w, char h) : vers scr[]
_put_frame:
	push	ix
	ld	ix,#0
	add	ix,sp
	ld	a,7 (ix)		; y
	ld	l,a
	ld	h,#0
	add	hl,hl
	add	hl,hl
	add	hl,hl
	add	hl,hl
	add	hl,hl
	ld	e,6 (ix)		; x
	ld	d,#0
	add	hl,de
	ld	de,#_scr
	add	hl,de
	ex	de,hl			; de = destination
	ld	l,4 (ix)
	ld	h,5 (ix)		; hl = source
	ld	a,9 (ix)		; hauteur
1$:	push	de
	ld	c,8 (ix)
	ld	b,#0
	ldir
	pop	de
	ex	de,hl
	ld	bc,#32
	add	hl,bc
	ex	de,hl
	dec	a
	jr	nz,1$
	ld	a,#1
	ld	(_dirty),a
	pop	ix
	ret
	.globl _dirty

; char collide(byte *piece, char lig, char col)   (repris de smooth.s)
; NOK (1) si un bloc de la piece (rangee [x][y]) sort de la zone de jeu ou tombe
; sur une case non vide de la gameZone.
_collide:
	push	ix
	ld	ix,#0
	add	ix,sp
	ld	l,4 (ix)
	ld	h,5 (ix)
	ld	c,#0
cc_col:
	ld	b,#0
cc_row:
	ld	a,(hl)
	or	a
	jr	z,cc_next
	ld	a,7 (ix)
	add	a,c
	cp	#ZONEW
	jr	nc,cc_hit
	ld	e,a
	ld	a,6 (ix)
	add	a,b
	cp	#ZONEH
	jr	nc,cc_hit
	push	hl
	push	bc
	ld	l,a
	ld	h,#0
	add	hl,hl
	ld	b,h
	ld	c,l
	add	hl,hl
	add	hl,hl
	add	hl,bc
	ld	d,#0
	add	hl,de
	ld	bc,#_gameZone
	add	hl,bc
	ld	a,(hl)
	pop	bc
	pop	hl
	or	a
	jr	nz,cc_hit
cc_next:
	inc	hl
	inc	b
	ld	a,b
	cp	#5
	jr	c,cc_row
	inc	c
	ld	a,c
	cp	#5
	jr	c,cc_col
	ld	l,#0
	pop	ix
	ret
cc_hit:
	ld	l,#1
	pop	ix
	ret

	.area _DATA
_scr:	.ds 768
shown0:	.ds 768
shown1:	.ds 768
backhi:	.ds 1
shownp:	.ds 2
palp:	.ds 2
_keymap: .ds 10
_bank_cfg: .ds 1
