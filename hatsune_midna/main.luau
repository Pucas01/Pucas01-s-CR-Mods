--!nocheck
local Hook = require("Augment.Hook")
local N = require("Augment.Native")
local Mixin = require("Augment.Mixin")
local ActorClass = require("Courage.ActorClass")
local Model = require("Courage.Model")
local Log = require("Petrichor.Log")
local Data = require("rig_data")

local MIDNA_PROC_NAME = 255
local MP_SHADOW_MODEL = 1648
local MP_EYE_ANIMS = 2320
local EYE_OFFSET_X = 496
local EYE_OFFSET_Y = 500
local EYE_RANGE = 0.2
local EYE_YAW_DEGREES = 22.0
local EYE_PITCH_DEGREES = 14.0
local EYE_YAW_SIGN = 1.0
local EYE_PITCH_SIGN = 1.0
local MODEL_JOINTS = 29
local HEAD_JOINT = 4
local GRAVITY = 700.0
local DAMPING = 0.9
local STIFFNESS = 0.035
local MAX_STEP = 40.0
local RESET_JUMP = 120.0
local MIN_DT = 1 / 120
local MAX_DT = 1 / 20
local ITERATIONS = 3
local REFERENCE_RATE = 60

local function mulv(M, x, y, z)
    return M[1] * x + M[2] * y + M[3] * z + M[4],
        M[5] * x + M[6] * y + M[7] * z + M[8],
        M[9] * x + M[10] * y + M[11] * z + M[12]
end

local function rot9(M) return { M[1], M[2], M[3], M[5], M[6], M[7], M[9], M[10], M[11] } end

local function matrix3(r1, r2, r3) return { r1[1], r1[2], r1[3], r2[1], r2[2], r2[3], r3[1], r3[2], r3[3] } end

local function affine(R, x, y, z)
    local t = table.create(12)
    for row = 0, 2 do
        for col = 1, 3 do
            t[row * 4 + col] = R[row * 3 + col]
        end
    end
    t[4], t[8], t[12] = x, y, z
    return t
end

local function mul33(A, B)
    local o = table.create(9)
    for i = 0, 2 do
        for j = 0, 2 do
            o[i * 3 + j + 1] = A[i * 3 + 1] * B[j + 1] + A[i * 3 + 2] * B[3 + j + 1] + A[i * 3 + 3] * B[6 + j + 1]
        end
    end
    return o
end

local function inv33(R)
    local a, b, c, d, e, f, g, h, i = R[1], R[2], R[3], R[4], R[5], R[6], R[7], R[8], R[9]
    local det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    local k = 1 / det
    return matrix3(
        { (e * i - f * h) * k, (c * h - b * i) * k, (b * f - c * e) * k },
        { (f * g - d * i) * k, (a * i - c * g) * k, (c * d - a * f) * k },
        { (d * h - e * g) * k, (b * g - a * h) * k, (a * e - b * d) * k }
    )
end

local function mulAffine(A, B)
    local R = mul33(rot9(A), rot9(B))
    local tx, ty, tz = mulv(A, B[4], B[8], B[12])
    return affine(R, tx, ty, tz)
end

local function invAffine(M)
    local R = inv33(rot9(M))
    local tx = -(R[1] * M[4] + R[2] * M[8] + R[3] * M[12])
    local ty = -(R[4] * M[4] + R[5] * M[8] + R[6] * M[12])
    local tz = -(R[7] * M[4] + R[8] * M[8] + R[9] * M[12])
    return affine(R, tx, ty, tz)
end

local function arc(ux, uy, uz, vx, vy, vz)
    local c = ux * vx + uy * vy + uz * vz
    if c > 0.99999 then return { 1, 0, 0, 0, 1, 0, 0, 0, 1 } end
    local ax, ay, az
    if c < -0.99999 then
        if math.abs(ux) < 0.9 then
            ax, ay, az = 0, -uz, uy
        else
            ax, ay, az = uz, 0, -ux
        end
        local l = math.sqrt(ax * ax + ay * ay + az * az)
        ax, ay, az = ax / l, ay / l, az / l
        return matrix3(
            { 2 * ax * ax - 1, 2 * ax * ay, 2 * ax * az },
            { 2 * ay * ax, 2 * ay * ay - 1, 2 * ay * az },
            { 2 * az * ax, 2 * az * ay, 2 * az * az - 1 }
        )
    end
    ax, ay, az = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    local k = 1 / (1 + c)
    return matrix3(
        { 1 - (ay * ay + az * az) * k, -az + ax * ay * k, ay + ax * az * k },
        { az + ax * ay * k, 1 - (ax * ax + az * az) * k, -ax + ay * az * k },
        { -ay + ax * az * k, ax + ay * az * k, 1 - (ax * ax + ay * ay) * k }
    )
