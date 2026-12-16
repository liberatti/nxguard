local _M = {}

local http_ok, http = pcall(require, "resty.http")
local lock_ok, resty_lock = pcall(require, "resty.lock")
local cjson = require("cjson.safe")
local utils = require("nxguard.core.utils")

local SUCCESS_SOFT_TTL = 120
local SUCCESS_HARD_TTL = 300
local ERROR_TTL = 15

local CONNECT_TIMEOUT = 150
local SEND_TIMEOUT = 200
local READ_TIMEOUT = 300
local KEEPALIVE_TIMEOUT = 60000
local KEEPALIVE_POOL = 64

local LOCK_DICT = "ipxa_locks"

local cache = require("nxguard.core.cache").new("ipxa_cache", SUCCESS_HARD_TTL, { l1_size = 2000 })
local sensor_configs = {}
local refreshing = {}

local function get_sensor_config(cfg)
    local key = (cfg.id or "")
        .. "|" .. (cfg.blq_geo or "")
        .. "|" .. (cfg.blq_rbl or "")
        .. "|" .. (cfg.trusted or "")

    local parsed = sensor_configs[key]
    if not parsed then
        local blocked_countries = utils.parse_list(cfg.blq_geo)
        local blocked_rbl = utils.parse_list(cfg.blq_rbl)
        local trusted_feeds = utils.parse_list(cfg.trusted)
        parsed = {
            blocked_countries = blocked_countries,
            blocked_rbl = blocked_rbl,
            trusted_feeds = trusted_feeds,
            has_rbl = next(blocked_rbl) ~= nil,
            has_trusted = next(trusted_feeds) ~= nil,
        }
        sensor_configs[key] = parsed
    end
    return parsed
end

local function format_reasons(reasons)
    local reasons_str = ""
    if type(reasons) == "table" then
        reasons_str = table.concat(reasons, ",")
    elseif reasons ~= nil then
        reasons_str = tostring(reasons)
    end
    local reasons_json = cjson.encode(reasons or {}) or "{}"
    return reasons_str, reasons_json
end

