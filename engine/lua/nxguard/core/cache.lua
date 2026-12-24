local _M = {}
local cjson = require("cjson.safe")
local lru_ok, lrucache = pcall(require, "resty.lrucache")

function _M.new(dict_or_maxsize, ttl, opts)
    local self = {}
    local dict_name = "main_cache"
    local default_ttl = 30
    local l1_size = 2000

    if type(dict_or_maxsize) == "string" then
        dict_name = dict_or_maxsize
        default_ttl = ttl or 30
    elseif type(ttl) == "number" then
        default_ttl = ttl
    end

    if type(opts) == "table" and type(opts.l1_size) == "number" then
        l1_size = opts.l1_size
    end

    local dict = ngx.shared[dict_name]
    if not dict then
        ngx.log(ngx.ERR, "lua_shared_dict '", dict_name, "' not found in nginx.conf")
    end

    local l1 = lru_ok and lrucache.new(l1_size) or nil

    local function promote_l1(key, data)
        if not l1 or not dict then return end
        local rem = dict:ttl(key)
        local l1_ttl = (type(rem) == "number" and rem > 0) and rem or default_ttl
        l1:set(key, data, l1_ttl)
    end

    function self.get(key)
        if l1 then
            local data = l1:get(key)
            if data ~= nil then
                return data, "l1"
            end
        end

        if not dict then return nil end
        local val = dict:get(key)
        if val then
            local data = cjson.decode(val)
            if data ~= nil then
                promote_l1(key, data)
                return data, "l2"
            end
        end
        return nil
    end

    function self.get_stale(key)
        local l1_stale = nil
        if l1 then
            local data, stale_data = l1:get(key)
            if data ~= nil then
                return data, false, "l1"
            end
            l1_stale = stale_data
        end

        if dict then
            local val, stale = dict:get_stale(key)
            if val then
                local data = cjson.decode(val)
                if data ~= nil then
                    if not stale then
                        promote_l1(key, data)
                        return data, false, "l2"
                    end
                    return data, true, "l2"
                end
            end
        end

        if l1_stale ~= nil then
            return l1_stale, true, "l1"
        end
        return nil, false
    end

    function self.set(key, data, custom_ttl)
        local effective_ttl = custom_ttl or default_ttl
        if l1 then
            l1:set(key, data, effective_ttl)
        end
        if not dict then return end
        local val = cjson.encode(data)
        if val then
            dict:set(key, val, effective_ttl)
        end
    end

    function self.delete(key)
        if l1 then
            l1:delete(key)
        end
        if dict then
            dict:delete(key)
        end
    end

    function self.size()
        return 0
    end

    return self
end

return _M