end

local function normalize(x, y, z)
    local l = math.sqrt(x * x + y * y + z * z)
    if l < 1e-6 then return 0, -1, 0 end
    return x / l, y / l, z / l
end

local function readMatrix(ptr)
    local t = table.create(12)
    for i = 0, 11 do
        t[i + 1] = N.read(ptr, i * 4, "f32")
    end
    return t
end

local function writeMatrix(ptr, t)
    for i = 0, 11 do
        N.write(ptr, i * 4, "f32", t[i + 1])
    end
end

local function buildRig(spec)
    local chains = {}
    for _, chain in ipairs(spec.chains) do
        local count = #chain.joints
        local lengths = {}
        for k = 2, count do
            local a, b = chain.bind[k - 1], chain.bind[k]
            local dx, dy, dz = b[4] - a[4], b[8] - a[8], b[12] - a[12]
            lengths[k] = math.sqrt(dx * dx + dy * dy + dz * dz)
        end
        chains[#chains + 1] = { joints = chain.joints, bind = chain.bind, count = count, lengths = lengths }
    end
    return { chains = chains, headInverse = invAffine(spec.head), lastClock = nil }
end

local impRig = buildRig(Data)

local function clamp(v, lo, hi) return math.max(lo, math.min(hi, v)) end

local function gazeRotation(yaw, pitch)
    local cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    local Ry = { cy, 0, sy, 0, 1, 0, -sy, 0, cy }
    local Rp = { 1, 0, 0, 0, cp, -sp, 0, sp, cp }
    return mul33(Ry, Rp)
end

local function readGaze(this)
    local anim = Mixin.read(this, MP_EYE_ANIMS, "ptr")
    if not anim then return 0, 0 end
    local ox = N.read(anim, EYE_OFFSET_X, "f32")
    local oy = N.read(anim, EYE_OFFSET_Y, "f32")
    return clamp(-ox / EYE_RANGE, -1, 1), clamp(oy / EYE_RANGE, -1, 1)
end

local function writeEyes(model, follow, gx, gy)
    local yaw = math.rad(EYE_YAW_DEGREES) * gx * EYE_YAW_SIGN
    local pitch = math.rad(EYE_PITCH_DEGREES) * gy * EYE_PITCH_SIGN
    local Rw = gazeRotation(yaw, pitch)
    for _, eye in ipairs(Data.eyes) do
        local B = eye.bind
        local R = mul33(mul33(rot9(follow), Rw), rot9(B))
        local x, y, z = mulv(follow, B[4], B[8], B[12])
        writeMatrix(Model.joint_mtx(model, eye.joint), affine(R, x, y, z))
    end
end

local function restPose(chain, follow)
    local rest = {}
    for k = 1, chain.count do
        local B = chain.bind[k]
        local x, y, z = mulv(follow, B[4], B[8], B[12])
        rest[k] = { x, y, z, mul33(rot9(follow), rot9(B)) }
    end
    return rest
end

local function resetChain(chain, rest)
    chain.P, chain.Pp = {}, {}
    for k = 1, chain.count do
        chain.P[k] = { rest[k][1], rest[k][2], rest[k][3] }
        chain.Pp[k] = { rest[k][1], rest[k][2], rest[k][3] }
    end
end

local function stepChain(chain, rest, dt, scale)
    local P, Pp = chain.P, chain.Pp
    local damp = DAMPING ^ (dt * REFERENCE_RATE)
    local spring = 1 - (1 - STIFFNESS) ^ (dt * REFERENCE_RATE)
    for k = 2, chain.count do
        local p, pv = P[k], Pp[k]
        local nx = p[1] + (p[1] - pv[1]) * damp
        local ny = p[2] + (p[2] - pv[2]) * damp - GRAVITY * scale * dt * dt
        local nz = p[3] + (p[3] - pv[3]) * damp
        nx, ny, nz = nx + (rest[k][1] - nx) * spring, ny + (rest[k][2] - ny) * spring, nz + (rest[k][3] - nz) * spring
        local dx, dy, dz = nx - p[1], ny - p[2], nz - p[3]
        local dl = math.sqrt(dx * dx + dy * dy + dz * dz)
        local limit = MAX_STEP * scale
        if dl > limit then
            local f = limit / dl
            nx, ny, nz = p[1] + dx * f, p[2] + dy * f, p[3] + dz * f
        end
        Pp[k] = { p[1], p[2], p[3] }
        P[k] = { nx, ny, nz }
    end
    P[1] = { rest[1][1], rest[1][2], rest[1][3] }
    Pp[1] = { rest[1][1], rest[1][2], rest[1][3] }
    for _ = 1, ITERATIONS do
        for k = 2, chain.count do
            local a, b = P[k - 1], P[k]
            local dx, dy, dz = b[1] - a[1], b[2] - a[2], b[3] - a[3]
            local l = math.sqrt(dx * dx + dy * dy + dz * dz)
            if l > 1e-5 then
                local diff = (l - chain.lengths[k] * scale) / l
                if k == 2 then
                    b[1], b[2], b[3] = b[1] - dx * diff, b[2] - dy * diff, b[3] - dz * diff
                else
                    local h = 0.5 * diff
                    a[1], a[2], a[3] = a[1] + dx * h, a[2] + dy * h, a[3] + dz * h
                    b[1], b[2], b[3] = b[1] - dx * h, b[2] - dy * h, b[3] - dz * h
                end
            end
        end
    end
end

local function writeChain(chain, rest, model)
    local P = chain.P
    local swings = {}
    for k = 1, chain.count - 1 do
        local d0x, d0y, d0z =
            normalize(rest[k + 1][1] - rest[k][1], rest[k + 1][2] - rest[k][2], rest[k + 1][3] - rest[k][3])
        local dx, dy, dz = normalize(P[k + 1][1] - P[k][1], P[k + 1][2] - P[k][2], P[k + 1][3] - P[k][3])
        swings[k] = arc(d0x, d0y, d0z, dx, dy, dz)
    end
    swings[chain.count] = swings[chain.count - 1]
    for k = 1, chain.count do
        local R = mul33(swings[k], rest[k][4])
        writeMatrix(Model.joint_mtx(model, chain.joints[k]), affine(R, P[k][1], P[k][2], P[k][3]))
    end
end

local function simulateChains(rig, model)
    local now = os.clock()
    local dt = rig.lastClock and math.min(MAX_DT, math.max(MIN_DT, now - rig.lastClock)) or MIN_DT
    rig.lastClock = now
    local head = readMatrix(Model.joint_mtx(model, HEAD_JOINT))
    local follow = mulAffine(head, rig.headInverse)
    local scale = math.sqrt(follow[1] * follow[1] + follow[5] * follow[5] + follow[9] * follow[9])
    for _, chain in ipairs(rig.chains) do
        local rest = restPose(chain, follow)
        if chain.P then
            local dx, dy, dz = rest[1][1] - chain.P[1][1], rest[1][2] - chain.P[1][2], rest[1][3] - chain.P[1][3]
            local p2 = chain.P[2]
            if
                dx * dx + dy * dy + dz * dz > (RESET_JUMP * scale) ^ 2
                or p2[1] ~= p2[1]
                or p2[2] ~= p2[2]
                or p2[3] ~= p2[3]
            then
                chain.P = nil
            end
        end
        if not chain.P then resetChain(chain, rest) end
        stepChain(chain, rest, dt, scale)
        writeChain(chain, rest, model)
    end
    return follow
end

local function simulate(model, this)
    local follow = simulateChains(impRig, model)
    local gx, gy = readGaze(this)
    writeEyes(model, follow, gx, gy)
    Model.recalc(model)
end

local failures = 0

local function reportFailure(label, err)
    failures = failures + 1
    if failures == 1 or failures % 300 == 0 then
        Log.err("hatsune_midna", label .. " failed (" .. failures .. "x): " .. tostring(err))
    end
end

local function onBodyPartMatrix()
    local ok, err = pcall(function()
        local this = ActorClass.find_any_name(MIDNA_PROC_NAME)
        if not this then return end
        local model = Mixin.read(this, MP_SHADOW_MODEL, "ptr")
        if not model or Model.joint_count(model) ~= MODEL_JOINTS then return end
        simulate(model, this)
    end)
    if not ok then reportFailure("twintail physics", err) end
end

local okHook, errHook = pcall(function() Hook.daMidna_c_setBodyPartMatrix:before(onBodyPartMatrix) end)
if not okHook then Log.warn("hatsune_midna", "twintail physics hook unavailable: " .. tostring(errHook)) end

local Mod = {}
Mod.__index = Mod
function Mod.new() return setmetatable({}, Mod) end
function Mod:tick() end
function Mod:shutdown() end
return Mod
