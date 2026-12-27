-- Swirl / scroll: niri-like column auto-tile
--
-- One column full width. A second opens at half and the first goes to half.
-- Further windows open at half without resetting sizes you set with Mod+m.
-- Closing a window keeps the others' widths; a lone survivor goes full again.
-- Moving onto a desktop that already has windows sizes the arrival like a
-- new window (50%; 1→2 makes both half). Landing alone stays/goes full.
-- Mod+m toggles 100% ↔ 50%. Closing keeps survivors. Closing the last
-- window on a workspace leaves it for the nearest workspace that still
-- has windows, so the empty one is removed. Closing the last window
-- anywhere → workspace number 1. A workspace you open yourself and
-- leave empty on purpose stays until you leave it.
--
-- set_size uses OPERATION_RESIZE which blocks maximize_if_single, so we set
-- 1.0 ourselves when a single column remains. On unmap the dying column is
-- still in the tree — exclude it before sizing.

local function script_dir()
	local src = debug.getinfo(1, "S").source
	if src:sub(1, 1) == "@" then
		return src:sub(2):match("(.*/)") or "./"
	end
	return "./"
end

local lib = dofile(script_dir() .. "autotile_lib.lua")
local view_workspace = {}

local function first_view(container)
	if not container then
		return nil
	end
	local views = scroll.container_get_views(container)
	return views and views[1] or nil
end

local function column_of(container)
	if not container then
		return nil
	end
	return scroll.container_get_parent(container) or container
end

local function set_width(container, fraction)
	local view = first_view(container)
	if view then
		scroll.command(view, "set_size h " .. tostring(fraction))
	end
end

local function tiling_columns(workspace, exclude_column_id)
	return lib.columns_except(scroll.workspace_get_tiling(workspace), exclude_column_id)
end