local function extract_feeds(reasons)
    local trust_feeds = {}
    local rbl_feeds = {}

    local function classify(item)
        if item == nil then return end
        local norm = string.upper((tostring(item):gsub("%s+", "")))
        if norm:sub(1, 6) == "TRUST:" then
            local feed = norm:sub(7)
            if feed ~= "" then
                trust_feeds[#trust_feeds + 1] = feed
            end
        elseif norm:sub(1, 4) == "RBL:" then
            local feed = norm:sub(5)
            if feed ~= "" then
                rbl_feeds[#rbl_feeds + 1] = feed
            end
        elseif norm ~= "" then
            rbl_feeds[#rbl_feeds + 1] = norm
        end
    end

    if type(reasons) == "table" then
        for _, item in ipairs(reasons) do
            classify(item)
        end
    elseif reasons ~= nil then
        for item in string.gmatch(tostring(reasons), "([^,]+)") do
            classify(item)
        end
    end

    return trust_feeds, rbl_feeds
end

local function has_matching_feed(entry_feeds, configured_map, prefix)
    if not entry_feeds or not configured_map then
        return false
    end
    for i = 1, #entry_feeds do
        local feed = entry_feeds[i]
        if configured_map[feed] or configured_map[prefix .. feed] then
            return true
        end
    end
    return false
end

local function build_entry(country_code, risk_score, trusted, reasons, ok, ttl_soft)
    local reasons_str, reasons_json = format_reasons(reasons)
    local trust_feeds, rbl_feeds = extract_feeds(reasons)
    return {
        country_code = country_code or "--",
        risk_score = tonumber(risk_score) or 0,
        trusted = trusted == true,
        reasons = reasons,
        reasons_str = reasons_str,
        reasons_json = reasons_json,
        trust_feeds = trust_feeds,
        rbl_feeds = rbl_feeds,
        ok = ok == true,
        refresh_at = ngx.now() + ttl_soft,
    }
end

local function fetch_ipxa(ip, ipxa_url, ipxa_key)
    if not http_ok then
        ngx.log(ngx.ERR, "[ipxa-api] resty.http module not available")
        local fallback = build_entry("--", 0, false, nil, false, ERROR_TTL)
        cache.set(ip, fallback, ERROR_TTL)
        return fallback, "failed"
    end

    local httpc = http.new()
    httpc:set_timeouts(CONNECT_TIMEOUT, SEND_TIMEOUT, READ_TIMEOUT)

    local res, err = httpc:request_uri(ipxa_url .. "/api/ip/info/" .. ip, {
        method = "GET",
        headers = {
            ["content-type"] = "application/json",
            ["x-api-key"] = ipxa_key,
        },
        keepalive_timeout = KEEPALIVE_TIMEOUT,
        keepalive_pool = KEEPALIVE_POOL,
    })

    if res and res.status == 200 and res.body then
        local body = cjson.decode(res.body)
        if type(body) == "table" then
            local country_code = "--"
            local risk_score = 0
            local trusted = false
            local reasons = nil

            if body.location and body.location.country_code then
                country_code = body.location.country_code
            end
            if body.security then
                risk_score = tonumber(body.security.risk_score) or 0
                trusted = (body.security.trusted == true or string.lower(tostring(body.security.trusted)) == "true")
                reasons = body.security.reasons
            end

            local entry = build_entry(country_code, risk_score, trusted, reasons, true, SUCCESS_SOFT_TTL)
            cache.set(ip, entry, SUCCESS_HARD_TTL)
            return entry, "hit"
        end
    else
        ngx.log(
            ngx.ERR,
            "[ipxa-api] request failed for IP: ",
            ip,
            " | status: ",
            res and res.status or "nil",
            " | error: ",
            err or "none"
        )
    end

    local fallback = build_entry("--", 0, false, nil, false, ERROR_TTL)
    cache.set(ip, fallback, ERROR_TTL)
    return fallback, "failed"
end

local function fetch_with_lock(ip, ipxa_url, ipxa_key)
    if not lock_ok or not ngx.shared[LOCK_DICT] then
        return fetch_ipxa(ip, ipxa_url, ipxa_key)
    end

    local lock, lock_err = resty_lock:new(LOCK_DICT, { exptime = 2, timeout = 0.6 })
    if not lock then
        ngx.log(ngx.WARN, "[ipxa-api] lock init failed: ", lock_err)
        return fetch_ipxa(ip, ipxa_url, ipxa_key)
    end

    local elapsed, err = lock:lock("ipxa:" .. ip)
    if not elapsed then
        local cached = cache.get(ip)
        if cached then
            return cached, "cached"
        end
        return fetch_ipxa(ip, ipxa_url, ipxa_key)
    end

    local ok, entry, status = pcall(function()
        local cached = cache.get(ip)
        if cached then
            return cached, "cached"
        end
        return fetch_ipxa(ip, ipxa_url, ipxa_key)
    end)

    lock:unlock()

    if not ok then
        ngx.log(ngx.ERR, "[ipxa-api] locked fetch failed: ", entry)
        return build_entry("--", 0, false, nil, false, ERROR_TTL), "failed"
    end

    return entry, status
end

local function schedule_refresh(ip, ipxa_url, ipxa_key)
    if refreshing[ip] then
        return
    end
    refreshing[ip] = true

    local ok, err = ngx.timer.at(0, function(premature)
        if not premature then
            local call_ok, call_err = pcall(fetch_with_lock, ip, ipxa_url, ipxa_key)
            if not call_ok then
                ngx.log(ngx.ERR, "[ipxa-api] background refresh failed: ", call_err)
            end
        end
        refreshing[ip] = nil
    end)

    if not ok then
        refreshing[ip] = nil
        ngx.log(ngx.WARN, "[ipxa-api] failed to schedule refresh timer: ", err)
    end
end

function _M.run(cfg)
    local ip = utils.get_client_ip()
    local entry, is_stale = cache.get_stale(ip)
    local ipxa_status

    if entry then
        ipxa_status = "cached"
        if is_stale or (entry.refresh_at and ngx.now() >= entry.refresh_at) then
            schedule_refresh(ip, cfg.ipxa_url, cfg.ipxa_key)
        end
    else
        entry, ipxa_status = fetch_with_lock(ip, cfg.ipxa_url, cfg.ipxa_key)
    end

    local sensor_cfg = get_sensor_config(cfg)
    local is_trusted = sensor_cfg.has_trusted
        and has_matching_feed(entry.trust_feeds, sensor_cfg.trusted_feeds, "TRUST:")

    ngx.ctx.country_code = entry.country_code or "--"
    ngx.ctx.risk_score = tonumber(entry.risk_score) or 0
    ngx.ctx.trusted = is_trusted
    ngx.ctx.reasons = entry.reasons
    ngx.ctx.ipxa = ipxa_status

    ngx.req.set_header("X-NXG-Country-Code", ngx.ctx.country_code)
    ngx.req.set_header("X-NXG-Risk-Score", tostring(ngx.ctx.risk_score))
    ngx.req.set_header("X-NXG-Trusted", tostring(is_trusted))
    ngx.req.set_header("X-NXG-Reasons", entry.reasons_json or "{}")
    ngx.req.set_header("X-NXG-IPXA", ipxa_status)

    if not is_trusted then
        if ngx.ctx.country_code and sensor_cfg.blocked_countries[ngx.ctx.country_code] then
            ngx.ctx.geoip_action = "blocked"
            ngx.req.set_header("X-NXG-GeoIP-Action", "blocked")
            return utils.respond(
                ngx.HTTP_FORBIDDEN,
                "[block/geo-ip]: " .. ip .. " country_code=" .. ngx.ctx.country_code
            )
        else
            ngx.ctx.geoip_action = "allowed"
            ngx.req.set_header("X-NXG-GeoIP-Action", "allowed")
        end

        if ngx.ctx.risk_score > 0
            and sensor_cfg.has_rbl
            and has_matching_feed(entry.rbl_feeds, sensor_cfg.blocked_rbl, "RBL:") then
            local reasons_str = entry.reasons_str or ""
            ngx.ctx.reputation_action = "blocked"
            ngx.req.set_header("X-NXG-Reputation-Action", "blocked")
            ngx.req.set_header("X-NXG-Reasons", reasons_str)
            return utils.respond(
                ngx.HTTP_FORBIDDEN,
                "[block/risk-score]: " .. ip .. " risk_score=" .. ngx.ctx.risk_score .. " reasons=" .. reasons_str
            )
        else
            ngx.ctx.reputation_action = "allowed"
            ngx.req.set_header("X-NXG-Reputation-Action", "allowed")
        end
    end
end

return _M
