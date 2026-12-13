-- Standalone or rex config check. Never open the user's real launcher.
package.path = "./lua/?/init.lua;" .. package.path
local plugin = require("windowless")
local saved = { config = package.config, getenv = os.getenv, open = io.open, clutch = package.loaded.clutch }
local registered, count = nil, 0
local function check()
  local path = "C:/test & 雪/rex/windowless/v1/windowless.exe"
  rawset(os, "getenv", function(key)
    assert(key == "LOCALAPPDATA")
    return "C:/test & 雪"
  end)
  rawset(io, "open", function()
    error("unexpected file access")
  end)
  rawset(package, "config", "/")
  assert(plugin.setup() == nil)

  rawset(package, "config", "\\")
  package.loaded.clutch = {}
  assert(plugin.setup() == false)
  package.loaded.clutch = {
    set_job_launcher = function(exe)
      registered, count = exe, count + 1
    end,
  }
  rawset(io, "open", function(name)
    assert(name == path)
    return nil, "missing"
  end)
  assert(plugin.setup() == false and count == 0)
  local closed = false
  rawset(io, "open", function(name, mode)
    assert(name == path and mode == "rb")
    return {
      close = function()
        closed = true
      end,
    }
  end)
  assert(plugin.setup() and registered == path and count == 1 and closed)
end

local ok, err = pcall(check)
rawset(package, "config", saved.config)
rawset(os, "getenv", saved.getenv)
rawset(io, "open", saved.open)
package.loaded.clutch = saved.clutch
assert(ok, err)
