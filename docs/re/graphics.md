# Graphics with text

What was done with each file: `docs/graphics.tsv` (redrawn, or kept with the reason). The redraws are code: `tools/gfx.py`
(menus, cards), `tools/signs.py` (painted signs), `tools/movies.py`. The tables below are the phase-1 survey.

## ART2 (**verified**: 500+ images render correctly with `tools/art2.py`)

`"ART2"`, u32 bpp (8), u32 width, u32 height, 16-byte SJIS name; then width x height indices, then a 256-colour RGBA
palette (alpha 0-0x80) in GS CSM1 order. `art2.py sheets` writes labelled contact sheets.

## Survey (static sweep of the images, 2026-12-26; read by agents from 516 px thumbnails)

Labels are `ARCHIVE_NNNNN` = entry id in `/UNION/ARCHIVE.UNI`. Several SYSTEM textures are leftovers of an earlier
game on the same engine (Will o' Wisp: its own title, characters and name entry). **Which of those this game ever shows
is unproven**: check on screen before redrawing them (phase 2/5).

### Shown by this game (likely)

| Files | Text | Screen |
|---|---|---|
| ETC_00301 | 神代學園幻光録 / クル・ヌ・ギ・ア | title logo (the game has no official English title) |
| ETC_00101 | 攻撃 スキル 防御 アイテム 連携 逃走 自動戦闘 戦闘成績 ステータスボーナス 属性 消費 数 | battle commands, results |
| ETC_00105, BACK_00103-00106 | ステータス 装備 アイテム 相性値 使う 整頓 捨てる 貴重品, character names | field menu |
| ETC_00107, BACK_00101-00102 | 喜 怒 哀 楽 | emotion wheel |
| ETC_00109 | 封 | status icon |
| ETC_00112 | アイテム 装備/所持 購入金額 売却金額 | shop |
| ETC_00115, 00205, 00208 | 名前入力, 主人公の名前を入力してください, 姓 名 決定 削除 初期 戻る | name entry |
| ETC_00116 | logo thumbnail | save/load menu |
| ETC_00117 | セーブ ロード オプション タイトルへ 戻る | system menu |
| ETC_00120 | オート 強制スキップ 既読スキップ 音声再生 | message window buttons |
| SUB_00050, SUB_00055 | 好感度確認 終了する, character name tags | affection screen |
| BACK_00300-00321 | 22 special attack names (お色気攻撃！, 偉大なる深淵, ..., 浮雲) | attack cards |

Seen in Japanese on screen in the marker build (2026-12-26), so each needs a redraw: the story menu bar (セーブ ロード
オプション タイトルへ 戻る), 強制スキップ and auto icons, 音声再生 in the backlog, the emotion wheel, the memory card screen
(はい いいえ, セーブする場所を選んでください: file not found yet), name entry (名前入力, 主人公の名前を入力してください, 姓 名 削除 初期
戻る 決定), the field menu and item menu buttons, 相性値, and the shop's column heads (アイテム 装備 所持 and the two price
heads). The battle screen already shows ATTACK, SKILL, ESCAPE and AUTO BATTLE in English.

### Probably leftovers (Will o' Wisp)

SYSTEM_00006, 00007, 00014, 00015, 00021, 00025, 00026, 00030, 00031, 00080-00083, 00085, 00090, 00093 (title menu,
system bar, album, CG and movie galleries, character cards, name entry). The album and gallery screens may well be used
with their art replaced elsewhere: check each.

### Scenery signs (translate only if large and legible; phase 6 decides per image)

BACK_00007-00010, 00025, 00036-00038 (school name plaques; 00010 has 入学式), 00051-00053 and 00229 (自動電話),
00057-00059, 00203 and ETC_00201 (ramen shop menu), 00064-00065 (甘味処, 氷), 00066-00067 (三越), 00084 (2階80席).

CHARA_01181-01182 are developer placeholders (ダミー), probably unused.

## Movies

MPEG-2 PSS; frames sampled every 5 s with ffmpeg.

- `/PSS/OP.PSS` (95 s): vertical title logo and a theme-song card (主題歌, 蒼穹航路).
- `/PSS/ED_G_L.PSS`, `ED_G_S.PSS` (present-day endings): Japanese credits scrolling over art; `ED_G_S` ends on lines typed
  out on black. `ED_T_L.PSS`, `ED_T_S.PSS` (Taisho endings): the same credits as still cards that fade in and out.
- English versions: `tools/movies.py` heals the Japanese strokes out of each frame and draws the English in the same place
  (`gfx/credits.tsv`: the lines and their height in the roll; `gfx/cards.tsv`: which lines each card shows, and when), then
  encodes the changed groups of pictures again at their old size. The PSS packets keep their places and the sound is not
  touched. `build.py` puts them on the disc; finished movies are kept in `build/movies/` until an input changes.
- `/LOGO/OP.PSS`, `ED_AKI.PSS`, `_OP.PSS`: opening and ending of other games (leftovers, **guess**: the ELF names
  `\PSS\OP.PSS`). `/LOGO/` logo movies are company logos.
- Voiced story FMVs: none seen.
