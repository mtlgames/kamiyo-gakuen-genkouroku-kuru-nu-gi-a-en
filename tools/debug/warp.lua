-- warp.lua: from a cold boot, reach any scene, chapter or screen (PCSX2 QA fork, Lua 5.4). docs/re/debug.md.
--   python -X utf8 $SKILL/scripts/emu.py ISO --out work/qa/warp --script tools/debug/warp.lua
--       --var "SCENE='ch_1_2'" --frames 4000 --shot-every 300
-- SCENE is a name in SCENES below or "file:label" (tools/stcm2.py work/uni/SCRIPT/00104.bin --labels).
-- The script queues its own input (boot route, NEW GAME, per-scene steps): pass no --route.
-- --var options:
--   SCENE_FLAG/SCENE_VAL (scene_states.py): SCENE_FLAG is a function address. SCENE_VAL 1 = it ran after the warp;
--     2 = it ran within the last 30 frames (the screen is up now). Logs SCENE_OK/SCENE_FAIL.
--   VIEW="path" string viewer: each dialogue line shown is replaced by the next "id<TAB>cp932 text" line of the
--     file, logged as "SHOWN id frame" (tools/stcm2.py FILE --strings writes it).
--   GOD=1 keeps the hero's HP and stats at 999.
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

local function steps(str)
  for part in str:gmatch("[^;]+") do
    local n, b = part:match("^%s*(%d+)%s+(%S+)%s*$")
    if n then L.press(b, tonumber(n)) end
  end
end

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
  end
end

local warped = false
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
if SCENE == "battle_result" then
  local inBattle, result, steps_taken = -1000, false, 0
  L.on_exec(0x179860, function() inBattle = L.frame end)
  L.on_exec(0x17e620, function() result = true end)
  L.on_frame(function(n)
    if not warped or not L.route_done() or result or n % 45 >= 6 then return end
    if n - inBattle <= 30 then
      pcsx2.set_input("circle")
    else
      if n % 45 == 0 then steps_taken = steps_taken + 1 end
      pcsx2.set_input(steps_taken % 2 == 0 and "left" or "right")
    end
  end)
end

local last
L.on_frame(function(n)
  if warped and file == 124 and SCENE ~= "battle_result" then pcsx2.write8(ENCOUNTERS, 0) end
  if SCENE_FLAG then
    local ok = lastHit ~= nil and (SCENE_VAL == 1 or n - lastHit <= 30)
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
