local cjson = require "cjson.safe"
local log_buffer = ngx.shared.log_buffer

local map = {
    PASSED = "allowed",
    DELAYED = "delayed",
    REJECTED = "blocked"
}
local raw_status = ngx.var.limit_req_status
local rate_limit_action = map[raw_status] or raw_status or "-"

local status_code = tonumber(ngx.var.status) or 0
local upstream_status = ngx.var.upstream_status
local is_upstream = (upstream_status ~= nil and upstream_status ~= "" and upstream_status ~= "-")

local req_headers = nil
local function get_req_header(name)
    if req_headers == nil then
        req_headers = ngx.req.get_headers() or false
    end
    if not req_headers then
        return nil
    end
    return req_headers[name]
end

local blocked_by = "none"
if status_code == 403 then
    if is_upstream then
        blocked_by = "upstream"
    elseif ngx.ctx.geoip_action == "blocked"
        or ngx.ctx.reputation_action == "blocked"
        or ngx.ctx.blocked_by == "sensor" then
        blocked_by = "sensor"
    else
        blocked_by = "waf"
    end
elseif status_code == 429 then
    blocked_by = "rate_limit"
end

local trusted_val = ngx.ctx.trusted
if trusted_val == nil then
    trusted_val = get_req_header("x-nxg-trusted")
end

local log_data = {
    time = ngx.localtime(),
    uniqueid = ngx.var.request_id or "-",
    service = ngx.var.service or "-",
    route = ngx.var.route or "-",
    upstream = {
        name = ngx.var.upstream or "-",
        target = ngx.var.upstream_addr or "-",
        status = tonumber(upstream_status) or upstream_status or "-"
    },
    host = ngx.var.host or ngx.var.http_host or "-",
    remote_addr = ngx.var.remote_addr or "-",
    server_addr = ngx.var.server_addr or "-",
    remote_port = tonumber(ngx.var.remote_port) or 0,
    server_port = tonumber(ngx.var.server_port) or 0,
    request_line = ngx.var.request or "-",
    method = ngx.var.real_method or ngx.var.request_method or "-",
    status = status_code,
    blocked_by = blocked_by,
    bytes_in = tonumber(ngx.var.request_length) or 0,
    bytes_out = tonumber(ngx.var.body_bytes_sent) or 0,
    duration = tonumber(ngx.var.request_time) or 0,
    uht = tonumber(ngx.var.upstream_header_time) or 0,
    urt = tonumber(ngx.var.upstream_response_time) or 0,
    referer = ngx.var.http_referer or "-",
    user_agent = ngx.var.http_user_agent or "-",
    sensor = {
        _id = ngx.var.sensor_id or "-",
        name = ngx.var.sensor or "-",
        action = (blocked_by == "sensor" and "blocked") or "allowed"
    },
    rate_limit = {
        action = rate_limit_action
    },
    geoip = {
        country_code = ngx.ctx.country_code or get_req_header("x-nxg-country-code") or "--",
        action = ngx.ctx.geoip_action or get_req_header("x-nxg-geoip-action")
    },
    reputation = {
        score = tonumber(ngx.ctx.risk_score or get_req_header("x-nxg-risk-score")) or 0,
        action = ngx.ctx.reputation_action or get_req_header("x-nxg-reputation-action"),
        trusted = (string.lower(tostring(trusted_val)) == "true"),
        reasons = ngx.ctx.reasons or get_req_header("x-nxg-reasons")
    },
    mtls = {
        enabled = ngx.var.ssl_client_verify and true or false,
        verified = ngx.var.ssl_client_verify == "SUCCESS"
    },
    ipxa = ngx.ctx.ipxa or get_req_header("x-nxg-ipxa") or "failed",
}

local json_line = cjson.encode(log_data)
if json_line and log_buffer then
    local service_file = ngx.var.service_render or ngx.var.service or "default"
    local payload = service_file .. "\t" .. json_line
    local len, err = log_buffer:rpush("queue", payload)
    if not len and err == "no memory" then
        log_buffer:lpop("queue")
        len, err = log_buffer:rpush("queue", payload)
    end
    if not len then
        ngx.log(ngx.ERR, "log buffer rpush failed: ", err)
    end
end
