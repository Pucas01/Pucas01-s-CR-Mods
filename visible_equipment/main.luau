--!nocheck
local Hook = require("Augment.Hook")
local Native = require("Augment.Native")
local Mixin = require("Augment.Mixin")
local Player = require("Courage.Player")
local Model = require("Courage.Model")
local UI = require("Courage.UI")
local Events = require("Petrichor.Events")
local Storage = require("Petrichor.Storage")
local Log = require("Petrichor.Log")
local MathX = require("mathx")
local Layout = require("layout")
local Chain = require("chain")
local Swing = require("swing")

local MOD_ID = "visible_equipment"

local FLAG_WOLF = 8192
local FLAG_LANTERN_LIT = 32
local MIN_JOINTS = 17
local OWNERSHIP_INTERVAL = 1.0
local FLAGS_INTERVAL = 0.25
local PROFILE_INTERVAL = 20.0
local RETRY_INTERVAL = 5.0
local FROM_RES_DEFAULT_FLAGS = 0x80000
local DEG_TO_S16 = 65536 / 360
local MAT_FLOATS = 12
local FLOAT_BYTES = 4
local QUIVER_SHAPES_FULL = 3
local QUIVER_SHAPES_EMPTY = 1

local DEFAULTS = {
	enabled = true,
	bow = true,
	quiver = true,
	lantern = true,
	mirrorBow = true,
	quiverType = 0,
}

local Mod = {}
Mod.__index = Mod
local initialized = false

local settings = {}
local equipped = 0
local lanternLit = false
local statePoll = 0
local changing = false
local STATE_POLL_FRAMES = 6
local owns = { bow = false, lantern = false, arrows60 = false, arrows100 = false }
local ownsCheckedAt = -100
local bow = nil
local bowRetryAt = 0
local quiver = nil
local quiverLevel = 0
local quiverShown = nil
local arrowsEmpty = false
local quiverRetryAt = 0
local lantern = nil
local lanternRetryAt = 0
local bowChain = Chain.new(Layout.BOW_CHAIN_LENGTH)
local quiverChain = Chain.new(Layout.QUIVER_CHAIN_LENGTH)
local pushState
local lanternSwing = Swing.new()
local warned = {}

local function warnOnce(tag, message)
	if warned[tag] then
		return
	end
	warned[tag] = true
	Log.warn(MOD_ID, tag .. ": " .. tostring(message))
end

local function hasBit(value, bit)
	return math.floor(value / bit) % 2 == 1
end

local function readMtx(ptr)
	local m = {}
	for k = 1, MAT_FLOATS do
		m[k] = Native.read(ptr, (k - 1) * FLOAT_BYTES, "f32")
	end
	return m
end

local function writeMtx(ptr, m)
	for k = 1, MAT_FLOATS do
		Native.write(ptr, (k - 1) * FLOAT_BYTES, "f32", m[k])
	end
end

local function loadSettings()
	settings = {}
	for key, value in pairs(DEFAULTS) do
		settings[key] = value
	end
	local saved = Storage.retrieve("settings")
	if type(saved) == "table" then
		for key, value in pairs(DEFAULTS) do
			if type(saved[key]) == type(value) then
				settings[key] = saved[key]
			end
		end
	end
end

local function saveSettings()
	Storage.store("settings", settings)
	Storage.save()
end

local function call(symbol, kinds, values)
	local ok, result = pcall(Mixin.call, symbol, kinds, values)
	if ok then
		return result
	end
	warnOnce(symbol, result)
	return nil
end

local function ownsItem(itemNo)
	local result = call("dComIfGp_checkItemGet", { "u8", "i32" }, { itemNo, 0 })
	return result ~= nil and result ~= 0
end

local OWNERSHIP_ITEMS = {
	{ "bow", Layout.ITEM_BOW },
	{ "lantern", Layout.ITEM_LANTERN },
	{ "arrows60", Layout.ITEM_ARROWS_60 },
	{ "arrows100", Layout.ITEM_ARROWS_100 },
}
local ownsCursor = 0

