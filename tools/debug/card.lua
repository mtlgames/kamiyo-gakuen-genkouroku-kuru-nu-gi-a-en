-- card.lua (with warp.lua, from the map state): POINT=n puts the cursor on the town map's point n, so circle opens the
-- location card of that point, and JIDAI=n sets the town's era (MapJidaiSet 0x1a13c0: 0 today, 1 Taisho, 2 ruined).
-- The card pictures are the cells of ETC_00113/00114/00119 (tools/signs.py CARD_CELLS), cell = point number.
L.on_frame(function()
  if JIDAI then pcsx2.write8(0x13091d8, JIDAI) end
  if POINT then pcsx2.write16(0x130c4c0, POINT) end
end)
