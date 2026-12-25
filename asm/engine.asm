; engine.asm: text engine patches for English (docs/re/engine.md). Assembled by tools/engine.py with armips:
;   -equ CAVE_CODE / CAVE_END (free space in the font's rare kanji bitmaps), INPUT, OUTPUT come from there.
; Symbols CharWidth (256 bytes, half pixels) and LongText (pointer table for #T[n]) are filled in by engine.py.
.ps2
.open INPUT, OUTPUT, 0x100000 - 0x80

strncmp         equ 0x129fe0
atoi            equ 0x124be8
; MkFontPrint's variables, relative to gp
textPtr         equ -0x7014     ; next byte of the string
scale           equ -0x7018     ; float
penX            equ -0x7030     ; s16
bufPtr          equ -0x703c     ; next byte of the run being drawn

; --- initMedia: it aligned its IOP command buffer down past its own stack frame and wrote it uncached, so the calls it
; makes overwrite it unless the data cache is emulated. PCSX2 hides this with a patch tied to the original executable's
; CRC (938DF440); any edited executable loses it and hangs on a black screen. Use a static buffer instead.
.org 0x131a60
        lui     a0, hi(MediaBuffer)
        addiu   a0, a0, lo(MediaBuffer)
        sw      v1, -0x74d4(gp)         ; unchanged
        nop
        nop

; --- MkFontPrint: advance by the character's own width instead of 12.5 px
.org 0x1e6838
        j       AdvanceSingle
        nop

; --- MkFontPrint: #T[n] continues with the long text n, then returns to the rest of the string
.org 0x1e5dd8
        j       TextStart
        sw      s4, textPtr(gp)
.org 0x1e5f38
        j       CodeT
        nop
.org 0x1e6890
        j       RunEnd
        nop

; --- EtTxtDestSizeGet (auto-sized windows): same widths
.org 0x16d888
        j       MeasureSingle
        nop

; --- STCM2_maintxt_print: a dialogue line may be up to 95 bytes (was 45)
.org 0x219a28
        slti    at, v0, 0x60

; --- strlen used as a width, for centring and plate sizes: count drawn width in half-width cells instead
.org 0x1624f4 :: jal DisplayLength      ; AD_AdvSpeakerChange (name plate)
.org 0x1624fc :: jal DisplayLength
.org 0x162520 :: jal DisplayLength
.org 0x1621c8 :: jal DisplayLength      ; AD_InformationWinMake
.org 0x1a1cb0 :: jal DisplayLength      ; MapPointSelectWinMake
.org 0x1a3458 :: jal DisplayLength      ; MapMenuProc (place name plate)
.org 0x1a41e8 :: jal DisplayLength      ; MapMoveProc
.org 0x1a49b8 :: jal DisplayLength      ; MapSelectProc
.org 0x1a3748 :: jal DisplayLength      ; MapMenuTextSet
.org 0x1a375c :: jal DisplayLength
.org 0x1a3780 :: jal DisplayLength
.org 0x1a9d18 :: jal DisplayLength      ; AD_AdvSelectStart
.org 0x1a9d2c :: jal DisplayLength
.org 0x20fa74 :: jal DisplayLength      ; mcsDrawFrameTitleWindow

.org CAVE_CODE
.area CAVE_END - CAVE_CODE

AdvanceSingle:
        lw      a0, bufPtr(gp)
        lui     a1, hi(CharWidth)
        lbu     v0, 0(a0)
        addiu   a0, a0, 1
        addiu   a1, a1, lo(CharWidth)
        sw      a0, bufPtr(gp)
        addu    a1, a1, v0
        lbu     v0, 0(a1)
        lwc1    f0, scale(gp)
        mtc1    v0, f1
        lui     v0, 0x3f00              ; 0.5: the table is in half pixels, and it rounds the result
        nop
        cvt.s.w f1, f1
        mtc1    v0, f2
        nop
        mul.s   f0, f1, f0
        mul.s   f0, f0, f2
        add.s   f0, f0, f2
        cvt.w.s f0, f0
        mfc1    v0, f0
        lh      v1, penX(gp)
        addu    v0, v1, v0
        j       0x1e6870
        sh      v0, penX(gp)

TextStart:
        lui     at, hi(TextReturn)
        sw      zero, lo(TextReturn)(at)
        lw      v1, textPtr(gp)
        j       0x1e5de4
        lbu     v0, 0(v1)

CodeT:                                  ; a0 = text after '#'
        lbu     v0, 0(a0)
        addiu   v1, zero, 0x54          ; 'T'
        bne     v0, v1, @@other
        lbu     v0, 1(a0)
        addiu   v1, zero, 0x5b          ; '['
        bne     v0, v1, @@other
        nop
        jal     atoi
        addiu   a0, a0, 2
        lw      a0, textPtr(gp)
@@skip:
        lbu     v1, 0(a0)
        addiu   t0, zero, 0x5d          ; ']'
        bne     v1, t0, @@skip
        addiu   a0, a0, 1
        lui     at, hi(TextReturn)
        sw      a0, lo(TextReturn)(at)
        sll     v0, v0, 2
        lui     at, hi(LongText)
        addu    at, at, v0
        lw      v0, lo(LongText)(at)
        j       0x1e5e98
        sw      v0, textPtr(gp)
@@other:
        lui     a1, 0x33                ; the replaced instructions
        j       0x1e5f40
        addiu   a1, a1, 0x2158

RunEnd:
        lw      v0, textPtr(gp)
        lbu     v0, 0(v0)
        bnez    v0, @@more
        lui     at, hi(TextReturn)
        lw      v0, lo(TextReturn)(at)
        beqz    v0, @@done
        sw      zero, lo(TextReturn)(at)
        sw      v0, textPtr(gp)
@@more:
        j       0x1e5e98
        nop
@@done:
        j       0x1e68a0
        move    v0, zero

MeasureSingle:                          ; s0 = the character; leaves its unscaled width in f0
        lbu     v0, 0(s0)
        lui     at, hi(CharWidth)
        addu    at, at, v0
        lbu     v0, lo(CharWidth)(at)
        mtc1    v0, f0
        lui     v0, 0x3f00
        nop
        cvt.s.w f0, f0
        mtc1    v0, f1
        nop
        j       0x16d890
        mul.s   f0, f0, f1

DisplayLength:                          ; a0 = string; v0 = its widest line in 12.5 px cells, rounded up
        move    v0, zero                ; widest line, half pixels
        move    v1, zero                ; this line
        lui     t1, hi(CharWidth)
        addiu   t1, t1, lo(CharWidth)
@@next:
        lbu     t0, 0(a0)
        beqz    t0, @@end
        addiu   a0, a0, 1
        addiu   t2, zero, 0x23          ; '#'
        beq     t0, t2, @@code
        sltiu   t2, t0, 0x81
        bnez    t2, @@single
        sltiu   t2, t0, 0xa0
        bnez    t2, @@double
        sltiu   t2, t0, 0xe0
        beqz    t2, @@double
        nop
@@single:
        addu    t2, t1, t0
        lbu     t2, 0(t2)
        b       @@next
        addu    v1, v1, t2
@@double:
        addiu   a0, a0, 1
        b       @@next
        addiu   v1, v1, 50
@@code:
        lbu     t0, 0(a0)
        addiu   t2, zero, 0x6e          ; '#n'
        bne     t0, t2, @@bracket
        nop
        addiu   a0, a0, 1
        slt     t2, v0, v1
        movn    v0, v1, t2
        b       @@next
        move    v1, zero
@@bracket:
        lbu     t0, 0(a0)
        beqz    t0, @@end
        addiu   t2, zero, 0x5d
        bne     t0, t2, @@bracket
        addiu   a0, a0, 1
        b       @@next
        nop
@@end:
        slt     t2, v0, v1
        movn    v0, v1, t2
        addiu   v0, v0, 24
        addiu   t2, zero, 25
        divu    zero, v0, t2
        mflo    v0
        jr      ra
        nop

        .align 64
MediaBuffer:                            ; only ever accessed uncached: alone in its cache line
        .fill   64, 0
TextReturn:
        .word   0
CharWidth:
        .fill   256, 0
LongText:
        .fill   LONG_TEXTS * 4, 0
CaveFree:                               ; engine.py puts moved strings from here to CAVE_END
.endarea

.close