local function refreshOwnership(now)
	if now - ownsCheckedAt < OWNERSHIP_INTERVAL then
		return
	end
	ownsCheckedAt = now
	ownsCursor = ownsCursor % #OWNERSHIP_ITEMS + 1
	local entry = OWNERSHIP_ITEMS[ownsCursor]
	owns[entry[1]] = ownsItem(entry[2])
end

local function currentQuiverLevel()
	if settings.quiverType >= 1 and settings.quiverType <= 3 then
		return settings.quiverType
	end
	return Layout.quiverLevel(owns.arrows60, owns.arrows100)
end

local function releaseQuiver()
	if quiverLevel > 0 then
		Model.arc_release(Layout.QUIVER_ARCS[quiverLevel])
	end
	quiver = nil
	quiverLevel = 0
	quiverShown = nil
end

local ITEM_GET_SYMBOL = "_ZNK17dSv_player_item_c7getItemEib"
local RECORD_FROM_ITEM = 80
local itemTable = nil
local itemHookId = nil
local itemHookDone = false

local function captureItemTable()
	if itemTable or itemHookId or itemHookDone then
		return
	end
	local ok, id = pcall(Native.register, ITEM_GET_SYMBOL, "before", function(raw)
		if not itemTable and raw.self then
			itemTable = raw.self
		end
		return raw.cancelled
	end)
	if ok and id then
		itemHookId = id
	else
		itemHookDone = true
		warnOnce("arrows", "could not hook the item table: " .. tostring(id))
	end
end

local function readArrowCount()
	if not itemTable then
		captureItemTable()
		return nil
	end
	if itemHookId then
		pcall(Native.unregister, itemHookId)
		itemHookId = nil
		itemHookDone = true
	end
	local ok, count = pcall(Native.read, itemTable, RECORD_FROM_ITEM, "u8")
	if ok and type(count) == "number" then
		return count
	end
	return nil
end

local function applyQuiverContents(model)
	if quiverShown == arrowsEmpty then
		return
	end
	local ok = pcall(Model.set_shape_mask, model, arrowsEmpty and QUIVER_SHAPES_EMPTY or QUIVER_SHAPES_FULL, 0)
	if ok then
		quiverShown = arrowsEmpty
	end
end

local function releaseAll()
	Chain.reset(bowChain)
	Chain.reset(quiverChain)
	Swing.reset(lanternSwing)
	releaseQuiver()
	if bow then
		Model.arc_release(Layout.BOW_ARC)
	end
	if lantern then
		Model.arc_release(Layout.LANTERN_ARC)
	end
	bow = nil
	lantern = nil
	bowRetryAt = 0
	quiverRetryAt = 0
	lanternRetryAt = 0
end

local function ensureBow(now)
	if bow or now < bowRetryAt then
		return bow
	end
	if not Model.arc_request(Layout.BOW_ARC) then
		return nil
	end
	local ok, loaded = pcall(Model.from_res, Layout.BOW_ARC, Layout.BOW_RES, 0, 0)
	bow = ok and loaded or nil
	if not bow then
		bowRetryAt = now + RETRY_INTERVAL
		warnOnce("bow", "could not load the bow model")
	end
	return bow
end

local function ensureQuiver(now)
	local level = currentQuiverLevel()
	if level ~= quiverLevel then
		releaseQuiver()
	end
	if quiver or now < quiverRetryAt then
		return quiver
	end
	local arc = Layout.QUIVER_ARCS[level]
	if not Model.arc_request(arc) then
		return nil
	end
	local ok, loaded = pcall(Model.from_res, arc, Layout.QUIVER_RES, FROM_RES_DEFAULT_FLAGS, 0)
	if ok and loaded then
		quiver = loaded
		quiverLevel = level
	else
		quiverRetryAt = now + RETRY_INTERVAL
		warnOnce("quiver", "could not load " .. arc)
	end
	return quiver
end

