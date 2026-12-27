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
; The same function then picks the name's left offset from its Japanese length (2..10 cells by table, else 0), which put
; most English names off the card's centre. The box is centred 75 px right of offset 0: offset = 75 - drawn width / 2.
.org 0x1a1d30
        jal     DisplayLength
        addiu   a0, sp, 0x40
        multu   t3, t4                  ; width in half pixels * the string's scale in percent
        mflo    v0
        addiu   v1, zero, 30000
        subu    v1, v1, v0
        addiu   v0, zero, 400
        div     zero, v1, v0
        mflo    s1
        b       0x1a1df0
        nop
.org 0x1a3458 :: jal DisplayLength      ; MapMenuProc (place name plate)
.org 0x1a41e8 :: jal DisplayLength      ; MapMoveProc
.org 0x1a49b8 :: jal DisplayLength      ; MapSelectProc
.org 0x1a3748 :: jal DisplayLength      ; MapMenuTextSet
.org 0x1a375c :: jal DisplayLength
.org 0x1a3780 :: jal DisplayLength
.org 0x1a9d18 :: jal DisplayLength      ; AD_AdvSelectStart
.org 0x1a9d2c :: jal DisplayLength

; --- mcsDrawFrameTitleWindow: a save file's title in the middle of its cell, x = 167 - half its width at scale 0.95.
; The game counted 9 px a half character from 162, and gave its fixed texts a place for full-width letters.
.org 0x20fa74 :: jal DisplayLength
.org 0x20fa7c :: srl a1, t3, 2          ; t3 = half pixels at scale 1: x 0.234 is half the drawn width
.org 0x20fa84 :: srl v1, t3, 6
.org 0x20fa88 :: addiu v0, zero, 167
.org 0x20fa8c :: subu v1, a1, v1
.org 0x20faf0 :: addiu a3, zero, 123    ; New File
.org 0x20fb20 :: addiu a3, zero, 117    ; NO DATA
.org 0x20fb54 :: addiu a3, zero, 117
.org 0x20fb88 :: addiu a3, zero, 97     ; Damaged File

; --- AD_CheckWinMake(text, width, height): each caller gives the frame's width. 34 pixels more than the English line
; (17 on each side); docs/boxes.tsv has the same numbers, minus the 34, as prompt_reset, _title, _names and _story.
.org 0x13efa8 :: addiu a1, zero, 282    ; AD_OptMainProc: reset the settings? (was 214)
.org 0x1fafa8 :: addiu a1, zero, 307    ; Mode_NameInputProc: return to the title screen? (was 258)
.org 0x1fb1b0 :: addiu a1, zero, 324    ;   finish entering the names? (was 309)
.org 0x2085e0 :: addiu a1, zero, 279    ; AD_AdvSubProc: return to the title screen? (was 228)

; --- AD_BackLogWinProc: the backlog has 540 pixels from its text's start to its frame, the story window 560. Its text
; gets the window factor 0.9375 (was 1.0), so a full line ends inside the frame.
.org 0x1341a8 :: lui v0, 0x3f70

; --- RES_SelectTxtSet: the backlog's record of a feeling is 300 wide ("Choose an emotion"; was 180, 4 characters)
.org 0x1a7370 :: addiu a0, zero, 300

; --- Name columns of the lists: a window drops every letter that starts past its width - 15. The shop's lists have 230;
; the others get the same, and the team attacks 240 (the cost or count is a window of its own further right).
.org 0x1999c4 :: addiu a3, zero, 230    ; VItemStaWinMake: stasub_viwin (was 210)
.org 0x19a790 :: addiu a3, zero, 230    ; ItemStaWinMake: stasub_iwin
.org 0x199f88 :: addiu a3, zero, 230    ; ItemStaWinMove: the same window as it slides in
.org 0x19afb0 :: addiu a3, zero, 230    ; ItemShopSellWinMake
.org 0x19c950 :: addiu a3, zero, 230    ; ItemShopWinMake
.org 0x19d120 :: addiu a3, zero, 230    ; ItemWinMake: btlsub_iwin
.org 0x1b2be0 :: addiu a3, zero, 230    ; SkillWinMake: btlsub_swin
.org 0x1c3488 :: addiu a3, zero, 230    ; StaEquipWinMake: sta_equip_win
.org 0x194c10 :: addiu a3, zero, 240    ; UniWinMake: uniwin (was 220)

