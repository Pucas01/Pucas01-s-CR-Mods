local Chain = {}

local TICK_RATE = 30
local MAX_DT = 0.1
local MIN_STEP = 0.001
local EPS = 1e-4
local MAX_JUMP_SQ = 6400
local DEG = math.pi / 180
local FOLLOW_CONE_SCALE = 0.7
local FOLLOW_BOOST = 0.2
local TWIST_LIMIT = 0.785398
local HALF_TURN_GUARD = 0.9999

local atan2 = math.atan2 or function(y, x)
	return math.atan(y, x)
end

local PARAMS = {
	length = 1,
	gravity = 2,
	follow = 3,
	carry = 4,
	drag = 5,
	cone = 6,
	side = 7,
	twistGain = 8,
	twistSpring = 9,
	twistDamp = 10,
}

local DEFAULT = { 0, 0, 0.08, 0.25, 0.35, 3, 3, 0.02, 0.05, 0.3 }

function Chain.new(length)
	local p = {}
	for i = 1, #DEFAULT do
		p[i] = DEFAULT[i]
	end
	p[PARAMS.length] = length
	return {
		par = p,
		ready = false,
		P = { 0, 0, 0 },
		Pp = { 0, 0, 0 },
		A = { 0, 0, 0 },
		loc = { 0, 0, 0 },
		X = { 1, 0, 0 },
		Y = { 0, 1, 0 },
		Z = { 0, 0, 1 },
		yaw = 0,
		twist = 0,
		twistVel = 0,
		k = 1,
		last = nil,
	}
end

function Chain.reset(c)
	c.ready = false
	c.last = nil
end

local function unit(x, y, z, fx, fy, fz)
	local l = math.sqrt(x * x + y * y + z * z)
	if l >= EPS then
		return x / l, y / l, z / l
	end
	return fx, fy, fz
end

local function readAxes(c, m)
	c.X[1], c.X[2], c.X[3] = unit(m[1], m[5], m[9], 1, 0, 0)
	c.Y[1], c.Y[2], c.Y[3] = unit(m[2], m[6], m[10], 0, 1, 0)
	c.Z[1], c.Z[2], c.Z[3] = unit(m[3], m[7], m[11], 0, 0, 1)
end

local function clampDirection(c)
	local par = c.par
	local X, Y, Z = c.X, c.Y, c.Z
	local nx, ny, nz = -Y[1], -Y[2], -Y[3]
	local dx, dy, dz = unit(c.P[1] - c.A[1], c.P[2] - c.A[2], c.P[3] - c.A[3], nx, ny, nz)

	local limit = par[PARAMS.cone] * DEG
	local cosL = math.cos(limit)
	local dot = dx * nx + dy * ny + dz * nz
	if dot < cosL then
		local px, py, pz = dx + Y[1] * dot, dy + Y[2] * dot, dz + Y[3] * dot
		px, py, pz = unit(px, py, pz, Z[1], Z[2], Z[3])
		local sinL = math.sin(limit)
		dx = cosL * nx + sinL * px
		dy = cosL * ny + sinL * py
		dz = cosL * nz + sinL * pz
	end

	local sinS = math.sin(par[PARAMS.side] * DEG)
	local dzp = dx * Z[1] + dy * Z[2] + dz * Z[3]
	if dzp < -sinS then
		local t = -sinS - dzp
		dx, dy, dz = unit(dx + t * Z[1], dy + t * Z[2], dz + t * Z[3], nx, ny, nz)
	end

	local len = par[PARAMS.length]
	c.P[1] = c.A[1] + len * dx
	c.P[2] = c.A[2] + len * dy
	c.P[3] = c.A[3] + len * dz

	local lx = dx * X[1] + dy * X[2] + dz * X[3]
	local ly = dx * Y[1] + dy * Y[2] + dz * Y[3]
	local lz = dx * Z[1] + dy * Z[2] + dz * Z[3]
	c.loc[1], c.loc[2], c.loc[3] = unit(lx, ly, lz, 0, 0, 0)
end

local function wrapAngle(a)
	while a > math.pi do
		a = a - 2 * math.pi
	end
	while a < -math.pi do
		a = a + 2 * math.pi
	end
	return a
end

