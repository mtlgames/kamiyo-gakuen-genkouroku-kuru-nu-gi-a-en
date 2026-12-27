-- warp.lua: from a cold boot, reach any scene, chapter or screen (PCSX2 QA fork, Lua 5.4). docs/re/debug.md.
--   python -X utf8 $SKILL/scripts/emu.py ISO --out work/qa/warp --script tools/debug/warp.lua
--       --var "SCENE='ch_1_2'" --frames 4000 --shot-every 300
-- SCENE is a name in SCENES below or "file:label" (tools/stcm2.py work/uni/SCRIPT/00104.bin --labels).
-- The script queues its own input (boot route, NEW GAME, per-scene steps): pass no --route.
-- --var options:
--   EXTRA="6 circle;60 -" presses more steps after the scene's own; without SCENE it goes on from --state-in.
--   SCENE_FLAG/SCENE_VAL (scene_states.py): SCENE_FLAG is a function address. SCENE_VAL 1 = it ran after the warp;
--     2 = it ran within the last 30 frames (the screen is up now). Logs SCENE_OK/SCENE_FAIL.
--   HUNT="steps" on the map: walk until a random fight starts, then press these steps.
--   RICH=1, POINT_TYPE=n, BONUS=n fill the party, change the map point, open the level-up window (see below).
--   VIEW="path" string viewer: each dialogue line shown is replaced by the next "id<TAB>cp932 text" line of the
--     file, logged as "SHOWN id frame" (tools/stcm2.py FILE --strings writes it).
--   GOD=1 keeps the hero's HP and stats at 999. WEAK=1 leaves the hero 1 HP in the first fight (game over).
--   ICONS={0x73,0x77} puts these status icons by the hero, from a battle state.
--   PLAYER='Last,First,Last2,First2' the players' names: hero, then heroine; 10 letters each at most.
--   TEXTLOG=1 writes textlog.tsv: every distinct text the game prints with its window (tools/textlog.py reads it):
--     frame, window, x, y, w, h, text x, text y, scale, text in hex.
--   PRINT="path" ("window<TAB>cp932 text" lines): these windows show that text instead of their own.
--   CYCLE="path" ("id<TAB>window<TAB>hex text" lines, absolute path; needs TEXTLOG=1): after the route, each text takes
--     its turn in that window, for shots c0001.png, ...; "CYCLED id prints n" in log.txt, n = 0: the window was not up.
--     CYCLE_HOLD=frames each (36; text that types itself out needs more). FRAME=width of the Yes/No question's frame.
--   A step "0 !" (tools/tour.py writes it) shoots sNNNNNN.png there; AUTOSTOP=1 ends the run after the last one.
--   SPRITELOG=1 writes sprites.tsv: every distinct sprite: frame, texture slot, its box in the texture, box on screen.
--   TRACE="0x1a21e0,0x1aa240" logs the first call of each address (TRACE_FROM=N: only from frame N).

local CHAPTERS = { -- the game's own chapter list: script 101 (debug menu), sure3..sure6
  ch_1_1 = "103:sure1", ch_1_2 = "104:sure1", ch_2_1 = "105:sure1", ch_2_2 = "106:sure1", ch_3_1 = "107:sure1",
  ch_3_2 = "127:sure46", ch_4_1 = "108:sure1", ch_5_1 = "109:sure1", ch_6_1 = "110:sure1", ch_6_2 = "111:sure1",
  ch_7_1 = "112:sure1", ch_7_2 = "113:sure1", ch_8_1 = "114:sure1", ch_8_2a = "115:sure1", ch_8_2b = "128:sure40",
  ch_8_2c = "129:sure19", ch_8_3 = "116:sure1", ch_9_1 = "117:sure1", ch_10_1 = "118:sure1",
  ch_11_1 = "119:sure1", ending = "120:sure1", after_end_modern = "121:sure1", after_end_taisho = "122:sure1",
  system_scenario = "123:sure1", events_126 = "126:sure3_1", events_130 = "130:sure1",
}