; --- Every sprintf(buf, "%s %s", surname, given): given name first (Western order). Where the window has less room
; than two names of the longest the name entry screen takes, the Fit hooks also shrink a name that is too wide
; (FitName below): PANEL pixels beside the HP column or the screen's edge, STATUS pixels in front of "LV".
STATUS  equ 155
PANEL   equ 182
.org 0x1c2008 :: jal FitPanel           ; StaItemUseWinUpdate
.org 0x1c21c0 :: jal FitPanel           ; StaItemUseWinMake
.org 0x1c2dbc :: jal FitPanel           ; StaNameAffWinUpdate
.org 0x1c2ea4 :: jal FitPanel           ; StaNameAffWinMake
.org 0x1c4948 :: jal FitStatusSmall     ; StaNameWinUpdate (the string with #Scale[0.80])
.org 0x1c4988 :: jal FitStatus
.org 0x1c4ae8 :: jal FitStatusSmall     ; StaNameWinMake
.org 0x1c4b28 :: jal FitStatus
.org 0x1c4ce8 :: jal FitStatusSmall     ; StaNameStaWinMake
.org 0x1c4d28 :: jal FitStatus
.org 0x1c6e5c :: jal GivenNameFirst     ; StaPlayerNameWinUpdate
.org 0x1c6ed4 :: jal GivenNameFirst
.org 0x1c6f38 :: jal GivenNameFirst
.org 0x1c6fb4 :: jal GivenNameFirst
.org 0x1c7018 :: jal GivenNameFirst
.org 0x1c707c :: jal GivenNameFirst
.org 0x1c7420 :: jal GivenNameFirst     ; StaPlayerNameWinMake
.org 0x1c9960 :: jal FitStone           ; StoneMainProc ("#Scale[0.9]%s %s")
.org 0x1c9d9c :: jal FitStone
.org 0x1ca0bc :: jal FitStone
.org 0x1cb324 :: jal FitStone
.org 0x1cb410 :: jal FitStone

; --- Name entry: one-byte letters typed straight from the grid (no popup), at most NAME_BYTES letters and NAME_WIDTH
; pixels. The buffer is at NAME_BUFFER, its length in bytes at NAME_COUNT (it counted two-byte characters).
.definelabel NAME_BUFFER, 0x130e8e2
.definelabel NAME_COUNT, 0x130e8f0
NAME_BYTES equ 10
NAME_WIDTH equ 100
.org 0x330da0 :: .asciiz "#Scale[0.80]%s %s"   ; sta_name_win's full name, was 0.85: 196 pixels of name before "LV"
.org 0x1cd8d4 :: j NameType :: nop     ; AD_TextInputProc, circle on a grid cell; v1 = the cell's line
.org 0x1cd9b4 :: nop                    ; delete button: cut at buffer + count, not count * 2
.org 0x1cdac0 :: nop                    ; cross
.org 0x1cef50 :: addiu a2, zero, 14     ; AD_TextInputSet: clear the whole buffer
.org 0x1cef7c :: nop                    ;   count = length
.org 0x1cf204 :: addiu a2, zero, 14     ; AD_TextInputStart
.org 0x1cf240 :: nop
.org 0x1ced34 :: nop                    ; AD_TextInputOpen
.org 0x1ce664                           ; AD_TextInputProc: the cursor behind the last letter
        jal     NameCursor
        nop
        lui     at, 0x131
        lh      a1, -0x1736(at)
        lui     a0, 0x33
        addiu   a0, a0, 0x1470
        addiu   a3, zero, 0x1a
        move    t0, a3
        addiu   t1, zero, 0x80
        addiu   t2, zero, 3
        b       0x1ce6b0
        nop
.org 0x1cf088                           ; AD_TextInputSet: the same
        jal     NameCursor
        nop
        lui     at, 0x131
.org 0x1cf098 :: nop
.org 0x1cf0a0 :: nop
.org 0x1cf0a8 :: nop
.org 0x1cf0b0 :: nop
.org 0x1cf448                           ; AD_TextInputStart: the same
        jal     NameCursor
        nop
        lh      a3, 0x122(sp)
.org 0x1cf458 :: nop
.org 0x1cf460 :: nop
.org 0x1cf468 :: nop
.org 0x1cf470 :: nop
; the line under the name: four cells instead of three
.org 0x1ce648 :: lui a1, hi(NameLine)
.org 0x1ce654 :: addiu a1, a1, lo(NameLine)
.org 0x1cf030 :: lui a1, hi(NameLine)
.org 0x1cf03c :: addiu a1, a1, lo(NameLine)
.org 0x1cf3f0 :: lui a1, hi(NameLine)
.org 0x1cf3fc :: addiu a1, a1, lo(NameLine)
.org 0x1faaf0 :: lui a1, hi(ShownLine)
.org 0x1faafc :: addiu a1, a1, lo(ShownLine)
.org 0x1fac78 :: lui a1, hi(ShownLine)
.org 0x1fac84 :: addiu a1, a1, lo(ShownLine)
.org 0x1faf48 :: lui a1, hi(ShownLine)
.org 0x1faf54 :: addiu a1, a1, lo(ShownLine)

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

GivenNameFirst:                         ; sprintf with its third and fourth argument swapped
        move    at, a2
        move    a2, a3
        j       0x129768
        move    a3, at

; The sprintf of a full name, t4 = pixels the window has, t5 = the scale its string draws at, in percent. A name that
; is wider, every character rounded as AdvanceSingle rounds it, gets FitFormat: a smaller #Scale that holds even if
; every character rounds up, and the window's own scale behind the name (a list's line pitch follows the scale).
FitStatusSmall:
        addiu   t4, zero, STATUS
        j       FitName
        addiu   t5, zero, 80
