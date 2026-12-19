local L = {}

L.JOINT_POD = 5
L.JOINT_WAIST = 16

L.ITEM_BOW = 0x43
L.ITEM_LANTERN = 0x48

L.ITEM_ARROWS_60 = 0x55
L.ITEM_ARROWS_100 = 0x56

local BOW_SCALE = 0.85
local BOW_ROT_X = 90
local BOW_ROT_Y = 56
local BOW_Y_WITH_SWORD = 4
local BOW_Y_NO_SWORD = 1

local QUIVER_X = 25
local QUIVER_Y = 5
local QUIVER_LEVEL_SCALE = { 1, 1.1, 1.1 }

local LANTERN_X = -1
local LANTERN_Y = 4.5
local LANTERN_Y_TUNIC = 5
local LANTERN_Z = 9

function L.quiverLevel(holds60, holds100)
	if holds100 then
		return 3
	end
	if holds60 then
		return 2
	end
	return 1
end

function L.bow(mirror, hasSword)
	local y = hasSword and BOW_Y_WITH_SWORD or BOW_Y_NO_SWORD
	if not mirror then
		return {
			joint = L.JOINT_POD,
			t = { 31, y, -16 },
			r = { BOW_ROT_X, BOW_ROT_Y, 0 },
			s = BOW_SCALE,
			locals = L.BOW_JOINTS,
		}
	end
	return {
		joint = L.JOINT_POD,
		t = { 27, y, -6 },
		r = { BOW_ROT_X, -BOW_ROT_Y, 0 },
		s = BOW_SCALE,
		locals = L.BOW_JOINTS,
	}
end

local QUIVER_CENTER = { { 0, 0, 0 }, { 0.4, 9.95, 1.05 }, { -0.25, 9.85, 1.8 } }
local QUIVER_BASE_SCALE = 0.73
local QUIVER_PLACEMENT = {
	{ t = { QUIVER_X, QUIVER_Y, 24 }, r = { 45, -95, 90 } },
	{ t = { QUIVER_X, QUIVER_Y, 23 }, r = { 0, -15, 135 } },
	{ t = { QUIVER_X, QUIVER_Y, 23 }, r = { 0, 120, 135 } },
}

function L.quiver(level)
	local scale = QUIVER_BASE_SCALE * QUIVER_LEVEL_SCALE[level]
	local c = QUIVER_CENTER[level]
	local shift = QUIVER_BASE_SCALE - scale
	local placed = QUIVER_PLACEMENT[level]
	return {
		joint = L.JOINT_WAIST,
		t = placed.t,
		r = placed.r,
		s = scale,
		pivot = { c[1] * shift, c[2] * shift, c[3] * shift },
	}
end

function L.lantern(wearingOrdonTunic)
	return {
		joint = L.JOINT_WAIST,
		t = { LANTERN_X, wearingOrdonTunic and LANTERN_Y_TUNIC or LANTERN_Y, LANTERN_Z },
		r = { -75, 62, 89 },
		s = 1,
	}
end

L.LANTERN_BODY_DROP = 13.1352024

L.QUIVER_ARCS = { "O_gD_quL1", "O_gD_quL2", "O_gD_quL3" }
L.QUIVER_RES = 3
L.LANTERN_ARC = "Kmdl"
L.LANTERN_RES = 6
L.BOW_CHAIN_LENGTH = 25
L.QUIVER_CHAIN_LENGTH = 20
L.BOW_ARC = "AlAnm"
L.BOW_RES = 0x314
L.BOW_JOINTS = {
	{ 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0 },
	{ -0.1993199, -0.9799345, 0, 0, 0.9799345, -0.1993199, 0, 11.5, 0, 0, 1, 0 },
	{ -0.3745197, -0.927219, 0, -7.506277, 0.927219, -0.3745197, 0, 48.40379, 0, 0, 1, 0 },
	{ -0.0001917476, 1, 0, -19.74273, -1, -0.0001917476, 0, 0.001516235, 0, 0, 1, 0 },
	{ -0.1994139, -0.9799154, 1.911856e-05, 0, -0.9799154, 0.1994139, 9.394821e-05, -11.5, -9.58738e-05, 0, -1, 0 },
	{
		-0.3746086,
		-0.9271831,
		1.911856e-05,
		-7.509136,
		-0.9271831,
		0.3746086,
		9.394821e-05,
		-48.39973,
		-9.426917e-05,
		1.746739e-05,
		-1,
		-0.003610228,
	},
	{
		-9.58747e-05,
		1,
		1.911856e-05,
		-19.74163,
		1,
		9.58729e-05,
		9.394821e-05,
		0.0003767605,
		9.394637e-05,
		1.912757e-05,
		-1,
		0.0007020082,
	},
}

return L
