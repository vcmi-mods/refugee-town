local Base = require("battleEvent/battleEvent")
local Script = setmetatable({}, {__index = Base})
Script.__index = Script

-- The rank limiter belongs on the bearer, not on the propagated aura.
-- Grant an ordinary native aura only after the rank-gated script is selected.
function Script:refresh(server, battle, unit)
    local key = "refugeeRankFear:" .. tostring(unit:unitID())
    local markerKey = key .. ":marker"
    local marker = unit:getBonuses({type = "FEARFUL"}):filter(function(b) return b:getStacking() == markerKey end)
    local active = unit:isAlive() and not unit:isClone()
    if active and marker:size() == 0 then
        local source = unit:getCreature():getJsonKey()
        server:addUnitBonus(battle, unit, {
            type = "FEARFUL", val = self.val, valueType = "AT_LEAST",
            duration = ENUM.BonusDuration.oneBattle,
            sourceType = ENUM.BonusSource.creatureAbility, sourceID = source,
            stacking = key, propagator = "BATTLE_WIDE",
            propagationUpdater = "BONUS_OWNER_UPDATER",
            limiters = { "OPPOSITE_SIDE", {type = "HAS_ANOTHER_BONUS_LIMITER", bonusType = "LIVING"} }
        }, true)
        server:addUnitBonus(battle, unit, {
            type = "FEARFUL", val = 0, valueType = "AT_LEAST", hidden = true,
            duration = ENUM.BonusDuration.oneBattle,
            sourceType = ENUM.BonusSource.creatureAbility, sourceID = source,
            stacking = markerKey
        }, true)
    elseif not active and marker:size() > 0 then
        -- The aura lives on the source but is visible on the opposite side.
        -- Fetch its descriptor there and remove it from this source only.
        for _, target in ipairs(battle:getUnitsIf(function(other) return true end)) do
            local matching = target:getBonuses({type = "FEARFUL"}):filter(function(b) return b:getStacking() == key end)
            if matching:size() > 0 then
                server:removeUnitBonuses(battle, unit, matching)
                server:removeUnitBonuses(battle, unit, marker)
                break
            end
        end
    end
end
function Script:onBattleSetup(server, battle, unit) self:refresh(server, battle, unit) end
function Script:onBattleStart(server, battle, unit) self:refresh(server, battle, unit) end
function Script:onRoundStart(server, battle, unit) self:refresh(server, battle, unit) end
function Script:onActionFinished(server, battle, unit) self:refresh(server, battle, unit) end
function Script:onDeath(server, battle, unit) self:refresh(server, battle, unit) end
return Script