FitStatus:
        addiu   t4, zero, STATUS
        j       FitName
        addiu   t5, zero, 100
FitPanel:
        addiu   t4, zero, PANEL
        j       FitName
        addiu   t5, zero, 100
FitStone:
        addiu   t4, zero, PANEL
        addiu   t5, zero, 90
FitName:                                ; t6 = half pixels, t7 = pixels at t5, t8 = characters; the space first
        lui     v1, hi(CharWidth)
        addiu   v1, v1, lo(CharWidth)
        lbu     t6, 0x20(v1)
        addiu   t8, zero, 1
        multu   t6, t5
        mflo    t7
        addiu   t7, t7, 100
        addiu   t2, zero, 200
        divu    zero, t7, t2
        mflo    t7
        move    t9, a2                  ; one name, then the other
        move    t3, a3
@@next:
        lbu     t0, 0(t9)
        bnez    t0, @@char
        nop
        beqz    t3, @@end
        nop
        move    t9, t3
        b       @@next
        move    t3, zero
@@char:
        sltiu   t2, t0, 0x81
        bnez    t2, @@single
        sltiu   t2, t0, 0xa0
        bnez    t2, @@double
        sltiu   t2, t0, 0xe0
        beqz    t2, @@double
        nop
@@single:
        addu    t2, v1, t0
        lbu     v0, 0(t2)
        b       @@add
        addiu   t9, t9, 1
@@double:                               ; a name from a Japanese save
        addiu   v0, zero, 50
        addiu   t9, t9, 2
@@add:
        addu    t6, t6, v0
        addiu   t8, t8, 1
        multu   v0, t5
        mflo    v0
        addiu   v0, v0, 100
        addiu   t2, zero, 200
        divu    zero, v0, t2
        mflo    v0
        b       @@next
        addu    t7, t7, v0
@@end:
        slt     t2, t4, t7
        beqz    t2, GivenNameFirst
        nop
        addu    v0, t4, t4              ; percent = (2 * room - characters) * 100 / half pixels
        subu    v0, v0, t8
        addiu   t2, zero, 100
        multu   v0, t2
        mflo    v0
        divu    zero, v0, t6
        mflo    v0
        lui     a1, hi(FitFormat)
        addiu   a1, a1, lo(FitFormat)
        addiu   t2, zero, 10
        divu    zero, v0, t2
        mflo    v0
        mfhi    v1
        addiu   v0, v0, 0x30
        addiu   v1, v1, 0x30
        sb      v0, 9(a1)
        sb      v1, 10(a1)
        divu    zero, t5, t2            ; the scale behind the name: t5 as d.dd
        mflo    v0
        mfhi    v1
        addiu   v1, v1, 0x30
        sb      v1, 27(a1)
        divu    zero, v0, t2
        mflo    v0
        mfhi    v1
        addiu   v0, v0, 0x30
        addiu   v1, v1, 0x30
        sb      v0, 24(a1)
        b       GivenNameFirst
        sb      v1, 26(a1)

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

DisplayLength:                          ; a0 = string; v0 = its widest line in 12.5 px cells, rounded up; t3 = in half pixels
        move    v0, zero                ; widest line, half pixels (unscaled)
        move    v1, zero                ; this line
        addiu   t4, zero, 100           ; the percent of its #Scale[0.x] code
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
        bne     t0, t2, @@letter
        nop
        addiu   a0, a0, 1
        slt     t2, v0, v1
        movn    v0, v1, t2
        b       @@next
        move    v1, zero
@@letter:                               ; #T[n]: the long text n takes the string's place (a map point's name)
        addiu   t2, zero, 0x54          ; 'T'
        bne     t0, t2, @@scale
        nop
        addiu   a0, a0, 2
        move    t2, zero
@@digit:
        lbu     t0, 0(a0)
        addiu   a0, a0, 1
        addiu   t0, t0, -0x30           ; '0'
        sltiu   at, t0, 10
        beqz    at, @@long              ; ']'
        nop
        sll     at, t2, 3
        sll     t2, t2, 1
        addu    t2, t2, at
        b       @@digit
        addu    t2, t2, t0
