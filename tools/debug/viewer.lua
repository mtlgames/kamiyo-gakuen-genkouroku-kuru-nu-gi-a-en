-- viewer.lua: show every text box and choice of one script file through the game's own interpreter and windows.
--   emu.py ISO --script tools/debug/warp.lua --script tools/debug/viewer.lua --var "SCENE='104:sure1'"
--       --frames 200000 --stall 300                    (tools/tour.py runs all files: docs/re/debug.md)
-- The scene starts as usual. At its first text op the viewer takes over STCM2_Run: it lets only the text ops run
-- (speaker, lines, end of box; choices and their menu), in file order, whatever branch they belong to. The strings,
-- the renderer and the windows are the image's own, so what it shows is what ships.
-- --var options: FROM=n, COUNT=n: only that range of items (boxes and choice menus, counted from 1).
--   STEPS=1 logs every op the viewer feeds the interpreter. (warp.lua's PLAYER= sets the names of #Name[n].)
-- Log: "ITEM n kind offset..." per item (offsets in the built file), "SHOWN n frame"; shots b0001.png, ...

local RUN_STEP = 0x1e2398 -- STCM2_Run, head of its loop: s1 -> { u32 file base, u32 pc, ... }
local ARROW = 0x1626c0    -- AD_AdvEnterTran(a0 >= 0): draws the "next" arrow, once per frame while a box waits
local TEXT_SET = 0x178350 -- AD_WinTxtSet(window name, text)
local SELECT_MAKE = { 0x1a8530, 0x1a87a0 } -- AD_AdvSelectWinMake, both versions
local SETTLE = SETTLE or 30 -- a long name ("Messenger of the Moon") takes that long to fade in
local SPEAKER, LINE, BOX_END, CHOICE, MENU, END, THREAD = 0xd4, 0xd2, 0xd3, 0xe7, 0xe6, 0x0, 0x66
-- Not at the first LINE: the title cards ("The Next Day") are functions, and stopping inside one leaves its look on.
local TAKE_OVER = { [SPEAKER] = true, [CHOICE] = true, [0x1e5] = true, [0x63] = true }
local WINDOW = 0xf4       -- STCM2_txtwin_type: 0 is the framed dialogue window
local TEXT_SPEED = 0x41762c -- the message speed option; 10 prints a line at once
local PER_THREAD = 40 -- the engine queues at most 64 boxes per thread

local function u32(a) return pcsx2.read32(a & 0x1ffffff) & 0xffffffff end

local items, program = {}, {} -- program: { offset, op, item or nil }
local function load(base)
  local code = nil
  for a = base + 0x28, base + 0x2000, 4 do --"CODE_START_\0"
    if pcsx2.read8(a) == 0x43 and u32(a) == 0x45444f43 and u32(a + 4) == 0x4154535f then
      code = a + 12
      break
    end
  end
  if not code then error("viewer.lua: no CODE_START_ at " .. string.format("%x", base)) end
  local stop = base + u32(base + 0x20) - 12
  local insns, a = {}, code
  while a < stop do
    local len = u32(a + 12)
    if len < 16 then break end
    insns[#insns + 1] = { at = a - base, call = u32(a), op = u32(a + 4), n = u32(a + 8), len = len }
    a = a + len
  end
  local thread, finish, framed
  for _, x in ipairs(insns) do
    if x.call == 0 and x.op == WINDOW and u32(base + x.at + 16) == 0xff000000 then framed = framed or x end
  end
  local i = 1
  while i <= #insns do
    local x = insns[i]
    local text = x.call == 0 and x.len > 16 + 12 * x.n -- it carries its own string
    if x.call == 0 and x.op == THREAD and insns[i + 1] and insns[i + 1].op == END and not thread then
      thread, finish = x.at, insns[i + 1].at
    end
    if text and x.op == LINE then
      local item = { kind = "box" }
      local s = insns[i - 1]
      if s and s.call == 0 and s.op == SPEAKER then item[1] = s end
      while insns[i] and insns[i].op == LINE and insns[i].call == 0 and insns[i].len > 16 + 12 * insns[i].n do
        item[#item + 1] = insns[i]
        i = i + 1
      end
      -- A branch may leave its box open and jump to an end it shares with others, whose text stands in between: borrow
      -- the next end, but go on reading right after the lines.
      local e = i
      while insns[e] and insns[e].op ~= BOX_END do e = e + 1 end
      item[#item + 1] = insns[e]
      items[#items + 1] = item
      i = i - 1
    elseif text and x.op == CHOICE then
      local item = { kind = "choice" }
      while insns[i].op == CHOICE do
        item[#item + 1] = insns[i]
        i = i + 1
      end
      item[#item + 1] = insns[i] -- MENU
      items[#items + 1] = item
    end
    i = i + 1
  end
  if not thread then error("viewer.lua: no thread change in this file") end
  local held = 0
  local function close()
    if held > 0 then
      program[#program + 1] = { thread, THREAD }
      program[#program + 1] = { finish, END }
      held = 0
    end
  end
  local last = COUNT and (FROM or 1) + COUNT - 1 or #items
  for n = FROM or 1, math.min(last, #items) do
    local item, at = items[n], {}
    if item.kind == "box" and framed then program[#program + 1] = { framed.at, WINDOW } end
    for _, x in ipairs(item) do
      program[#program + 1] = { x.at, x.op, n }
      at[#at + 1] = string.format("%06x", x.at)
    end
    L.log("ITEM " .. n .. " " .. item.kind .. " " .. table.concat(at, " "))
    held = held + 1
    if item.kind == "choice" then
      program[#program + 1] = { finish, END }
      held = 0
    elseif held == PER_THREAD then
      close()
    end
  end
  close()
  L.log("ITEMS " .. #items)
end

local at, base = 0, nil
local ended = false -- the last op was END: the next step starts a thread
-- Boxes the scene queued itself before the take-over (narration has no speaker): the game shows them first.
-- The queue is an array the interpreter fills; +0x1c3 is an entry's kind: 0x0d a text box, 0x10 a choice menu.
local QUEUE, QUEUE_STEP, QUEUE_NOW = 0x342fc0, 0x2c9c, 0x417614
local queued = 0
L.on_exec(RUN_STEP, function()
  local s = pcsx2.get_reg("s1") & 0x1ffffff
  local b, pc = u32(s) & 0x1ffffff, u32(s + 4) & 0x1ffffff
  if not base then
    if L.frame < 1200 or not L.route_done() then return end
    if u32(pc) ~= 0 or not TAKE_OVER[u32(pc + 4)] then return end
    for entry = QUEUE, (u32(QUEUE_NOW) & 0x1ffffff) - 1, QUEUE_STEP do
      if pcsx2.read8(entry + 0x1c3) == 0x0d then queued = queued + 1 end
    end
    L.log("QUEUED " .. queued .. " boxes before the take-over")
    base = b
    load(b)
    at = 1
  elseif b ~= base then
    return
  elseif at > #program then
    return
  elseif ended or pc ~= base + program[at][1] then
    at = at + 1
  else
    return -- the op has not moved on: let it run again
  end
  local step = program[at] or program[#program]
  ended = step[2] == END
  if STEPS then L.log(string.format("STEP %d op %x at %06x from %06x frame %d", at, step[2], step[1], pc - base, L.frame)) end
  pcsx2.write32(s + 4, (u32(s + 4) & 0xe0000000) | (base + step[1]))
end)

-- One item is on screen at a time, in program order.
local queue
local shown, arrow_at, state, since = 0, -10, "wait", 0
local fresh, printed = nil, "" -- the frame the item's text was set, and the text
L.on_exec(ARROW, function()
  local a0 = pcsx2.get_reg("a0") & 0xffffffff
  if a0 < 0x80000000 then arrow_at = L.frame end
end)
L.on_exec(TEXT_SET, function()
  if not base then return end
  local name, text = pcsx2.get_reg("a0") & 0x1ffffff, pcsx2.get_reg("a1") & 0x1ffffff
  if u32(name) ~= 0x6e69616d or u32(name + 4) ~= 0x006e6977 then return end -- "mainwin\0"
  local out = {}
  for k = 0, 399 do
    local c = pcsx2.read8(text + k)
    if c == 0 then break end
    out[#out + 1] = string.format("%02x", c)
  end
  fresh, printed = L.frame, table.concat(out)
end)
for _, a in ipairs(SELECT_MAKE) do
  L.on_exec(a, function()
    if base then fresh, printed = L.frame, "choice" end
  end)
end
L.on_frame(function(n)
  if n > 1200 then pcsx2.write8(TEXT_SPEED, 10) end
  if not base then
    if n > 1200 and L.route_done() and n % 30 < 6 then pcsx2.set_input("circle") end -- narration before it
    return
  end
  if not queue then
    queue = {}
    for i = FROM or 1, math.min(COUNT and (FROM or 1) + COUNT - 1 or #items, #items) do queue[#queue + 1] = i end
    since = n
  end
  if state == "done" then return end
  local id = queue[shown + 1]
  if not id then
    state = "done"
    L.log("DONE " .. shown .. " frame " .. n)
    L.stop()
    return
  end
  if state == "wait" then
    local choice = queued == 0 and items[id].kind == "choice"
    -- the name plate fades in for some frames, a menu opens for about 40
    if fresh and (printed == "choice") == choice and n - fresh >= (choice and 45 or SETTLE)
      and (choice or n - arrow_at <= 1) then
      if queued > 0 then
        queued = queued - 1
      else
        L.shot(string.format("b%04d", id))
        L.log("SHOWN " .. id .. " frame " .. n .. " text " .. printed)
        shown = shown + 1
      end
      state, since, fresh = "press", n, nil
    end
  elseif state == "press" then
    local step = (n - since) % 40 -- again when the press was missed
    if fresh then
      state, since = "wait", n
    elseif shown > 0 and items[queue[shown]].kind == "choice" then -- a menu opens with no row chosen
      if step <= 4 then pcsx2.set_input("down") elseif step >= 15 and step <= 19 then pcsx2.set_input("circle") end
    elseif step <= 4 then
      pcsx2.set_input("circle")
    end
  end
  if n - since > 900 then
    L.log("STUCK after " .. shown .. " items, frame " .. n)
    L.stop()
  end
end)
