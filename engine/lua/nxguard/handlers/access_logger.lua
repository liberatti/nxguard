local cmsgpack = require "cmsgpack"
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

local log_row = {
    1,
    ngx.localtime() or "",
    ngx.var.request_id or "-",
    ngx.var.service or "-",
    ngx.var.route or "-",
    ngx.var.upstream or "-",
    ngx.var.upstream_addr or "-",
    tonumber(upstream_status) or upstream_status or "-",
    ngx.var.host or ngx.var.http_host or "-",
    ngx.var.remote_addr or "-",
    ngx.var.server_addr or "-",
    tonumber(ngx.var.remote_port) or 0,
    tonumber(ngx.var.server_port) or 0,
    ngx.var.request or "-",
    ngx.var.real_method or ngx.var.request_method or "-",
    status_code,
    blocked_by,
    tonumber(ngx.var.request_length) or 0,
    tonumber(ngx.var.body_bytes_sent) or 0,
    tonumber(ngx.var.request_time) or 0,
    tonumber(ngx.var.upstream_header_time) or 0,
    tonumber(ngx.var.upstream_response_time) or 0,
    ngx.var.http_referer or "-",
    ngx.var.http_user_agent or "-",
    ngx.var.sensor_id or "-",
    ngx.var.sensor or "-",
    (blocked_by == "sensor" and "blocked") or "allowed",
    rate_limit_action,
    ngx.ctx.country_code or get_req_header("x-nxg-country-code") or "--",
    ngx.ctx.geoip_action or get_req_header("x-nxg-geoip-action") or "allowed",
    tonumber(ngx.ctx.risk_score or get_req_header("x-nxg-risk-score")) or 0,
    ngx.ctx.reputation_action or get_req_header("x-nxg-reputation-action") or "allowed",
    (string.lower(tostring(trusted_val)) == "true"),
    ngx.ctx.reasons or get_req_header("x-nxg-reasons") or "",
    (ngx.var.ssl_client_verify ~= nil and ngx.var.ssl_client_verify ~= "" and ngx.var.ssl_client_verify ~= "NONE"),
    ngx.var.ssl_client_verify == "SUCCESS",
    ngx.ctx.ipxa or get_req_header("x-nxg-ipxa") or "failed",
    (ngx.var.monitor_only == "1"),
}

local packed = cmsgpack.pack(log_row)
if packed and log_buffer then
    local len, err = log_buffer:rpush("queue", packed)
    if not len and err == "no memory" then
        log_buffer:lpop("queue")
        len, err = log_buffer:rpush("queue", packed)
    end
    if not len then
        ngx.log(ngx.ERR, "log buffer rpush failed: ", err)
    end
end
