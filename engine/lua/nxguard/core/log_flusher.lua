local _M = {}
local log_buffer = ngx.shared.log_buffer

local QUEUE_KEY = "queue"
local MAX_BATCH_SIZE = 500
local MAX_BATCH_BYTES = 1024 * 1024
local MAX_BATCHES_PER_TICK = 10

local is_flushing = false

local function pop_batch(max_items, max_bytes)
    if not log_buffer then
        return {}, true
    end

    local batch = {}
    local total_bytes = 0
    for i = 1, max_items do
        local item = log_buffer:lpop(QUEUE_KEY)
        if not item then
            return batch, true
        end
        batch[i] = item
        total_bytes = total_bytes + #item
        if total_bytes >= max_bytes then
            return batch, false
        end
    end

    return batch, false
end

local function requeue_batch(entries)
    if not log_buffer or not entries or #entries == 0 then
        return
    end
    for i = #entries, 1, -1 do
        local ok, err = log_buffer:lpush(QUEUE_KEY, entries[i])
        if not ok then
            ngx.log(ngx.ERR, "log buffer requeue failed: ", err)
            break
        end
    end
end

local function flush_to_file(base_path)
    for _ = 1, MAX_BATCHES_PER_TICK do
        local batch, exhausted = pop_batch(MAX_BATCH_SIZE, MAX_BATCH_BYTES)
        if #batch == 0 then
            break
        end

        local lines_by_service = {}
        local raw_by_service = {}

        for i = 1, #batch do
            local item = batch[i]
            local tab_pos = item:find("\t", 1, true)
            local service, json_line
            if tab_pos then
                service = item:sub(1, tab_pos - 1)
                json_line = item:sub(tab_pos + 1)
            else
                service = "default"
                json_line = item
            end

            local lines = lines_by_service[service]
            if not lines then
                lines = {}
                lines_by_service[service] = lines
                raw_by_service[service] = {}
            end
            lines[#lines + 1] = json_line
            raw_by_service[service][#raw_by_service[service] + 1] = item
        end

        for service, lines in pairs(lines_by_service) do
            local log_path = string.format("%s/logs/access-%s.log", base_path, service)
            local file, err = io.open(log_path, "a")
            if file then
                local write_ok, write_err = file:write(table.concat(lines, "\n"), "\n")
                file:close()
                if not write_ok then
                    ngx.log(ngx.ERR, "Failed to write log file: ", log_path, " error: ", write_err)
                    requeue_batch(raw_by_service[service])
                end
            else
                ngx.log(ngx.ERR, "Failed to open log file: ", log_path, " error: ", err)
                requeue_batch(raw_by_service[service])
            end
        end

        if exhausted then
            break
        end
    end
end

function _M.start(base_path, interval)
    if ngx.worker.id() ~= 0 then
        return
    end

    local function flush_timer(premature)
        if premature or is_flushing then
            return
        end
        is_flushing = true
        local ok, err = pcall(flush_to_file, base_path)
        is_flushing = false
        if not ok then
            ngx.log(ngx.ERR, "flush_to_file error: ", err)
        end
    end

    local ok, err = ngx.timer.every(interval or 2, flush_timer)
    if not ok then
        ngx.log(ngx.ERR, "failed to start log flush timer: ", err)
    end
end

return _M
