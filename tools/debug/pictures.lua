-- pictures.lua: show one picture of BACK.UNI through the story's own background command.
--   emu.py ISO --script tools/debug/warp.lua --script tools/debug/pictures.lua --var "SCENE='106:sure1'"
--       --var "PIC=307" --frames 9000            (tools/tour.py pictures runs it for all: docs/re/debug.md)
-- The scene starts as usual; at its first speaker the script takes over STCM2_Run (as viewer.lua does) and runs: a
-- background change, one text box, end of thread. It first points every background of the game's table at the wanted
-- picture. Cross hides the message window for the shot. One picture a run: after the thread's end the scene goes on.
-- Shot: pNNNNN.png (NNNNN: number in BACK.UNI), log "PICTURE n frame f".

local RUN_STEP = 0x1e2398 -- STCM2_Run, head of its loop: s1 -> { u32 file base, u32 pc, ... }
local TEXT_SET = 0x178350 -- AD_WinTxtSet(window name, text)
local SPEAKER, LINE, BOX_END, CHOICE, END, CHANGE = 0xd4, 0xd2, 0xd3, 0xe7, 0x0, 0x13
-- AD_BGMake 0x152e40: 0x20-byte entries, name at +1, s16 row number at +0x18; 18-byte rows, s16 archive entry first
local ENTRIES, ROWS = 0x800380, 0x803bc0
local FIRST, LAST = 14, 158 -- the entries that come from BACK.UNI (bg01_a ... ev40)
local QUEUE, QUEUE_STEP, QUEUE_NOW = 0x342fc0, 0x2c9c, 0x417614 -- as in viewer.lua

local function u32(a) return pcsx2.read32(a & 0x1ffffff) & 0xffffffff end

local program = nil -- offsets: background change, line, end of box, end of thread
local function load(base)
  local a = nil
  for c = base + 0x28, base + 0x2000, 4 do -- "CODE_START_\0"
    if u32(c) == 0x45444f43 and u32(c + 4) == 0x4154535f then a = c + 12; break end
  end
  if not a then error("pictures.lua: no CODE_START_") end
  local stop = base + u32(base + 0x20) - 12
  local finish, line, close, change = nil, nil, nil, nil
  while a < stop do
    local op, len = u32(a + 4), u32(a + 12)
    if len < 16 then break end
    if u32(a) == 0 then
      if op == END then finish = finish or a - base end
      if op == LINE and not line and len > 28 then line = a - base end
      if op == BOX_END and line and not close then close = a - base end
      if op == CHANGE and not change then -- its string follows the parameters: 16 bytes of header, then the text
        local text = a + 16 + 12 * u32(a + 8) + 16
        if pcsx2.read8(text) == 0x62 and pcsx2.read8(text + 1) == 0x67 then change = a - base end -- "bg..."
      end
    end
    a = a + len
  end
  if not (finish and line and close and change) then error("pictures.lua: this scene has too few commands") end
  program = { change, line, close, finish }
end

local at, base = 0, nil
local queued = 0 -- boxes the scene queued itself before the take-over
L.on_exec(RUN_STEP, function()
  local s = pcsx2.get_reg("s1") & 0x1ffffff
  local b, pc = u32(s) & 0x1ffffff, u32(s + 4) & 0x1ffffff
  if not base then
    if L.frame < 1200 or not L.route_done() or u32(pc) ~= 0 then return end
    local op = u32(pc + 4)
    if op ~= SPEAKER and op ~= CHOICE then return end
    for entry = QUEUE, (u32(QUEUE_NOW) & 0x1ffffff) - 1, QUEUE_STEP do
      if pcsx2.read8(entry + 0x1c3) == 0x0d then queued = queued + 1 end
    end
    load(b)
    base, at = b, 1
    for i = FIRST, LAST do
      local row = pcsx2.read16(ENTRIES + i * 0x20 + 0x18)
      if row < 0x8000 then pcsx2.write16(ROWS + row * 18, PIC) end
    end
  elseif b == base and at < #program and pc ~= base + program[at] then
    at = at + 1
  else
    return
  end
  pcsx2.write32(s + 4, (u32(s + 4) & 0xe0000000) | (base + program[at]))
end)

local boxes, set_at = 0, 0 -- text boxes printed since the take-over
L.on_exec(TEXT_SET, function()
  local name = pcsx2.get_reg("a0") & 0x1ffffff
  if base and u32(name) == 0x6e69616d and u32(name + 4) == 0x006e6977 then boxes, set_at = boxes + 1, L.frame end
end)
L.on_frame(function(n)
  if n > 1200 then pcsx2.write8(0x41762c, 10) end -- message speed: a line at once
  if not base then
    if n > 1200 and L.route_done() and n % 30 < 6 then pcsx2.set_input("circle") end
    return
  end
  local t = n - set_at
  if boxes <= queued then -- a box of the scene's own: on to the next
    if boxes > 0 and t > 12 and t % 40 < 5 then pcsx2.set_input("circle") end
  elseif t >= 100 and t < 105 then -- 100 frames: the picture has faded in
    pcsx2.set_input("cross")
  elseif t == 150 then
    L.shot(string.format("p%05d", PIC))
    L.log("PICTURE " .. PIC .. " frame " .. n)
  elseif t == 155 then
    L.stop()
  end
end)
