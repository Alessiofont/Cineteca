-- Barra di comandi di Cineteca per mpv.
--
-- Tasti grandi con la scritta (niente icone da indovinare): Pausa/Riprendi, −10 s, +10 s,
-- Volume −, Volume +, Schermo intero/Finestra, Esci; sopra, la barra di avanzamento con i tempi
-- (un clic sulla barra salta a quel punto). La barra si vede quando si muove il mouse o in pausa.
--
-- Fine di un episodio: «Prossimo episodio fra 10 secondi» con «Guarda subito» e «Fermati».
-- Parti di un film (CD1, CD2): si passa alla parte dopo senza chiedere.
-- Lingue: audio italiano se c'è; sottotitoli spenti, accesi solo se l'audio non è italiano
-- e c'è un sottotitolo italiano.
--
-- Ogni 2 secondi scrive lo stato (posizione, durata, numero del file nella lista) in un file JSON
-- che Cineteca legge per «Continua a guardare».

local mp = require "mp"
local utils = require "mp.utils"
local options = require "mp.options"

local opts = {
    state = "",          -- file JSON dello stato
    title = "",          -- titolo da mostrare in alto
    start = 0,           -- secondi da cui partire (solo il primo file)
    countdown = "no",    -- "yes" per gli episodi
    countdown_secs = 10,
}
options.read_options(opts, "cineteca")

local overlay = mp.create_osd_overlay("ass-events")
local buttons = {}       -- {x0, y0, x1, y1, action}
local seekbar = nil      -- {x0, y0, x1, y1}
local visible = true
local hide_timer = nil
local countdown_left = nil
local countdown_timer = nil
local started = false
local hint_until = 0
local HINT = "Spazio: pausa   ·   Frecce: avanti e indietro   ·   Esc: esci"
local quitting = false

-- Colori in formato ASS (BGR)
local AMBER = "44B5F2"
local DARK = "1B1F24"
local LINE = "3B4148"
local WHITE = "FFFFFF"
local INK = "10141A"

local function fmt_time(t)
    if not t or t < 0 then return "0:00" end
    t = math.floor(t)
    local h, m, s = math.floor(t / 3600), math.floor(t % 3600 / 60), t % 60
    if h > 0 then return string.format("%d:%02d:%02d", h, m, s) end
    return string.format("%d:%02d", m, s)
end

-- --- stato per Cineteca -------------------------------------------------------------

-- ultima posizione buona: alla chiusura «time-pos» può non esserci più
local last_pos = 0
local last_index = 0
mp.observe_property("time-pos", "number", function(_, v) if v and v > 0 then last_pos = v end end)
mp.observe_property("playlist-pos", "number", function(_, v)
    if v and v ~= last_index then last_index = v; last_pos = 0 end
end)

local function write_state(extra)
    if opts.state == "" then return end
    local pos = mp.get_property_number("time-pos")
    if not pos or pos <= 0 then pos = last_pos end
    local t = {
        pos = pos,
        duration = mp.get_property_number("duration", 0),
        index = (function()
            local i = mp.get_property_number("playlist-pos", -1)
            if not i or i < 0 then return last_index end
            return i
        end)(),
        count = mp.get_property_number("playlist-count", 1),
        paused = mp.get_property_bool("pause", false),
        eof = mp.get_property_bool("eof-reached", false),
        time = os.time(),
    }
    if extra then for k, v in pairs(extra) do t[k] = v end end
    local json = utils.format_json(t)
    local f = io.open(opts.state, "w")
    if f then
        f:write(json)
        f:close()
    end
end

local function quit()
    if quitting then return end
    quitting = true
    write_state({ quit = true })
    mp.command("quit")
end

-- --- disegno ---------------------------------------------------------------------------

local function rect(ass, x0, y0, x1, y1, color, alpha)
    ass[#ass + 1] = string.format(
        "{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H%s&\\1a&H%s&\\p1}m %d %d l %d %d l %d %d l %d %d{\\p0}",
        color, alpha or "00", x0, y0, x1, y0, x1, y1, x0, y1)
end

local function text(ass, x, y, size, color, str, align)
    ass[#ass + 1] = string.format(
        "{\\an%d\\pos(%d,%d)\\fs%d\\b1\\bord0\\shad0\\1c&H%s&\\fnArial}%s",
        align or 5, x, y, size, color, str)
end

local function label_width(str, size)
    return #str * size * 0.52 + size * 1.6
end