-- "frames buttons;..." in route-file format. Screen scenes start from the map debug menu (124) or the title.
local function press(button, wait) return "6 " .. button .. ";" .. wait .. " -;" end
local function down(n) return string.rep(press("down", 30), n) end

local MAP = "600 -;" .. press("down", 60) .. press("circle", 900) -- 124 choice 1: morning, shop open
local MENU = MAP .. press("triangle", 200)                        -- map menu: メニュー 設定 セーブ ロード 戻る
local STATUS = MENU .. press("circle", 400)                       -- メニュー: ステータス 装備 アイテム 相性値
local SETTINGS = MENU .. down(1) .. press("circle", 300)          -- 設定: ゲーム設定 サウンド設定
-- the walk from 科学通り to the 吃吃 ramen shop
local TO_SHOP = MAP .. press("left", 60) .. press("down", 60) .. press("down", 60) .. press("left", 60)
  .. press("circle", 200)
local SHOP = TO_SHOP .. press("left", 30) .. press("circle", 600)  -- 入りますか？ はい
local SAVE = MENU .. down(2) .. press("circle", 500)

local TITLE_LOAD = press("down", 30) .. press("circle", 500)
local TITLE_OPTIONS = down(2) .. press("circle", 500)
local TITLE_ALBUM = down(3) .. press("circle", 500)

local NAMES = {
  -- name = { spec (nil: stay at the title), steps after NEW GAME (or after the boot route) }
  title = { nil, "200 -" },
  continue = { nil, "30 -;" .. TITLE_LOAD },
  options = { nil, "30 -;" .. TITLE_OPTIONS },
  album = { nil, "30 -;" .. TITLE_ALBUM },
  album_p3 = { nil, "30 -;" .. TITLE_ALBUM .. press("r1", 100) .. press("r1", 300) },
  debugmenu = { "101:sure1", "900 -" },
  name_entry = { "102:sure1", "900 -" },
  mapdebug = { "124:sure1", "900 -" },
  battle = { "101:sure1_1", "600 -;" .. press("circle", 600) .. press("circle", 600) },
  battle_result = { "124:sure1", MAP }, -- then hunt() below
  map = { "124:sure1", MAP },
  map_point = { "124:sure1", MAP .. press("circle", 300) },
  map_menu = { "124:sure1", MENU },
  status = { "124:sure1", STATUS .. press("circle", 200) .. press("circle", 200) },
  equip = { "124:sure1", STATUS .. down(1) .. press("circle", 200) .. press("circle", 200) },
  items = { "124:sure1", STATUS .. down(2) .. press("circle", 200) .. press("circle", 200) },
  affinity = { "124:sure1", STATUS .. down(3) .. press("circle", 300) },
  settings_game = { "124:sure1", SETTINGS .. press("circle", 300) },
  settings_sound = { "124:sure1", SETTINGS .. down(1) .. press("circle", 300) },
  load_map = { "124:sure1", MENU .. down(3) .. press("circle", 500) },
  save_new = { "124:sure1", SAVE },
  -- format the blank card, create the game data, then the slot list
  save_slots = { "124:sure1", SAVE .. press("up", 30) .. press("circle", 900) .. press("circle", 500)
    .. press("up", 30) .. press("circle", 900) },
  shop = { "124:sure1", SHOP },
  shop_buy = { "124:sure1", SHOP .. press("circle", 200) .. press("circle", 300) },
  -- ending movies with their credit rolls
  movie_ending_modern = { "120:sure20", "900 -" },
  movie_ending_taisho = { "120:sure21", "900 -" },
  movie_after_taisho = { "122:sure19", "900 -" },
  movie_ending_126 = { "126:sure54", "900 -" },
}

local START_PROC = 0x1420e0 -- AD_AdvPartStartProc(mode)
local START_SLOTS = { 0x342f94, 0x342fa0 } -- STCM2_start_stcm, STCM2_prologue_stcm: u16 file, label string at +2
local MAINTXT = 0x2199f0 -- STCM2_maintxt_print: the string pointer is at *0x13c04d0
local TXT_PARAM = 0x13c04d0
local SCRATCH = 0x000a0000 -- below the program; free at runtime (docs/re/debug.md)