local function ensureLantern(now)
	if lantern or now < lanternRetryAt then
		return lantern
	end
	if not Model.arc_request(Layout.LANTERN_ARC) then
		return nil
	end
	local ok, loaded = pcall(Model.from_res, Layout.LANTERN_ARC, Layout.LANTERN_RES, 0, 0)
	if ok and loaded then
		lantern = loaded
	else
		lanternRetryAt = now + RETRY_INTERVAL
		warnOnce("lantern", "could not load the lantern model")
	end
	return lantern
end

local function toS16(deg)
	local v = deg * DEG_TO_S16
	return v >= 0 and math.floor(v) or math.ceil(v)
end

local engineRotations = {}
local engineRotationFailed = false

local function engineRotation(model, r)
	if engineRotationFailed then
		return nil
	end
	local key = r[1] .. "," .. r[2] .. "," .. r[3]
	local cached = engineRotations[key]
	if cached then
		return cached
	end
	local ptr = Model.base_mtx(model)
	writeMtx(ptr, MathX.identity())
	local ok, err = pcall(
		Mixin.call,
		"mDoMtx_XYZrotM",
		{ "ptr", "i32", "i32", "i32" },
		{ ptr, toS16(r[1]), toS16(r[2]), toS16(r[3]) }
	)
	if not ok then
		engineRotationFailed = true
		warnOnce("mDoMtx_XYZrotM", err)
		return nil
	end
	cached = readMtx(ptr)
	engineRotations[key] = cached
	return cached
end

local function drawAt(actor, body, model, placement, chain, swing, now)
	local joint = readMtx(Model.joint_mtx(body, placement.joint))
	local rotation = placement.matrix or engineRotation(model, placement.r)
	local anchor = MathX.anchor(joint, placement, rotation)
	if chain then
		Chain.update(chain, anchor, now)
		anchor = MathX.mul(anchor, Chain.orientation(chain, MathX))
	end
	if placement.pivot then
		anchor = MathX.mul(anchor, MathX.trans(placement.pivot[1], placement.pivot[2], placement.pivot[3]))
	end
	local world = MathX.mul(anchor, MathX.scale(placement.s))
	writeMtx(Model.base_mtx(model), world)
	for j = 0, Model.joint_count(model) - 1 do
		local jointLocal = placement.locals and placement.locals[j + 1]
		writeMtx(Model.joint_mtx(model, j), jointLocal and MathX.mul(world, jointLocal) or world)
	end
	if swing and Model.joint_count(model) > 1 then
		local body1 = MathX.mul(world, MathX.trans(0, -Layout.LANTERN_BODY_DROP, 0))
		writeMtx(Model.joint_mtx(model, 1), Swing.joint(swing, body1, now))
	end
	Model.recalc(model)
	Model.draw(actor, model)
end

local wolf = false
local flagsCheckedAt = -100
local profile = { frames = 0, total = 0, worst = 0, ownership = 0, since = 0 }

local function releaseLantern()
	if lantern then
		Model.arc_release(Layout.LANTERN_ARC)
		lantern = nil
		lanternRetryAt = 0
		Swing.reset(lanternSwing)
	end
end

local function drawEquipment()
	if not settings.enabled or changing then
		return
	end
	local actor = Player.actor()
	if not actor then
		return
	end
	local now = os.clock()
	if now - flagsCheckedAt >= FLAGS_INTERVAL then
		flagsCheckedAt = now
		local linkFlags = Model.link_flags()
		wolf = hasBit(linkFlags, FLAG_WOLF)
		lanternLit = hasBit(linkFlags, FLAG_LANTERN_LIT)
		local arrows = readArrowCount()
		if arrows ~= nil then
			arrowsEmpty = arrows == 0
		end
		if lanternLit then
			Swing.reset(lanternSwing)
		end
	end
	if wolf then
		return
	end
	local body = Model.of_actor(actor)
	if not body or Model.joint_count(body) < MIN_JOINTS then
		return
	end
	local ownershipStart = os.clock()
	refreshOwnership(now)
	local ownershipCost = os.clock() - ownershipStart
	if ownershipCost > profile.ownership then
		profile.ownership = ownershipCost
	end

	if settings.bow and owns.bow and equipped ~= Layout.ITEM_BOW then
		local model = ensureBow(now)
		if model then
			drawAt(actor, body, model, Layout.bow(settings.mirrorBow, true), bowChain, nil, now)
		end
	end
	if settings.quiver and owns.bow then
		local model = ensureQuiver(now)
		if model then
			applyQuiverContents(model)
			drawAt(actor, body, model, Layout.quiver(quiverLevel), quiverChain, nil, now)
		end
	end
	if settings.lantern and owns.lantern and equipped ~= Layout.ITEM_LANTERN and not lanternLit then
		local model = ensureLantern(now)
		if model then
			drawAt(actor, body, model, Layout.lantern(false), nil, lanternSwing, now)
		end
	end