local function draw()
    local w, h = mp.get_osd_size()
    if not w or w == 0 then return end
    overlay.res_x, overlay.res_y = w, h
    buttons = {}
    seekbar = nil
    local ass = {}

    -- Avviso del prossimo episodio: sempre visibile, al centro
    if countdown_left then
        local fs = math.max(30, math.floor(h * 0.05))
        rect(ass, 0, 0, w, h, "000000", "60")
        text(ass, w / 2, h * 0.38, fs, WHITE, string.format("Prossimo episodio fra %d secondi", countdown_left))
        local bfs = math.floor(fs * 0.8)
        local labels = { { "Guarda subito", "next", AMBER, INK }, { "Fermati", "stop", DARK, WHITE } }
        local widths, total = {}, 0
        for i, b in ipairs(labels) do widths[i] = label_width(b[1], bfs); total = total + widths[i] end
        local gap = bfs
        total = total + gap * (#labels - 1)
        local x = (w - total) / 2
        local y0, y1 = h * 0.5, h * 0.5 + bfs * 2.4
        for i, b in ipairs(labels) do
            rect(ass, x, y0, x + widths[i], y1, b[3])
            text(ass, x + widths[i] / 2, (y0 + y1) / 2, bfs, b[4], b[1])
            buttons[#buttons + 1] = { x, y0, x + widths[i], y1, b[2] }
            x = x + widths[i] + gap
        end
        overlay.data = table.concat(ass, "\n")
        overlay:update()
        return
    end

    if not visible then
        overlay.data = ""
        overlay:update()
        return
    end

    local fs = math.max(20, math.floor(h * 0.032))
    local pad = math.floor(fs * 0.7)
    local bh = math.floor(fs * 2.3)                    -- altezza dei tasti
    local sb = math.max(10, math.floor(fs * 0.45))     -- altezza della barra di avanzamento
    local bar_h = pad * 3 + sb + fs * 1.4 + bh
    local top = h - bar_h

    -- titolo in alto
    if opts.title ~= "" then
        rect(ass, 0, 0, w, fs * 2.4, "000000", "70")
        text(ass, pad, fs * 1.2, math.floor(fs * 1.1), WHITE, opts.title, 4)
    end

    rect(ass, 0, top, w, h, "000000", "38")

    -- suggerimento dei tasti nei primi secondi
    if mp.get_time() < hint_until then
        local hfs = math.floor(fs * 0.95)
        local hw = label_width(HINT, hfs)
        rect(ass, (w - hw) / 2, top - hfs * 2.6, (w + hw) / 2, top - hfs * 0.8, "000000", "40")
        text(ass, w / 2, top - hfs * 1.7, hfs, WHITE, HINT)
    end

    -- barra di avanzamento con i tempi
    local pos = mp.get_property_number("time-pos", 0) or 0
    local dur = mp.get_property_number("duration", 0) or 0
    local sx0, sx1 = pad, w - pad
    local sy0 = top + pad
    rect(ass, sx0, sy0, sx1, sy0 + sb, LINE)
    if dur > 0 then
        rect(ass, sx0, sy0, sx0 + (sx1 - sx0) * math.min(1, pos / dur), sy0 + sb, AMBER)
    end
    seekbar = { sx0, sy0 - sb, sx1, sy0 + sb * 2 }
    text(ass, sx0, sy0 + sb + fs * 0.8, fs, WHITE, fmt_time(pos), 4)
    text(ass, sx1, sy0 + sb + fs * 0.8, fs, WHITE, fmt_time(dur), 6)
    local vol = math.floor(mp.get_property_number("volume", 100) + 0.5)
    text(ass, w / 2, sy0 + sb + fs * 0.8, math.floor(fs * 0.9), "C8C8C8", string.format("Volume %d%%", vol))

    -- tasti
    local paused = mp.get_property_bool("pause", false)
    local full = mp.get_property_bool("fullscreen", false)
    local labels = {
        { paused and "Riprendi" or "Pausa", "pause", AMBER, INK },
        { "- 10 s", "back", DARK, WHITE },
        { "+ 10 s", "fwd", DARK, WHITE },
        { "Volume -", "voldown", DARK, WHITE },
        { "Volume +", "volup", DARK, WHITE },
        { full and "Finestra" or "Schermo intero", "full", DARK, WHITE },
        { "Esci", "quit", DARK, WHITE },
    }
    local bfs = fs
    local gap = math.floor(fs * 0.6)
    local widths, total = {}, 0
    for i, b in ipairs(labels) do widths[i] = label_width(b[1], bfs); total = total + widths[i] end
    total = total + gap * (#labels - 1)
    if total > w - 2 * pad then        -- finestra stretta: si rimpicciolisce tutto
        local k = (w - 2 * pad) / total
        bfs = math.floor(bfs * k)
        gap = math.floor(gap * k)
        total = 0
        for i, b in ipairs(labels) do widths[i] = label_width(b[1], bfs); total = total + widths[i] end
        total = total + gap * (#labels - 1)
    end
    local x = (w - total) / 2
    local y1 = h - pad
    local y0 = y1 - bh
    for i, b in ipairs(labels) do
        rect(ass, x, y0, x + widths[i], y1, b[3])
        text(ass, x + widths[i] / 2, (y0 + y1) / 2, bfs, b[4], b[1])
        buttons[#buttons + 1] = { x, y0, x + widths[i], y1, b[2] }
        x = x + widths[i] + gap
    end

    overlay.data = table.concat(ass, "\n")
    overlay:update()
end

-- --- visibilità della barra ------------------------------------------------------------------

local function schedule_hide()
    if hide_timer then hide_timer:kill() end
    hide_timer = mp.add_timeout(3, function()
        if not mp.get_property_bool("pause", false) and not countdown_left then
            visible = false
            draw()
        end
    end)
end

local function show()
    visible = true
    draw()
    schedule_hide()
end

-- --- azioni ------------------------------------------------------------------------------------

local function stop_countdown()
    if countdown_timer then countdown_timer:kill() end
    countdown_timer = nil
    countdown_left = nil
end

local actions = {
    pause = function() mp.command("no-osd cycle pause") end,
    back = function() mp.command("no-osd seek -10") end,
    fwd = function() mp.command("no-osd seek 10") end,
    voldown = function() mp.command("no-osd add volume -10") end,
    volup = function() mp.command("no-osd add volume 10") end,
    full = function() mp.command("no-osd cycle fullscreen") end,
    quit = quit,
    next = function() stop_countdown(); mp.command("playlist-next") end,
    stop = function() stop_countdown(); quit() end,
}

local function on_click()
    local mx, my = mp.get_mouse_pos()
    for _, b in ipairs(buttons) do
        if mx >= b[1] and mx <= b[3] and my >= b[2] and my <= b[4] then
            actions[b[5]]()
            show()
            return
        end
    end
    if seekbar and visible and mx >= seekbar[1] and mx <= seekbar[3] and my >= seekbar[2] and my <= seekbar[4] then
        local pct = (mx - seekbar[1]) / (seekbar[3] - seekbar[1]) * 100
        mp.command(string.format("no-osd seek %.2f absolute-percent", pct))
        show()
        return
    end
    -- clic sul film: mostra o nasconde la barra
    if visible then
        visible = false
        draw()
    else
        show()
    end
end

mp.add_forced_key_binding("MBTN_LEFT", "cineteca-click", on_click)
mp.add_key_binding(nil, "esci", quit)
-- Esc: a schermo intero torna alla finestra, altrimenti esce
mp.add_key_binding(nil, "esc", function()
    if mp.get_property_bool("fullscreen", false) then
        mp.set_property_bool("fullscreen", false)
    else
        quit()
    end
end)
mp.add_key_binding(nil, "mostra", show)
mp.observe_property("mouse-pos", "native", function() show() end)
mp.observe_property("pause", "bool", function(_, paused)
    if paused then visible = true end
    draw()
    schedule_hide()
end)
mp.observe_property("fullscreen", "bool", draw)
mp.observe_property("volume", "number", draw)
mp.observe_property("osd-dimensions", "native", draw)
mp.add_periodic_timer(1, function() if visible then draw() end end)
mp.add_periodic_timer(2, function() write_state() end)

-- --- lingua, partenza, fine del file ---------------------------------------------------------------

local function is_italian(lang)
    if not lang then return false end
    lang = string.lower(lang)
    return lang == "it" or lang == "ita" or lang == "italian" or lang == "italiano"
end

mp.register_event("file-loaded", function()
    stop_countdown()
    -- a fine file il lettore resta in pausa (keep-open): il file nuovo deve partire
    mp.set_property_bool("pause", false)
    -- sottotitoli: spenti, a meno che l'audio non sia italiano e ci sia un sottotitolo italiano
    local tracks = mp.get_property_native("track-list", {})
    local audio_lang = nil
    for _, t in ipairs(tracks) do
        if t.type == "audio" and t.selected then audio_lang = t.lang end
    end
    local sub_it = nil
    for _, t in ipairs(tracks) do
        if t.type == "sub" and is_italian(t.lang) and not sub_it then sub_it = t.id end
    end
    if audio_lang and not is_italian(audio_lang) and sub_it then
        mp.set_property_number("sid", sub_it)
    else
        mp.set_property("sid", "no")
    end
    if not started then
        started = true
        local start = tonumber(opts.start) or 0
        if start > 0 then mp.command(string.format("no-osd seek %.1f absolute", start)) end
        hint_until = mp.get_time() + 6
    end
    show()
end)

mp.observe_property("eof-reached", "bool", function(_, eof)
    if not eof then return end
    write_state({ ended = true })
    local idx = mp.get_property_number("playlist-pos", 0)
    local count = mp.get_property_number("playlist-count", 1)
    if idx + 1 >= count then
        mp.add_timeout(1.5, quit)        -- finito tutto: si torna a Cineteca
        return
    end
    if opts.countdown ~= "yes" then
        mp.command("playlist-next")      -- parte successiva del film
        return
    end
    countdown_left = tonumber(opts.countdown_secs) or 10
    draw()
    countdown_timer = mp.add_periodic_timer(1, function()
        countdown_left = countdown_left - 1
        if countdown_left <= 0 then
            actions.next()
        else
            draw()
        end
    end)
end)

mp.register_event("shutdown", function()
    if not quitting then write_state({ quit = true }) end
end)