local function step(c, m, k)
	local par = c.par
	readAxes(c, m)
	local ax, ay, az = m[4], m[8], m[12]
	local nx, ny, nz = -c.Y[1], -c.Y[2], -c.Y[3]
	local yaw = atan2(c.Z[1], c.Z[3])
	local len = par[PARAMS.length]

	if c.ready then
		local dax, day, daz = ax - c.A[1], ay - c.A[2], az - c.A[3]
		if dax * dax + day * day + daz * daz <= MAX_JUMP_SQ then
			local P, Pp, A = c.P, c.Pp, c.A
			local rx, ry, rz = P[1] - A[1], P[2] - A[2], P[3] - A[3]
			local follow = par[PARAMS.follow]
			local rl = math.sqrt(rx * rx + ry * ry + rz * rz)
			if rl >= EPS then
				local u = (rx * nx + ry * ny + rz * nz) / rl
				local cosL = math.cos(par[PARAMS.cone] * DEG)
				local cosL2 = math.cos(par[PARAMS.cone] * FOLLOW_CONE_SCALE * DEG)
				if u < cosL2 and cosL2 - cosL > EPS then
					follow = follow + ((cosL2 - u) * FOLLOW_BOOST) / (cosL2 - cosL)
				end
			end
			local carry, drag, grav = par[PARAMS.carry], par[PARAMS.drag], par[PARAMS.gravity]
			local vx, vy, vz = (P[1] - Pp[1]) / c.k, (P[2] - Pp[2]) / c.k, (P[3] - Pp[3]) / c.k
			local mx, my, mz = dax / k, day / k, daz / k
			local ox, oy, oz = P[1], P[2], P[3]
			Pp[1], Pp[2], Pp[3] = ox, oy, oz
			P[1] = ox + (vx + (((nx * len + A[1]) - ox) * follow - vx * carry - (vx - mx) * drag) * k) * k
			P[2] = oy + (vy + (((ny * len + A[2]) - oy) * follow - grav - vy * carry - (vy - my) * drag) * k) * k
			P[3] = oz + (vz + (((nz * len + A[3]) - oz) * follow - vz * carry - (vz - mz) * drag) * k) * k
			c.k = k
			A[1], A[2], A[3] = ax, ay, az
			clampDirection(c)

			local dang = wrapAngle(yaw - c.yaw)
			c.yaw = yaw
			local x = c.twist - dang * par[PARAMS.twistGain]
			local v = c.twistVel + (-x * par[PARAMS.twistSpring] - par[PARAMS.twistDamp] * c.twistVel) * k
			c.twistVel = v
			c.twist = v * k + x
			if c.twist > TWIST_LIMIT then
				c.twist = TWIST_LIMIT
				c.twistVel = 0
			elseif c.twist < -TWIST_LIMIT then
				c.twist = -TWIST_LIMIT
				c.twistVel = 0
			end
			return
		end
	end

	c.P[1], c.P[2], c.P[3] = nx * len + ax, ny * len + ay, nz * len + az
	c.Pp[1], c.Pp[2], c.Pp[3] = c.P[1], c.P[2], c.P[3]
	c.A[1], c.A[2], c.A[3] = ax, ay, az
	c.loc[1], c.loc[2], c.loc[3] = 0, 0, 0
	c.yaw = yaw
	c.twist = 0
	c.twistVel = 0
	c.k = 1
	c.ready = true
end

function Chain.update(c, m, now)
	if not c.ready then
		step(c, m, 1)
		c.last = now
		return
	end
	local k = math.min(math.max(now - (c.last or now), 0), MAX_DT) * TICK_RATE
	if k >= MIN_STEP then
		c.last = now
		step(c, m, k)
	end
end

function Chain.orientation(c, mathx)
	local x, y, z = c.loc[1], c.loc[2], c.loc[3]
	local r
	if y <= HALF_TURN_GUARD then
		local n = 1 / math.sqrt(x * x + (1 - y) * (1 - y) + z * z)
		local ax, ay, az = x * n, (1 - y) * n, -z * n
		r = {
			1 - 2 * ax * ax,
			-2 * ax * ay,
			2 * ax * az,
			0,
			2 * ax * ay,
			1 - 2 * (ax * ax + az * az),
			-2 * ay * az,
			0,
			2 * ax * az,
			2 * ay * az,
			1 - 2 * az * az,
			0,
		}
	else
		r = { 1, 0, 0, 0, 0, -1, 0, 0, 0, 0, -1, 0 }
	end
	return mathx.mul(r, mathx.rotY(c.twist / DEG))
end

return Chain
