; loader.asm - DISC.BIN : charge les banques et le jeu, puis le lance (RASM)
; DATA.BIN passe par la banque 6 car sa place finale (#9000) recouvre, a la fin,
; des variables du systeme.
KL_INIT_BACK    equ #BCCE
CAS_IN_OPEN     equ #BC77
CAS_IN_DIRECT   equ #BC83
CAS_IN_CLOSE    equ #BC7A
SCR_SET_MODE    equ #BC0E
SCR_SET_INK     equ #BC32
SCR_SET_BORDER  equ #BC38
TAMPON          equ #8800       ; 2 Ko pour CAS IN

        org #8000
        run start

start
        ; tout noir pendant le chargement
        xor a
        call SCR_SET_MODE
        ld bc,0
        call SCR_SET_BORDER
        ld a,15
.encres push af
        ld bc,0
        call SCR_SET_INK
        pop af
        dec a
        jp p,.encres

        ; RUN" a deconnecte AMSDOS : le reinitialiser
        ld hl,(#BE7D) : ld a,(hl) : push af
        ld c,7 : ld de,#0040 : ld hl,#ABFF
        call KL_INIT_BACK
        pop af : ld hl,(#BE7D) : ld (hl),a

        ld a,#C4 : ld hl,nom_b4 : ld de,#4000 : call charger
        ld a,#C5 : ld hl,nom_b5 : ld de,#4000 : call charger
        ld a,#C6 : ld hl,nom_b6 : ld de,#4000 : call charger
        ld a,#C7 : ld hl,nom_data : ld de,#4000 : call charger
        ld a,#C0 : ld hl,nom_code : ld de,#0200 : call charger

        ; moteur arrete, puis plus de firmware
        di
        ld bc,#FA7E : xor a : out (c),a
        ld sp,#8800
        ld bc,#7F8C : out (c),c
        ld bc,#7FC7 : out (c),c
        ld hl,#4000 : ld de,#9000 : ld bc,DATA_SIZE : ldir
        ld bc,#7FC0 : out (c),c
        jp #0200

; A = configuration memoire, HL = nom (12 caracteres), DE = destination
charger
        ld b,#7F : out (c),a
        push de
        ld b,12
        ld de,TAMPON
        call CAS_IN_OPEN
        pop hl
        jr nc,echec
        call CAS_IN_DIRECT
        jr nc,echec
        call CAS_IN_CLOSE
        ld bc,#7FC0 : out (c),c
        ret
echec   ld bc,#7FC0 : out (c),c
        ld bc,#0606 : call SCR_SET_BORDER   ; bord rouge : erreur disque
        jr $

nom_b4   defb 'BANK4   .BIN'
nom_b5   defb 'BANK5   .BIN'
nom_b6   defb 'BANK6   .BIN'
nom_data defb 'DATA    .BIN'
nom_code defb 'CODE    .BIN'
fin
        assert fin<=TAMPON