local clock, shot_at = 0, {} -- the frame the queued steps end at; frames a "0 !" step asks to shoot
local function steps(str)
  clock = math.max(clock, L.frame)
  for part in str:gmatch("[^;]+") do
    local n, b = part:match("^%s*(%d+)%s+(%S+)%s*$")
    if b == "!" then
      shot_at[#shot_at + 1] = clock
    elseif n then
      L.press(b, tonumber(n))
      clock = clock + tonumber(n)
    end
  end
end
L.on_frame(function(n)
  if n == shot_at[1] then
    L.shot(string.format("s%06d", table.remove(shot_at, 1)))
    if #shot_at == 0 and AUTOSTOP and not CYCLE then L.stop() end
  end
end)

local function route_file(path)
  local out = {}
  for line in assert(io.open(ROOT .. path, "r")):lines() do
    line = line:gsub("#.*", "")
    if line:match("%S") then out[#out + 1] = line end
  end
  return table.concat(out, ";")
end

local file, label
if SCENE and SCENE ~= "" then
  local spec, extra = CHAPTERS[SCENE], nil
  if NAMES[SCENE] then
    spec, extra = NAMES[SCENE][1], NAMES[SCENE][2]
  elseif not spec then
    spec = SCENE
  end
  if spec then
    local f, l = spec:match("^(%d+):([%w_]+)$")
    if not f or #l > 9 then error("warp.lua: bad scene " .. tostring(SCENE)) end
    file, label = tonumber(f), l
  end
  if #(ROUTE_STEPS or {}) == 0 then
    steps(route_file(file and "tools/routes/newgame.txt" or "tools/routes/boot.txt"))
    if extra then steps(extra) end
    if EXTRA then steps(EXTRA) end -- more "frames button;..." steps after the scene's own, to explore
  end
end

-- Without SCENE the run goes on from a savestate (emu.py --state-in): only EXTRA is pressed, and the options below work.
local warped = not (SCENE and SCENE ~= "")
if warped and EXTRA then steps(EXTRA) end
if file then
  L.on_exec(START_PROC, function()
    if warped then return end
    for _, a in ipairs(START_SLOTS) do
      pcsx2.write16(a, file)
      for i = 1, #label do pcsx2.write8(a + 1 + i, label:byte(i)) end
      pcsx2.write8(a + 2 + #label, 0)
    end
    warped = true
    L.log("WARP " .. SCENE .. " mode " .. pcsx2.get_reg("a0") .. " frame " .. L.frame)
  end)
end

local lastHit
if SCENE_FLAG then
  L.on_exec(SCENE_FLAG, function()
    if warped or not file then lastHit = L.frame end
  end)
end

if VIEW and VIEW ~= "" then
  local queue, i = {}, 0
  local path = (VIEW:match("^%a:") or VIEW:match("^/")) and VIEW or (ROOT .. VIEW)
  for line in assert(io.open(path, "rb")):lines() do
    local id, text = line:match("^([^\t]+)\t([^\r]*)")
    if id then queue[#queue + 1] = { id, text } end
  end
  L.on_exec(MAINTXT, function()
    if i >= #queue then return end
    i = i + 1
    local text = queue[i][2]
    for k = 1, #text do pcsx2.write8(SCRATCH + k - 1, text:byte(k)) end
    pcsx2.write8(SCRATCH + #text, 0)
    pcsx2.write32(TXT_PARAM, SCRATCH)
    L.log("SHOWN " .. queue[i][1] .. " frame " .. L.frame)
  end)
end

-- MkFontPrint(window name, text, ...) draws every text in the game (docs/re/engine.md)
if TEXTLOG or PRINT then
  local FONT_PRINT, WINDOWS = 0x1e5cf0, 0x13d0560 -- 64 windows of 0x118 bytes: u16 used, name, then floats
  local function cstring(a, limit)
    local out = {}
    for k = 0, limit - 1 do
      local b = pcsx2.read8(a + k)
      if b == 0 then break end
      out[#out + 1] = string.char(b)
    end
    return table.concat(out)
  end
  local function float(a) return (string.unpack("<f", string.pack("<I4", pcsx2.read32(a) & 0xffffffff))) end
  local forced = {}
  if PRINT then
    local path = (PRINT:match("^%a:") or PRINT:match("^/")) and PRINT or (ROOT .. PRINT)
    for line in assert(io.open(path, "rb")):lines() do
      local name, text = line:match("^([^\t]+)\t([^\r]*)")
      if name then forced[name] = text end
    end
  end
  if FRAME then -- AD_CheckWinMake(text, width, height): the question's frame takes the width FRAME
    L.on_exec(0x1606d0, function() pcsx2.set_reg("a1", FRAME) end)
  end
  -- CYCLE: after the route, each line's text takes its turn in its window, HOLD frames each
  local cycle, cycled, hits, turn, HOLD = {}, 0, 0, nil, CYCLE_HOLD or 36
  if CYCLE then
    for line in assert(io.open(CYCLE, "rb")):lines() do
      local id, name, hex = line:match("^([^\t]+)\t([^\t]+)\t(%x+)")
      cycle[#cycle + 1] = { id, name, (hex:gsub("%x%x", function(h) return string.char(tonumber(h, 16)) end)) }
    end
    L.on_frame(function(n)
      if not L.route_done() or n < clock + 2 then return end
      if turn and n - turn == HOLD - 2 then
        L.shot(string.format("c%04d", cycled))
        L.log("CYCLED " .. cycle[cycled][1] .. " prints " .. hits)
      elseif not turn or n - turn == HOLD then
        cycled, turn, hits, forced = cycled + 1, n, 0, {}
        if cycled > #cycle then
          L.stop()
          return
        end
        for i = 0, 62 do -- AD windows (docs/re/engine.md): bit 1 of +0x336 = print the text again
          local w = 0x12f2ce0 + i * 0x40c
          if cstring(w + 1, 20) == cycle[cycled][2] then pcsx2.write8(w + 0x336, pcsx2.read8(w + 0x336) | 2) end
        end
      end
    end)
  end
  local out, seen = assert(io.open(OUT .. "textlog.tsv", "wb")), {}
  -- The scale each window draws at (the call's times the window's own): textboxes.py needs it to round like the game.
  local scales, drawn, current = assert(io.open(OUT .. "drawscale.tsv", "wb")), {}, "?"
  L.on_exec(0x1e5e48, function() -- MkFontPrint, just after it stored the x scale at gp - 0x7018
    local row = string.format("%s\t%.3f", current, float((pcsx2.get_reg("gp") - 0x7018) & 0x1ffffff))
    if drawn[row] then return end
    drawn[row] = true
    scales:write(row .. "\n")
    scales:flush()
  end)
  L.on_exec(FONT_PRINT, function()
    local name_at, text_at = pcsx2.get_reg("a0") & 0x1ffffff, pcsx2.get_reg("a1") & 0x1ffffff
    local name = cstring(name_at, 32)
    current = name
    local item = cycle[cycled]
    if item and item[2] == name then
      -- the window's own leading codes stay (scale, colour), unless the string brings its own scale
      local codes = cstring(text_at, 900)
      codes = codes:sub(1, #codes - #codes:gsub("^#%a+%b[]", ""):gsub("^#%a+%b[]", ""):gsub("^#%a+%b[]", ""))
      if item[3]:find("#Scale", 1, true) then codes = codes:gsub("#Scale%b[]", "") end
      forced[name], hits = codes .. item[3], hits + 1
    end
    if forced[name] then
      for k = 1, #forced[name] do pcsx2.write8(SCRATCH + 0x1000 + k - 1, forced[name]:byte(k)) end
      pcsx2.write8(SCRATCH + 0x1000 + #forced[name], 0)
      pcsx2.set_reg("a1", SCRATCH + 0x1000)
    end
    local text = forced[name] or cstring(text_at, 900)
    if text == "" or seen[name .. "\0" .. text] then return end
    seen[name .. "\0" .. text] = true
    local scale = text_at == name_at + 0x14 and float(name_at - 1 + 0x34c) or 1 -- text inside the window's own struct
    for i = 0, 63 do
      local w = WINDOWS + i * 0x118
      if pcsx2.read16(w) == 1 and cstring(w + 2, 32) == name then
        out:write(string.format("%d\t%s\t%.0f\t%.0f\t%.0f\t%.0f\t%.0f\t%.0f\t%.3f\t%s\n", L.frame, name,
          float(w + 0x2c), float(w + 0x30), float(w + 0x40), float(w + 0x44), float(w + 0x34), float(w + 0x38), scale,
          (text:gsub(".", function(c) return string.format("%02x", c:byte()) end))))
        out:flush()
        return
      end
    end
  end)
end

if SPRITELOG then -- AD_GpTran_ALL(mode, slot name, source box, screen box): boxes are four floats
  local function float(a) return (string.unpack("<f", string.pack("<I4", pcsx2.read32(a) & 0xffffffff))) end
  local out, seen = assert(io.open(OUT .. "sprites.tsv", "wb")), {}
  local names = {} -- slot number -> name, from the lookups AD_GpIdBackNum(name) just before a draw
  local asked
  L.on_exec(0x167e80, function()
    for _, reg in ipairs({ "a0", "a1" }) do
      local at, name = pcsx2.get_reg(reg) & 0x1ffffff, {}
      for k = 0, 31 do
        local b = at > 0x100000 and pcsx2.read8(at + k) or 0
        if b < 0x20 or b > 0x7e then break end
        name[#name + 1] = string.char(b)
      end
      if #name > 1 then asked = table.concat(name) end
    end
  end)
  L.on_exec(0x165fb0, function()
    local slot = pcsx2.get_reg("a1") & 0xffff
    if asked then names[slot], asked = asked, nil end
    local row = { string.format("%d %s", slot, names[slot] or "?") }
    for _, reg in ipairs({ "a2", "a3" }) do
      local at = pcsx2.get_reg(reg) & 0x1ffffff
      for k = 0, 3 do row[#row + 1] = string.format("%.0f", float(at + 4 * k)) end
    end
    local key = table.concat(row, "\t")
    if seen[key] then return end
    seen[key] = true
    out:write(string.format("%d\t%s\n", L.frame, key))
    out:flush()
  end)
end

local function trace()
  for a in tostring(TRACE):gmatch("[^,%s]+") do
    local addr, seen = tonumber(a), false
    L.on_exec(addr, function()
      if not seen then
        seen = true
        L.log(string.format("TRACE %06x frame %d", addr, L.frame))
      end
    end)
  end
end
if TRACE and TRACE ~= "" then
  if TRACE_FROM then
    L.on_frame(function(n) if n == TRACE_FROM then trace() end end)
  else
    trace()
  end
end

local ENCOUNTERS = 0x13091d6 -- BtlSwitchSet's byte: 0 = no random encounters on the map

-- battle_result: encounters are random, so react instead of replaying a route: walk left and right from the start
-- point until BtlModeProc runs, attack until BtlResultProc2 runs, then press nothing. The hero is made strong before
-- the fight (a lost fight shows 全滅した！ and drops to the title). Party: 12 records of 0x14c bytes at 0x1308140:
-- HP +0xe, the four stats +0x12..+0x18, max HP +0x28.
if SCENE == "battle_result" or GOD then
  L.on_frame(function()
    if not warped then return end
    for _, off in ipairs({ 0x0e, 0x12, 0x14, 0x16, 0x18, 0x28 }) do pcsx2.write16(0x1308140 + off, 999) end
  end)
end
if SCENE == "battle_result" or HUNT then
  local inBattle, result, steps_taken = -1000, false, 0
  L.on_exec(0x179860, function() inBattle = L.frame end)
  L.on_exec(0x17e620, function() result = true end)
  L.on_frame(function(n)
    if not warped or not L.route_done() or result then return end
    if HUNT and inBattle < 0 then pcsx2.write8(ENCOUNTERS, 1) end
    if HUNT and inBattle >= 0 then -- the fight is on: press HUNT's own steps instead
      result = true
      L.log("BATTLE frame " .. n)
      steps(HUNT)
    end
    if result or n % 45 >= 6 then return end
    if n - inBattle <= 30 then
      pcsx2.set_input("circle")
    else
      if n % 45 == 0 then steps_taken = steps_taken + 1 end
      pcsx2.set_input(steps_taken % 2 == 0 and "left" or "right")
    end
  end)
end

-- BONUS=2 (hero) or 3 (second member), from a battle_result state: BtlResultProc2 answers as after a level-up, which
-- opens the window that spends bonus points.
if BONUS then
  local done = false
  L.on_exec(0x17b264, function()
    if done or L.frame <= 30 then return end
    done = true
    pcsx2.set_reg("v0", BONUS)
  end)
end

-- WEAK=1: the hero walks into the first fight with 1 HP, to lose it.
if WEAK then
  local fighting = false
  L.on_exec(0x179860, function() fighting = true end)
  L.on_frame(function() if warped and not fighting then pcsx2.write16(0x1308140 + 0x0e, 1) end end)
end

-- ICONS={0x73,0x77}, from a battle state: BtlStatusIconDraw 0x17ef50 shows these icons (ETC_00109) by the hero: flags at
-- +0x72..+0x77 of the fight's 0xbc-byte records at 0x1303530. +0x72 (down) hides the others, +0x77 is the padlock.
if ICONS then
  L.on_frame(function()
    for _, off in ipairs(ICONS) do pcsx2.write8(0x1303530 + off, 1) end
  end)
end

-- RICH=1: party of three, every item and key item, money and eight skills each, so that every menu has rows.
-- POINT_TYPE=n: the map's current point opens the shop of that type (docs/re/debug.md), for scenes that name one.
local PARTY, STRIDE = 0x1308140, 0x14c
if RICH or (RICH_SCENES and RICH_SCENES[SCENE]) then
  L.on_frame(function(n)
    if not warped or n % 20 ~= 0 then return end
    for i = 0, 26 do pcsx2.write32(0x13090d0 + i * 4, i + (9 << 16)) end
    for i = 0, 14 do pcsx2.write8(0x13091c0 + i, 1) end
    pcsx2.write32(0x13091d0, 99999)
    for i = 0, 2 do pcsx2.write16(0x130e820 + i * 2, i) end
    for m = 0, 2 do
      for k = 0, 7 do pcsx2.write8(PARTY + m * STRIDE + 0x109 + k, (SKILL_FROM or 0) + k) end
      for _, off in ipairs({ 0x0e, 0x10, 0x28, 0x2a }) do pcsx2.write16(PARTY + m * STRIDE + off, 500) end
      pcsx2.write32(PARTY + m * STRIDE + 0x30, 9999) -- karma points
    end
  end)
end
if PLAYER then -- Mode_NameSaveProc 0x1fbb50 copies the four names from 0x1c3f4f0, 34 bytes each; the menus read the
  -- cast table's rows of the hero and the heroine
  local names, cast = {}, { 0x1303b20, 0x1303b40, 0x1303e06, 0x1303e26 }
  for name in PLAYER:gmatch("[^,]+") do names[#names + 1] = name:sub(1, 10) end
  L.on_frame(function()
    if not warped then return end
    for i, name in ipairs(names) do
      for k = 1, #name + 1 do
        pcsx2.write8(0x1c3f4f0 + (i - 1) * 34 + k - 1, name:byte(k) or 0)
        pcsx2.write8(cast[i] + k - 1, name:byte(k) or 0)
      end
    end
  end)
end
local point_type = POINT_TYPE or (POINT_TYPES and POINT_TYPES[SCENE])
if point_type then
  L.on_frame(function()
    if not warped then return end
    local i = pcsx2.read16(0x130c4c0)
    if i < 32 then pcsx2.write8(0x1309364 + i * 0x2c, point_type) end
  end)
end

local last
L.on_frame(function(n)
  if warped and file == 124 and SCENE ~= "battle_result" and not HUNT then pcsx2.write8(ENCOUNTERS, 0) end
  if SCENE_FLAG then
    local ok = lastHit ~= nil and (SCENE_VAL == 1 or n - lastHit <= 30)
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
