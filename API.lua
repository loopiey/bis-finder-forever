-- BiSFinder's public API for other addons (Tome of Forever shows it on item pages). Global BiSFinderAPI, read-only.
-- version 1: Rank(itemID), PlanSlot(itemID) (an item with a random suffix counts under its item ID). New functions keep the
-- number; changed behavior raises it.
local ADDON, BF = ...

local API = { version = 1 }
BiSFinderAPI = API

local SLOT_NAME = {}
for _, sd in ipairs(BF.SLOTS) do SLOT_NAME[sd.key] = sd.name end

-- the talent tree the plan is kept under for this character (the window may be showing another class)
local function ownSpecName()
  local data = BF.GEAR_WEIGHTS and BF.GEAR_WEIGHTS[BF.PlayerClass()]
  local specs = data and data.specs or {}
  local cdb = BF.cdb
  local i = (cdb and cdb.spec and specs[cdb.spec]) and cdb.spec or BF.DetectTree()
  local spec = i and specs[i]
  return spec and spec.name or "Leveling"
end

-- Where the item ranks for this character's talent tree, from the last ranking BiSFinder drew this session:
-- rank (1 = best), slot name ("Chest"), tree name ("Holy"). nil when it isn't in the top list, or BiSFinder hasn't
-- ranked for this character's class yet (open its window once).
function API.Rank(itemID)
  if type(itemID) ~= "number" or not BF.lastRank or BF.lastRankClass ~= BF.PlayerClass() then return nil end
  for _, sd in ipairs(BF.SLOTS) do
    local res = BF.lastRank[sd.key]
    for i, e in ipairs(res and res.top or {}) do
      if BF.BaseID(e.id) == itemID then return i, sd.name, BF.lastRankSpec end
    end
  end
  return nil
end

-- The slot name when the item is in this character's plan (for the talent tree in use), else nil.
function API.PlanSlot(itemID)
  local cdb = BF.cdb
  if type(itemID) ~= "number" or not cdb or not cdb.picks then return nil end
  for slotKey, list in pairs(cdb.picks[ownSpecName()] or {}) do
    for _, id in ipairs(list) do
      if BF.BaseID(id) == itemID then return SLOT_NAME[slotKey] or slotKey end
    end
  end
  return nil
end

---------------------------------------------------------------------------------------------------------------------
-- Tome of Forever (TOF), when installed: right-click an item to open its page there, shift-right-click to add it to its
-- Planner
---------------------------------------------------------------------------------------------------------------------
local function tof()
  local c = _G.TomeOfForever
  local api = type(c) == "table" and c.API
  if type(api) ~= "table" or (tonumber(api.version) or 0) < 1 then return nil end
  if api.IsReady and not api.IsReady() then return nil end
  return api
end

function BF.HasTOF() return tof() ~= nil end

-- true when TOF took the click
function BF.TOFClick(itemID, addToPlanner)
  local api = tof()
  if not api or type(itemID) ~= "number" then return false end
  if addToPlanner then
    if api.AddGoal(itemID, 1) then
      local _, link = ((C_Item and C_Item.GetItemInfo) or GetItemInfo)(itemID)
      BF.say((link or ("item " .. itemID)) .. " added to TOF's Planner.")
    end
  else
    api.OpenItem(itemID)
  end
  return true
end
