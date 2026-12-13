-- Standalone or rex config check. Never open the user's real launcher.
package.path = "./lua/?/init.lua;" .. package.path
local plugin = require("windowless")
local saved = { config = package.config, getenv = os.getenv, open = io.open, clutch = package.loaded.clutch }
local registered, count = nil, 0
local function check()
  local dir = "C:/test & 雪/rex/windowless/v1/"
  local path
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
    -- Only the previous build exists. It must never be selected.
    assert(name ~= dir .. "windowless.exe")
    assert(name:sub(1, #dir) == dir and name:sub(#dir + 1):match("^%x+/windowless%.exe$"))
    path = name
    return nil, "missing"
  end)
  local active, reason = plugin.setup()
  assert(active == false and count == 0 and reason:find("install.ps1", 1, true))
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
