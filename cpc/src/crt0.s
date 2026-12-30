; crt0.s - demarrage et interruption (charge en 0x0200, sans firmware)
	.module crt0
	.globl _main
	.globl _tick
	.globl _vid_init

	.area _HEADER (ABS)
	.org 0x0200
	di
	ld	sp,#0xC000
	ld	bc,#0x7FC0		; configuration memoire normale
	out	(c),c
	im	1
	ld	hl,#0xB280		; variables a zero
	ld	de,#0xB281
	ld	bc,#0x0C7F		; jusqu'a 0xBEFF
	ld	(hl),#0
	ldir
	ld	a,#0xC3			; jp irq en 0x0038
	ld	(0x0038),a
	ld	hl,#irq
	ld	(0x0039),hl
	call	gsinit
	call	_vid_init
	ei
	call	_main
1$:	jr	1$

	; ordre des zones pour l'editeur de liens
	.area _HOME
	.area _CODE
	.area _GSINIT
	.area _GSFINAL
	.area _DATA
	.area _BSS

	.area _CODE
; 300 interruptions par seconde : une sur cinq fait le travail de la NMI
; ColecoVision (60 Hz), la musique et les delais gardent donc leur vitesse.
irq:
	push	af
	push	hl
	ld	hl,#irqcnt
	inc	(hl)
	ld	a,(hl)
	cp	#5
	jr	c,irq_fin
	ld	(hl),#0
	push	bc
	push	de
	push	ix
	push	iy
	call	_tick
	pop	iy
	pop	ix
	pop	de
	pop	bc
irq_fin:
	pop	hl
	pop	af
	ei
	ret

	.area _DATA
irqcnt:	.ds 1

	.area _GSINIT
gsinit:
	.area _GSFINAL
	ret
