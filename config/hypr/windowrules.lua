-- #######################################################################################
-- WINDOW RULES
-- #######################################################################################
-- Window rules control per-window behavior (float, size, workspace, opacity, etc.).
-- Uses the native Lua hl.window_rule API.
-- #######################################################################################

-- Float specific settings/dialog windows to protect tiling layout
hl.window_rule({
    match = { class = "^io[.]github[.]hyprdots[.]Settings$" },
    float = true,
    center = true,
    pin = true,
})

hl.window_rule({
    match = { class = "^(pavucontrol)$" },
    float = true,
    size  = "800 600",
})

hl.window_rule({
    match = { class = "^(blueman-manager)$" },
    float = true,
    size  = "800 500",
})

hl.window_rule({
    match = { class = "^(nm-connection-editor)$" },
    float = true,
    size  = "700 500",
})

hl.window_rule({
    match = { class = "^(file-roller)$" },
    float = true,
})

hl.window_rule({
    match = { class = "^(org.kde.polkit-kde-authentication-agent-1)$" },
    float = true,
})

hl.window_rule({
    match = { class = "^(wlogout)$" },
    float = true,
})

-- Portal dialogs can open without an associated parent window.
hl.window_rule({
    match = { class = "^(xdg-desktop-portal-gtk|xdg-desktop-portal-kde|org[.]freedesktop[.]impl[.]portal[.]desktop[.](gtk|kde))$" },
    float = true,
    center = true,
})

-- Fit the initial geometry once. Keep the app's preferred size and parent-relative
-- position when they already fit, and leave subsequent dragging/resizing alone.
hl.on("window.open", function(w)
    local monitor = w.monitor
    if not monitor or not w.floating or (w.fullscreen or 0) ~= 0 or w.class == "wlogout" then
        return
    end

    -- mode is the transformed, logical size; reserved includes Waybar on any edge.
    local mode, reserved = monitor.mode, monitor.reserved
    local inset = 8
    local left, top = monitor.x + reserved.left + inset, monitor.y + reserved.top + inset
    local right = monitor.x + mode.width - reserved.right - inset
    local bottom = monitor.y + mode.height - reserved.bottom - inset
    if right <= left or bottom <= top then return end

    local size, at = w.size, w.at
    local width, height = math.min(size.x, right - left), math.min(size.y, bottom - top)
    local x = math.max(left, math.min(at.x, right - width))
    local y = math.max(top, math.min(at.y, bottom - height))
    if width ~= size.x or height ~= size.y then
        hl.dispatch(hl.dsp.window.resize({ window = w, x = width, y = height }))
    end
    if x ~= w.at.x or y ~= w.at.y then
        hl.dispatch(hl.dsp.window.move({ window = w, x = x, y = y }))
    end
end)