end

local function timedDraw()
	local start = os.clock()
	drawEquipment()
	local cost = os.clock() - start
	profile.frames = profile.frames + 1
	profile.total = profile.total + cost
	if cost > profile.worst then
		profile.worst = cost
	end
	if start - profile.since >= PROFILE_INTERVAL then
		if profile.frames > 0 then
			Log.info(
				MOD_ID,
				string.format(
					"draw avg %.3f ms worst %.3f ms ownership worst %.3f ms over %d frames",
					profile.total / profile.frames * 1000,
					profile.worst * 1000,
					profile.ownership * 1000,
					profile.frames
				)
			)
		end
		profile.frames = 0
		profile.total = 0
		profile.worst = 0
		profile.ownership = 0
		profile.since = start
	end
end

local function onFormChange(ctx)
	local ok, timer = pcall(function()
		return ctx.self.mClothesChangeWaitTimer
	end)
	changing = ok and (tonumber(timer) or 0) ~= 0
	if changing then
		releaseLantern()
	end
end

Hook.daAlink_c_execute:before(onFormChange)

local okStatus, errStatus = pcall(function()
	Hook.daAlink_c_statusWindowExecute:before(onFormChange)
end)
if not okStatus then
	warnOnce("status", "could not hook the status window: " .. tostring(errStatus))
end

Hook.daAlink_c_execute:after(function(ctx)
	statePoll = statePoll + 1
	if statePoll < STATE_POLL_FRAMES then
		return
	end
	statePoll = 0
	local self = ctx.self
	local ok, value = pcall(function()
		return self.mEquipItem
	end)
	value = ok and tonumber(value) or nil
	if value then
		equipped = value
	end
end)

Hook.daAlink_c_draw:after(function()
	local ok, err = pcall(timedDraw)
	if not ok then
		warnOnce("draw", err)
	end
end)

local OPTION_KEYS = { "enabled", "bow", "quiver", "lantern", "mirrorBow", "quiverType" }

pushState = function()
	local state = {}
	for _, key in ipairs(OPTION_KEYS) do
		state[key] = settings[key]
	end
	UI.setState(MOD_ID, state)
end

local function setOption(data)
	if type(data) ~= "table" then
		return
	end
	local key, value = data.key, data.value
	local current = settings[key]
	if current == nil or type(value) ~= type(current) then
		return
	end
	if key == "quiverType" then
		value = math.floor(value)
		if value < 0 or value > 3 then
			return
		end
	end
	settings[key] = value
	saveSettings()
	pushState()
end

local function setup()
	loadSettings()
	pushState()
	Events.on(MOD_ID .. ":setOption", setOption)
	Events.on("scene_unload", releaseAll)
	Log.info(MOD_ID, "Visible Equipment ready")
end

function Mod.new()
	return setmetatable({}, Mod)
end

function Mod:tick()
	if initialized then
		return
	end
	initialized = true
	local ok, err = pcall(setup)
	if not ok then
		Log.warn(MOD_ID, "setup failed: " .. tostring(err))
	end
end

function Mod:shutdown()
	releaseAll()
end

return Mod
