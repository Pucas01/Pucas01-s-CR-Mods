local M = {}

local DEG = math.pi / 180

function M.identity()
	return { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0 }
end

function M.mul(a, b)
	local o = {}
	for r = 0, 2 do
		for c = 0, 3 do
			local v = a[r * 4 + 1] * b[c + 1] + a[r * 4 + 2] * b[4 + c + 1] + a[r * 4 + 3] * b[8 + c + 1]
			if c == 3 then
				v = v + a[r * 4 + 4]
			end
			o[r * 4 + c + 1] = v
		end
	end
	return o
end

function M.trans(x, y, z)
	return { 1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z }
end

function M.scale(s)
	return { s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0 }
end

function M.rotX(deg)
	local c, s = math.cos(deg * DEG), math.sin(deg * DEG)
	return { 1, 0, 0, 0, 0, c, -s, 0, 0, s, c, 0 }
end

function M.rotY(deg)
	local c, s = math.cos(deg * DEG), math.sin(deg * DEG)
	return { c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, 0 }
end

function M.rotZ(deg)
	local c, s = math.cos(deg * DEG), math.sin(deg * DEG)
	return { c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0 }
end

function M.rotXYZ(x, y, z)
	return M.mul(M.mul(M.rotZ(z), M.rotY(y)), M.rotX(x))
end

function M.anchor(joint, placement, rotation)
	local t, r = placement.t, placement.r
	local m = M.mul(joint, M.trans(t[1], t[2], t[3]))
	return M.mul(m, rotation or M.rotXYZ(r[1], r[2], r[3]))
end

return M