@@long:
        sll     t2, t2, 2
        lui     at, hi(LongText)
        addu    at, at, t2
        b       @@next
        lw      a0, lo(LongText)(at)
@@scale:                                ; a0 at "Scale[0.75]" or "Scale[0.9]"
        addiu   t2, zero, 0x53          ; 'S'
        bne     t0, t2, @@bracket
        nop
        lbu     t0, 6(a0)
        addiu   t2, zero, 0x30          ; '0'
        bne     t0, t2, @@bracket
        nop
        lbu     t0, 8(a0)
        addiu   t0, t0, -0x30
        sll     t4, t0, 3
        sll     t0, t0, 1
        addu    t4, t4, t0
        lbu     t0, 9(a0)
        addiu   t0, t0, -0x30
        sltiu   at, t0, 10
        beqz    at, @@bracket
        nop
        addu    t4, t4, t0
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
        move    t3, v0
        addiu   v0, v0, 24
        addiu   t2, zero, 25
        divu    zero, v0, t2
        mflo    v0
        jr      ra
        nop

NameType:
        lui     at, 0x131
        sll     v0, v1, 4
        subu    v0, v0, v1              ; line * 15
        lb      a0, -0x173e(at)         ; group of five
        lb      a1, -0x173f(at)         ; cell in the group
        addu    v0, v0, a1
        addu    v0, v0, a0
        sll     a0, a0, 2
        addu    v0, v0, a0
        lui     at, hi(NameKeys)
        addu    at, at, v0
        jal     NameWidth
        lbu     s0, lo(NameKeys)(at)
        slti    at, v1, NAME_BYTES
        beqz    at, @@full
        lui     at, hi(CharWidth)
        addu    at, at, s0
        lbu     t0, lo(CharWidth)(at)
        addu    v0, v0, t0
        slti    at, v0, NAME_WIDTH * 2 + 1
        beqz    at, @@full
        lui     a0, hi(NAME_BUFFER)
        addiu   a0, a0, lo(NAME_BUFFER)
        addu    a0, a0, v1
        sb      s0, 0(a0)
        sb      zero, 1(a0)
        addiu   v1, v1, 1
        lui     at, hi(NAME_COUNT)
        sb      v1, lo(NAME_COUNT)(at)
        addiu   a0, zero, 3             ; the game's sound for a typed letter
        jal     0x146ee0                ; AD_SEPlay
        move    a1, zero
@@full:
        j       0x1cda38                ; redraw the name
        nop

NameWidth:                              ; v0 = width of the name in half pixels, v1 = its length in bytes
        lui     a0, hi(NAME_BUFFER)
        addiu   a0, a0, lo(NAME_BUFFER)
        move    v0, zero
        move    v1, zero
@@next:
        addu    at, a0, v1
        lbu     a1, 0(at)
        beqz    a1, @@end
        addiu   v1, v1, 1
        sltiu   at, a1, 0x81
        bnez    at, @@single
        sltiu   at, a1, 0xa0
        bnez    at, @@double
        sltiu   at, a1, 0xe0
        beqz    at, @@double
        nop
@@single:
        lui     at, hi(CharWidth)
        addu    at, at, a1
        lbu     a1, lo(CharWidth)(at)
        b       @@next
        addu    v0, v0, a1
@@double:                               ; a name from a Japanese save
        addiu   v1, v1, 1
        b       @@next
        addiu   v0, v0, 50
@@end:
        jr      ra
        addiu   v1, v1, -1

NameCursor:                             ; v0 = the cursor's distance from the first cell; keeps a2, a3 and t1 up
        addiu   sp, sp, -0x10
        sd      ra, 0(sp)
        jal     NameWidth
        nop
        srl     v0, v0, 1
        slti    at, v0, NAME_WIDTH - 25
        bnez    at, @@fits
        nop
        addiu   v0, zero, NAME_WIDTH - 25
@@fits:
        ld      ra, 0(sp)
        jr      ra
        addiu   sp, sp, 0x10

NameLine:                               ; under the name being typed
        .ascii  "#Pos[0,3]"
        .byte   0x81, 0x51, 0x81, 0x51, 0x81, 0x51, 0x81, 0x51, 0
ShownLine:                              ; under the other name
        .ascii  "#Pos[0,0]"
        .byte   0x81, 0x51, 0x81, 0x51, 0x81, 0x51, 0x81, 0x51, 0
NameKeys:                               ; filled in by engine.py
        .fill   60, 0
FitFormat:                              ; FitName writes the two scales
        .asciiz "#Scale[0.00]%s %s#Scale[0.00]"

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
