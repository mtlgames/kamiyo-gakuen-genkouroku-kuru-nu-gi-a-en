# Glossary - Kamiyo Gakuen Genkouroku: Kuru Nu Gi A

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.
`tools/batches.py check` enforces the tables: where the JP has the term, the English must hold one of the EN forms
(any case; ` / ` separates alternatives). Item, skill, enemy and weapon names are in `script/tables.json` and
`script/exe.json`; the ones the story mentions are below.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (-san, -kun, -senpai). Name order: Western (given name first).
- Romanisation source: official English where it exists, else an earlier fan patch, else Hepburn without macrons.
- Credits: English.
- Abbreviations: full names and terms everywhere; prefer engine changes over shortening.

## Style rules
- Type plain ASCII: straight quotes, `--` for a dash, `...` for any run of ……. The tools set curly quotes and the dash.
- 「」 -> "...", 『』 -> '...', ” ” -> '...' inside speech or "..." in narration, ！？ -> !?, ～ -> stretched letters or `...`,
  － and ＿ at a line's end -> `--`, ♪ stays.
- Thoughts in （ ） stay in ( ). A reading in （ ） after a word, 航（わたる）, is dropped. A gloss, 神代町（ここ）, becomes what is
  meant ("this town").
- Speech with only …… is `"..."`; with only ！ or ？ it is `"!"`, `"?!"`, `"...?"` in the same way; mixed marks are `!?`.
- 現世 -> the world of the living; 幽界 -> the hidden world; 喜 怒 哀 楽 -> Joy, Anger, Sorrow, Pleasure.
- American spelling, except `theatre` (the period building in the Taisho chapters).
- `#Name[1]` / `#Name[2]`: surname / given name of the hero (Shima Hajime unless renamed); `#Name[3]` / `#Name[4]`: of the
  heroine (Okano Yoko). Copy each code; a full name goes given name first: `#Name[2] #Name[1]`.

## Characters
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 航 | Wataru | | Wataru Mochizuki, the hero's best friend | |
| 望月 | Mochizuki | | Wataru's surname (Takashima and Sakamoto use it) | |
| 誄 | Rui | | the hero's little sister | Lui |
| 鏡子 | Kyoko | | Kyoko Mishima, Abyss | |
| 三島 | Mishima | | | |
| アツシ | Atsushi | | Atsushi Mido, Abyss | |
| 御堂 | Mido | | | Midou |
| マドカ | Madoka | | Madoka Hinomoto (日本円; 円 alone is read Madoka), Abyss; a man | |
| 日本円 | Madoka Hinomoto | | 日本 alone as an address (the Count) is Hinomoto, not Japan | |
| ミチル | Michiru | | elder twin, a girl (満月) | |
| カケル | Kakeru | | younger twin, a boy (三日月) | |
| ミチカケ | Michiru and Kakeru / Michiru & Kakeru / the twins | | 満ち欠け, waxing and waning | |
| 伯爵 | Count | | the Count; Dr. Saeki | |
| 佐伯 | Saeki | | the Count's real name | |
| 宝生 | Hosho | | Gai Hosho, the Yoma Hunter | Houshou |
| 九藤 | Kudo | | a journalist in the present; the kanji for nine is in his name. Hold the reveal | Kudou |
| ノイン | Neun / Schulz | | Neun Schulz, a German; "neun" is nine. Never write Nine as his name | Noin, Nein |
| ファウスト | Faust | | | |
| ファウストゥス | Faustus | | | |
| ヒジリ | Hijiri | | Kyosuke Hijiri (聖恭介) | |
| 聖君 | Hijiri-kun | | the heroine's address for him | |
| 恭介君 | Kyosuke-kun | | Ryo's address for him | |
| 恭介 | Kyosuke | | | Kyousuke |
| リョウ | Ryo | | Ryo Fuwa (良) | Ryou |
| 閣下 | Your Excellency / His Excellency / Excellency | | Hijiri for Faust | |
| 独逸 | Germany / German | | Hijiri's nickname for Neun: "Germany" | Fritz |
| 松子 | Matsuko | | modern classmate | |
| 梅子 | Umeko | | old-fashioned classmate | |
| タカシマ氏 | Mr. Takashima / Takashima | | Mafuyu Takashima, honor student; 氏 is the hero's mock-respect | |
| タカシマ | Takashima | | | |
| 高島 | Takashima | | | |
| サカモト君 | Sakamoto-kun | | Nobuhiko Sakamoto, the glutton | |
| サカモト | Sakamoto | | | |
| 坂本 | Sakamoto | | | |
| ノブヒコ | Nobuhiko | | | |
| マフユ | Mafuyu | | | |
| ムコウ島 | Mukojima | | ghost boy of NoiseNet | Mukoujima |
| たける | Takeru | | the name in the yellow wallet | |
| 妖魔狩人 | Yoma Hunter | | | Devil Hunter |
| 女郎蜘蛛 | Jorogumo | | spider courtesan | |
| 脱衣婆 / 奪衣婆 | Datsueba | | hag who strips the dead at the river | |
| ジャック | Jack | | a ghoul | |
| お兄ちゃん | Onii-chan | | Rui for the hero | |
| 八雷神 | Yakusa Ikazuchi | | the eight thunder gods, one enemy | |
| 黄泉津大神 | Yomotsu-Okami | | | |
| プルートゥ / プルートゥー / ぷるうとう | Pluto | | | |
| エレシュキガル | Ereshkigal | | | |
| サマエル | Samael | | | |
| ネメシス | Nemesis | | | |
| メフィストフェレス | Mephistopheles | | | |
| カシマ様 | Kashima-sama | | urban legend | |
| 花子 | Hanako | | toilet ghost | |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 神代學園 / 神代学園 | Kamiyo Academy | | | |
| 神代町 | Kamiyo Town / Kamiyo / this town | | | |
| 神代女学校 / 神代女学院 / 神代女子高等学校 | Kamiyo Girls' School | | the JP varies; the English does not (the third is the plaque in the pictures) | |
| トウキョウ塔 | Tokyo Tower | | also stands in the Taisho chapters, on purpose | |
| トウキョウ | Tokyo | | | |
| 科学通り | Science Street | | present day | |
| 文明通り | Civilization Street | | Taisho | |
| 影縫坂 | Shadowstitch Slope | | | Kagenui |
| 赤池公園 | Akaike Park | | | |
| 赤池 | Akaike | | the pond: Akaike Pond | |
| サークル＆ワッフル | Circle & Waffle | | waffle shop | |
| 吃吃 | Kitsukitsu | | ramen shop | |
| ノイズネット | NoiseNet | | internet cafe | Noise Net |
| ストーンヘンジ | Stonehenge | | the megaliths where skills are learned | |
| 甘味処 | sweets parlor | | | |
| 越三 | Koshimitsu | | department store, a play on Mitsukoshi | |
| 陰陽寮 | Onmyo Bureau | | the old court office of diviners | |
| テアトル | Theatre | | | |

## Terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| クル・ヌ・ギ・ア / クル・ヌ・ギア | Kur-nu-gi-a | | Sumerian: the land of no return | |
| カミヨリ / 神依り | Kamiyori | | the rite, and the year it falls in; a god entering a human | |
| 妖魔 | yoma | | singular and plural; 悪魔 and デビル are "devil" | |
| 巫女 | miko | | not explained away as "priestess" | shrine maiden |
| 巫覡 | fugeki | | the male medium who pairs with the miko | |
| 審神者 | saniwa | | the one who calls the god and speaks with it | |
| マサク・マヴデヰル / マサク・マヴディル / マサク・マヴデイル | Masak Mavdil | | the organization; Hebrew, the dividing veil | Masakh |
| 深淵 | Abyss | | the same organization, as the members call it | |
| 冥府 | Netherworld | | 冥府の門: the Gate of the Netherworld | |
| 冥界 | Netherworld | | | |
| 黄泉 | Yomi | | | |
| 瘴気 | miasma | | | |
| 結界 | barrier | | | |
| 五芒星 | pentagram | | | |
| 霊珠 | spirit orb | | | |
| エクトプラズム | ectoplasm | | | |
| ポイントセブン / ポイントセヴン | Seven Points | | "the Seven Points": all seven places together | Point Seven |
| 術者 | adept | | | |
| 陰陽道 | onmyodo | | | |
| 血の池地獄 | Blood Pond | | | |
| 三途の川 / 三途の川原 | River Sanzu | | | |
| 日食 | solar eclipse / eclipse | | | |
| 検証部 | Verification Club | | | |
| 神代町忌憚誌 | Forbidden Annals | | in full: the Forbidden Annals of Kamiyo | |
| モダンタイムス | Modern Times | | newspaper | |
| トワイライト・ショウ | Twilight Show | | | |
| マレブランケ | Malebranche | | the twelve devils of Dante's Inferno 21 | |
| ルビカンテ | Rubicante | | | |
| マラコーダ | Malacoda | | | |
| 永劫の闇 | Eternal Darkness | | Hijiri's blade | |
| 永劫回帰 | Eternal Return | | Neun's gun | |
| 梓弓 | azusa bow / Azusa Kamui | | Ryo's bow | |
| スティージュ | Styx | | Atsushi's sword | |
| コキュートス | Cocytus | | Madoka's gun | |
| ハルモニアの贈り物 | Gift of Harmonia | | | |
| 痣 / アザ | bruise / mark | | the hero's and the heroine's match: keep "bruise" until it is named the Sign | |
| 神隠し | spirited away / spiriting away / spirit away / spirits people away | | | |
| 幣帛 | offering | | | |

## Kept as words
- 験 (しるし): "the Sign". 鍵: "the key". 穴: "the hole". 門: "the gate". ポイント: "Point". 気 and 霊力: "power", "spirit power".

## Decisions from earlier batches
