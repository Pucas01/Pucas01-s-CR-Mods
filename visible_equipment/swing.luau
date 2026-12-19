local Swing = {}

local STEP = 1 / 30
local MAX_STEPS = 3
local MAX_DT = 0.1
local MAX_TILT = 0x1800 * math.pi / 0x8000
local FLAME_DROP = 17
local SETTLE_DROP = 3
local MOMENTUM_KEEP = 0.9

local atan2 = math.atan2 or function(y, x)
	return math.atan(y, x)
end

local function clamp(v, lo, hi)
	if v < lo then
		return lo
	end
	if v > hi then
		return hi
	end
	return v
end

function Swing.new()
	return { flame = nil, momentum = { 0, 0, 0 }, last = nil, acc = 0 }
end

function Swing.reset(s)
	s.flame = nil
	s.momentum = { 0, 0, 0 }
	s.last = nil
	s.acc = 0
end

local function solve(s, j)
	local px, py, pz = j[4], j[8], j[12]
	local f, m = s.flame, s.momentum
	local sx = f[1] - px + m[1]
	local sy = f[2] - py + m[2] - SETTLE_DROP
	local sz = f[3] - pz + m[3]
	local yaw = atan2(j[3] + j[4], j[11] + j[12])
	local c, sn = math.cos(yaw), math.sin(yaw)
	local rx = c * sx - sn * sz
	local rz = sn * sx + c * sz
	return {
		px = px,
		py = py,
		pz = pz,
		yaw = yaw,
		pitch = clamp(atan2(-rz, -sy), -MAX_TILT, MAX_TILT),
		roll = clamp(atan2(rx, math.sqrt(sy * sy + rz * rz)), -MAX_TILT, MAX_TILT),
		scale = math.sqrt(j[1] * j[1] + j[5] * j[5] + j[9] * j[9]),
	}
end

local function rotation(pose)
	local cy, sy = math.cos(pose.yaw), math.sin(pose.yaw)
	local cp, sp = math.cos(pose.pitch), math.sin(pose.pitch)
	local cr, sr = math.cos(pose.roll), math.sin(pose.roll)
	return {
		cy * cr + sy * sp * sr,
		-cy * sr + sy * sp * cr,
		sy * cp,
		cp * sr,
		cp * cr,
		-sp,
		-sy * cr + cy * sp * sr,
		sy * sr + cy * sp * cr,
		cy * cp,
	}
end

local function commit(s, pose)
	local r = rotation(pose)
	local old = s.flame
	local fx = pose.px - FLAME_DROP * r[2]
	local fy = pose.py - FLAME_DROP * r[5]
	local fz = pose.pz - FLAME_DROP * r[8]
	s.momentum = {
		(fx - old[1]) * MOMENTUM_KEEP,
		(fy - old[2]) * MOMENTUM_KEEP,
		(fz - old[3]) * MOMENTUM_KEEP,
	}
	s.flame = { fx, fy, fz }
end

function Swing.joint(s, j, now)
	if not s.flame then
		s.flame = { j[4], j[8] - FLAME_DROP, j[12] }
		s.last = now
		s.acc = 0
	end
	local dt = clamp(now - (s.last or now), 0, MAX_DT)
	s.last = now
	s.acc = s.acc + dt
	local pose = solve(s, j)
	local steps = 0
	while s.acc >= STEP and steps < MAX_STEPS do
		s.acc = s.acc - STEP
		steps = steps + 1
		commit(s, pose)
		pose = solve(s, j)
	end
	if steps == MAX_STEPS then
		s.acc = 0
	end
	pose.pitch = -pose.pitch
	pose.roll = -pose.roll
	local r = rotation(pose)
	local k = pose.scale
	return {
		r[1] * k,
		r[2] * k,
		r[3] * k,
		pose.px,
		r[4] * k,
		r[5] * k,
		r[6] * k,
		pose.py,
		r[7] * k,
		r[8] * k,
		r[9] * k,
		pose.pz,
	}
end

return Swing
