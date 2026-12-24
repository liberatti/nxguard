local _M = {}
local log_buffer = ngx.shared.log_buffer

local QUEUE_KEY = "queue"
local MAX_BATCH_SIZE = 500
local MAX_BATCH_BYTES = 1024 * 1024
local MAX_BATCHES_PER_TICK = 10

local is_flushing = false
local batch_seq = 0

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
    local spool_dir = string.format("%s/logs/access", base_path)
    local pid = ngx.worker.pid()
    for _ = 1, MAX_BATCHES_PER_TICK do
        local batch, exhausted = pop_batch(MAX_BATCH_SIZE, MAX_BATCH_BYTES)
        if #batch == 0 then
            break
        end

        batch_seq = batch_seq + 1
        local ts_ms = math.floor(ngx.now() * 1000)
        local tmp_path = string.format("%s/.%013d-%d-%06d.tmp", spool_dir, ts_ms, pid, batch_seq)
        local final_path = string.format("%s/%013d-%d-%06d.mpk", spool_dir, ts_ms, pid, batch_seq)

        local file, err = io.open(tmp_path, "wb")
        if file then
            local write_ok, write_err = file:write(table.concat(batch))
            file:close()
            if not write_ok then
                ngx.log(ngx.ERR, "Failed to write spool file: ", tmp_path, " error: ", write_err)
                os.remove(tmp_path)
                requeue_batch(batch)
                break
            end
            local rename_ok, rename_err = os.rename(tmp_path, final_path)
            if not rename_ok then
                ngx.log(ngx.ERR, "Failed to rename spool file: ", tmp_path, " error: ", rename_err)
                os.remove(tmp_path)
                requeue_batch(batch)
                break
            end
        else
            ngx.log(ngx.ERR, "Failed to open spool file: ", tmp_path, " error: ", err)
            requeue_batch(batch)
            break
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
