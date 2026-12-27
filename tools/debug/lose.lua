-- lose.lua (with warp.lua and WEAK=1): the hero's four stats are 0, so his attack beats nobody and the first fight is lost
-- whatever enemies turn up. Party record: docs/re/debug.md.
L.on_frame(function()
  for off = 0x12, 0x18, 2 do pcsx2.write16(0x1308140 + off, 0) end
end)
