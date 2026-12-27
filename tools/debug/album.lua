-- album.lua (with warp.lua, from the `album` state): every picture of the title menu's album is unlocked.
-- CgInit 0x1a1110 copies the 42 "seen" flags (one byte each, StaCgOpen sets them at 0x528ab2) to 0x1309308 when the album
-- opens; CgMainDraw and the circle button read the copy.
L.on_frame(function()
  for i = 0, 41 do pcsx2.write8(0x1309308 + i, 1) end
end)
