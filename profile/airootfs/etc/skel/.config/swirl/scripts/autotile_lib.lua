-- Pure helpers for Swirl column autotile (no compositor API).
-- Used by autotile.lua and unit tests.

local lib = {}

-- Default width when we intentionally set a column (open / lone / pair).
-- One column → full. Otherwise half. Mod+m toggles without using this.
function lib.column_width(n, index)
	if n < 1 or index < 1 or index > n then
		return nil
	end
	if n == 1 then
		return 1.0
	end
	return 0.5
end

function lib.column_widths(n)
	local widths = {}
	for i = 1, n do
		widths[i] = lib.column_width(n, i)
	end
	return widths
end

-- After a column is removed: expand a lone survivor; otherwise keep sizes.
-- Returns "expand_lone" | "preserve"
function lib.after_remove_action(n)
	if n == 1 then
		return "expand_lone"
	end
	return "preserve"
end

-- After a column is added (map / unfloat / move onto a shared desktop).
-- Alone → full. Onto a desktop that already has windows → half (and the
-- classic 1→2 case normalizes both to 50/50).
-- Returns "expand_lone" | "normalize_pair" | "size_new_half" | "none"
function lib.after_add_action(n)
	if n < 1 then
		return "none"
	end
	if n == 1 then
		return "expand_lone"
	end
	if n == 2 then
		return "normalize_pair"
	end
	return "size_new_half"
end

-- Drop one column id from a list (unmap still sees the dying column).
function lib.columns_except(columns, exclude_id)
	local out = {}
	if not columns then
		return out
	end
	for _, column in ipairs(columns) do
		if column ~= exclude_id then
			out[#out + 1] = column
		end
	end
	return out
end

-- Count entries in a view id list, ignoring exclude_view.
function lib.view_count(views, exclude_view)
	if not views then
		return 0
	end
	local n = 0
	for _, v in ipairs(views) do
		if v and v ~= exclude_view then
			n = n + 1
		end
	end
	return n
end

-- True when every workspace report is empty (after excluding a dying view).
function lib.any_windows_left(workspace_view_lists, exclude_view)
	if not workspace_view_lists then
		return false
	end
	for _, views in ipairs(workspace_view_lists) do
		if lib.view_count(views, exclude_view) > 0 then
			return true
		end
	end
	return false
end

function lib.should_go_home(workspace_view_lists, exclude_view)
	return not lib.any_windows_left(workspace_view_lists, exclude_view)
end

-- Parse "1", "1:●", "2:name" → number (nil if not numeric).
function lib.workspace_number_from_name(name)
	if type(name) ~= "string" then
		return nil
	end
	return tonumber(name:match("^(%d+)"))
end

-- Plan moves so occupied workspaces pack to 1..N with no leading gaps.
-- slots: { {num=2, count=3}, {num=4, count=1} } (empty slots optional).
-- returns { {from=2, to=1}, {from=4, to=2} } or {} when already compact.
function lib.compact_leading_plan(slots)
	if type(slots) ~= "table" then
		return {}
	end
	local occupied = {}
	for _, s in ipairs(slots) do
		local n = s and s.num
		local c = s and s.count or 0
		if type(n) == "number" and c > 0 then
			occupied[#occupied + 1] = n
		end
	end
	table.sort(occupied)
	local moves = {}
	for i, from in ipairs(occupied) do
		if from ~= i then
			moves[#moves + 1] = { from = from, to = i }
		end
	end
	return moves
end

-- Remap a focused workspace number through the same compact plan.
-- Empty focus below the first occupied workspace → 1 after compact.
function lib.compact_focus_remap(focus_num, slots)
	local occupied = {}
	for _, s in ipairs(slots or {}) do
		local n = s and s.num
		local c = s and s.count or 0
		if type(n) == "number" and c > 0 then
			occupied[#occupied + 1] = n
		end
	end
	table.sort(occupied)
	if #occupied == 0 then
		return 1
	end
	if type(focus_num) ~= "number" then
		return 1
	end
	for i, from in ipairs(occupied) do
		if from == focus_num then
			return i
		end
	end
	if focus_num < occupied[1] then
		return 1
	end
	return focus_num
end

-- Inner gap in px. Scroll insets every side, so two windows have twice this
-- between them. With frames on, every tiled window (including a lone one)
-- keeps the gap so rounded corners and borders stay visible.
-- enabled == false (Mod+Ctrl+g frames off) forces 0. nil or true keeps the gap.
-- view_count is unused; kept so callers/tests can keep the same signature.
lib.INNER_GAP = 8
-- Floating swirlbar frame (same radius / weight as window decorations).
lib.BAR_ID = "potato"
lib.BAR_BORDER = 2

function lib.inner_gap_px(view_count, enabled)
	if enabled == false then
		return 0
	end
	return lib.INNER_GAP
end

-- Floating rounded swirlbar whenever frames are on (Mod+Ctrl+g).
-- Independent of window count so the bar chrome does not retoggle on
-- open/close; swirlmenu follows the same bar gaps/border.
function lib.bar_frame_active(enabled)
	return enabled ~= false
end

-- top right bottom left. Bottom stays 0 so the window inner gap is the
-- only space under the bar.
function lib.bar_gaps_cmd(active)
	local id = lib.BAR_ID
	if active then
		local g = lib.INNER_GAP
		return string.format("bar %s gaps %d %d 0 %d", id, g, g, g)
	end
	return string.format("bar %s gaps 0", id)
end

function lib.bar_radius_cmd(active)
	local r = active and lib.INNER_GAP or 0
	return string.format("bar %s border_radius %d", lib.BAR_ID, r)
end

function lib.bar_border_cmd(active)
	local b = active and lib.BAR_BORDER or 0
	return string.format("bar %s border %d", lib.BAR_ID, b)
end

return lib