local function apply_add(columns, new_column)
	local action = lib.after_add_action(#columns)
	if action == "expand_lone" then
		set_width(columns[1], 1.0)
	elseif action == "normalize_pair" then
		set_width(columns[1], 0.5)
		set_width(columns[2], 0.5)
	elseif action == "size_new_half" and new_column then
		set_width(new_column, 0.5)
	end
end

local function apply_remove(columns)
	if lib.after_remove_action(#columns) == "expand_lone" then
		set_width(columns[1], 1.0)
	end
end

local function after_add(workspace, new_column)
	if not workspace then
		return
	end
	apply_add(tiling_columns(workspace, nil), new_column)
end

local function after_remove(workspace, exclude_column_id)
	if not workspace then
		return
	end
	apply_remove(tiling_columns(workspace, exclude_column_id))
end

-- Config reload / unknown source: only ensure lone columns are full.
local function expand_lone_everywhere()
	for _, output in ipairs(scroll.root_get_outputs() or {}) do
		for _, ws in ipairs(scroll.output_get_workspaces(output) or {}) do
			apply_remove(tiling_columns(ws, nil))
		end
	end
end

local function remember(view, workspace)
	if view and workspace then
		view_workspace[view] = workspace
	end
end

local function workspace_view_lists()
	local lists = {}
	for _, output in ipairs(scroll.root_get_outputs() or {}) do
		for _, ws in ipairs(scroll.output_get_workspaces(output) or {}) do
			local views = {}
			for _, column in ipairs(scroll.workspace_get_tiling(ws) or {}) do
				for _, v in ipairs(scroll.container_get_views(column) or {}) do
					views[#views + 1] = v
				end
			end
			for _, con in ipairs(scroll.workspace_get_floating(ws) or {}) do
				if not scroll.container_get_sticky(con) then
					for _, v in ipairs(scroll.container_get_views(con) or {}) do
						views[#views + 1] = v
					end
				end
			end
			lists[#lists + 1] = views
		end
	end
	return lists
end

local function container_has_view(container, exclude_view)
	if not container or scroll.container_get_sticky(container) then
		return false
	end
	for _, v in ipairs(scroll.container_get_views(container) or {}) do
		if v and v ~= exclude_view then
			return true
		end
	end
	return false
end

local function workspace_occupied(workspace, exclude_view)
	if not workspace then
		return false
	end
	for _, column in ipairs(scroll.workspace_get_tiling(workspace) or {}) do
		if container_has_view(column, exclude_view) then
			return true
		end
	end
	for _, con in ipairs(scroll.workspace_get_floating(workspace) or {}) do
		if container_has_view(con, exclude_view) then
			return true
		end
	end
	return false
end

local leaving_empty = false
local leave_ping_pending = false

local function switch_to_workspace(workspace)
	local name = scroll.workspace_get_name(workspace)
	local num = lib.workspace_number(name)
	if num then
		scroll.command(nil, "workspace number " .. tostring(num))
	elseif name then
		scroll.command(nil, 'workspace "' .. name .. '"')
	end
end

-- A focused workspace that just lost its last window is kept by the
-- compositor. Switch to the nearest workspace that still has windows so
-- the empty one can be destroyed. Do not bounce off a workspace the user
-- opened empty on purpose: this runs only after a close or a move.
local function leave_empty_if_needed(exclude_view)
	if leaving_empty then
		return
	end
	if lib.should_go_home(workspace_view_lists(), exclude_view) then
		leaving_empty = true
		scroll.command(nil, "workspace number 1")
		leaving_empty = false
		return
	end
	local focused = scroll.focused_workspace()
	if not focused or workspace_occupied(focused, exclude_view) then
		return
	end
	local output = scroll.workspace_get_output(focused)
	if not output then
		return
	end
	local workspaces = scroll.output_get_workspaces(output) or {}
	local occupied = {}
	local empty_index = nil
	for i, ws in ipairs(workspaces) do
		occupied[i] = workspace_occupied(ws, exclude_view)
		if ws == focused then
			empty_index = i
		end
	end
	local target_index = lib.nearest_occupied_index(occupied, empty_index)
	if not target_index then
		return
	end
	leaving_empty = true
	switch_to_workspace(workspaces[target_index])
	leaving_empty = false
end

local function find_any_view()
	for _, output in ipairs(scroll.root_get_outputs() or {}) do
		for _, ws in ipairs(scroll.output_get_workspaces(output) or {}) do
			for _, column in ipairs(scroll.workspace_get_tiling(ws) or {}) do
				for _, v in ipairs(scroll.container_get_views(column) or {}) do
					if v then
						return v
					end
				end
			end
			for _, con in ipairs(scroll.workspace_get_floating(ws) or {}) do
				for _, v in ipairs(scroll.container_get_views(con) or {}) do
					if v then
						return v
					end
				end
			end
		end
	end
	return nil
end

-- A move command restores focus to the source workspace after the Lua
-- callback, so leaving immediately would be undone. Ping after the command
-- by marking another window, which re-enters this script.
local function schedule_leave_empty()
	if leave_ping_pending then
		return
	end
	leave_ping_pending = true
	local view = find_any_view()
	if not view then
		scroll.exec_process("sleep 0.05; swaymsg 'workspace number 1' >/dev/null 2>&1")
		return
	end
	scroll.exec_process(string.format(
		"sleep 0.05; swaymsg '[con_id=%d] mark --toggle __spo_leave_empty' >/dev/null 2>&1",
		view
	))
end

-- Window gap on the focused workspace whenever frames are on (including a
-- single tiled window). Bar chrome and hide_edge_borders are owned by
-- frame.sh so a theme reload cannot race autotile into flushing the bar.
-- Mod+Ctrl+g writes ~/.config/sweetpotatos/frame ("off" hides the gap).
local applied_gap = {}
local applied_enabled = nil

local function frame_enabled()
	local home = os.getenv("HOME") or ""
	local f = io.open(home .. "/.config/sweetpotatos/frame", "r")
	if not f then
		return true
	end
	local line = f:read("*l") or ""
	f:close()
	return line ~= "off"
end

local function workspace_view_count(workspace, exclude_view)
	if not workspace then
		return 0
	end
	local views = {}
	for _, column in ipairs(scroll.workspace_get_tiling(workspace) or {}) do
		for _, v in ipairs(scroll.container_get_views(column) or {}) do
			views[#views + 1] = v
		end
	end
	return lib.view_count(views, exclude_view)
end

local applying_gap = false

local function command_ok(results)
	if type(results) ~= "table" then
		return false
	end
	for _, item in ipairs(results) do
		if type(item) == "string" then
			return false
		end
	end
	return #results > 0
end

local function sync_gaps(workspace, exclude_view)
	local enabled = frame_enabled()
	-- frame.sh can set every workspace without going through this cache.
	if applied_enabled ~= enabled then
		applied_gap = {}
		applied_enabled = enabled
	end
	if applying_gap or not workspace or scroll.focused_workspace() ~= workspace then
		return
	end
	local count = workspace_view_count(workspace, exclude_view)
	local px = lib.inner_gap_px(count, enabled)
	if applied_gap[workspace] == px then
		return
	end
	-- Runtime gap commands are rejected while the config file is still loading.
	-- Do not remember a failed apply; the deferred mark below retries.
	applying_gap = true
	local results = scroll.command(nil, "gaps inner current set " .. tostring(px))
	applying_gap = false
	if command_ok(results) then
		applied_gap[workspace] = px
	end
end

local function on_view_map(view, _)
	local container = scroll.view_get_container(view)
	if not container or scroll.container_get_floating(container) then
		return
	end
	local workspace = scroll.container_get_workspace(container)
	if not workspace then
		return
	end
	remember(view, workspace)
	after_add(workspace, column_of(container))
	sync_gaps(workspace, nil)
end

local function on_view_unmap(view, _)
	local dying = scroll.view_get_container(view)
	local workspace = dying and scroll.container_get_workspace(dying)
		or view_workspace[view]
		or scroll.focused_workspace()
	local exclude = dying and column_of(dying) or nil
	view_workspace[view] = nil
	after_remove(workspace, exclude)
	sync_gaps(workspace, view)
	leave_ping_pending = false
	leave_empty_if_needed(view)
end

local function on_view_float(view, _)
	local container = scroll.view_get_container(view)
	if not container then
		return
	end
	local workspace = scroll.container_get_workspace(container) or view_workspace[view]
	if not workspace then
		return
	end
	if scroll.container_get_floating(container) then
		after_remove(workspace, column_of(container))
		view_workspace[view] = nil
		sync_gaps(workspace, view)
	else
		remember(view, workspace)
		after_add(workspace, column_of(container))
		sync_gaps(workspace, nil)
	end
end

local function remember_open_views()
	for _, output in ipairs(scroll.root_get_outputs() or {}) do
		for _, ws in ipairs(scroll.output_get_workspaces(output) or {}) do
			for _, column in ipairs(scroll.workspace_get_tiling(ws) or {}) do
				for _, v in ipairs(scroll.container_get_views(column) or {}) do
					remember(v, ws)
				end
			end
		end
	end
end

local function on_ipc_view(view, change, _)
	-- Deferred ping after config load (runtime gaps are rejected mid-parse).
	if change == "mark" then
		local container = scroll.view_get_container(view)
		local workspace = container and scroll.container_get_workspace(container)
			or scroll.focused_workspace()
		sync_gaps(workspace, nil)
		if leave_ping_pending then
			leave_ping_pending = false
			leave_empty_if_needed(nil)
		end
		return
	end
	if change ~= "move" then
		return
	end
	local container = scroll.view_get_container(view)
	if not container then
		return
	end
	if scroll.container_get_floating(container) then
		schedule_leave_empty()
		return
	end
	local new_ws = scroll.container_get_workspace(container)
	local old_ws = view_workspace[view]
	local new_column = column_of(container)
	-- After a config reload the map is empty — only expand lone columns.
	if not old_ws then
		expand_lone_everywhere()
	elseif old_ws ~= new_ws then
		after_remove(old_ws, nil)
		sync_gaps(old_ws, nil)
	end
	-- Same-workspace reorder: keep widths. Cross-workspace: size arrival
	-- like a new window (50% when the target already has windows).
	if new_ws and old_ws ~= new_ws then
		after_add(new_ws, new_column)
		remember(view, new_ws)
		sync_gaps(new_ws, nil)
	elseif new_ws then
		remember(view, new_ws)
		sync_gaps(new_ws, nil)
	end
	if old_ws ~= new_ws then
		schedule_leave_empty()
	end
end

local function on_workspace_focus(workspace, _)
	sync_gaps(workspace, nil)
end

scroll.add_callback("view_map", on_view_map, nil)
scroll.add_callback("view_unmap", on_view_unmap, nil)
scroll.add_callback("view_float", on_view_float, nil)
scroll.add_callback("ipc_view", on_ipc_view, nil)
scroll.add_callback("workspace_focus", on_workspace_focus, nil)

remember_open_views()
-- Defer sync_gaps: config parse still rejects "gaps … current".
-- Bar chrome is applied by frame.sh apply (exec_always), not here.
scroll.exec_process("sleep 0.3; swaymsg 'mark --add __spo_gaps' >/dev/null 2>&1; swaymsg 'unmark __spo_gaps' >/dev/null 2>&1")
