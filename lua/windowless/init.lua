local M = {}

-- First 16 hex digits of main_windows.go's SHA-256. Checked by go test.
local revision = "ee8cc1a47bf7a1e5"

local function unavailable(reason)
  if type(rex) == "table" and type(rex.log) == "function" then
    rex.log("warn", "windowless.rex inactive: " .. reason)
  end
  return false, reason
end

function M.setup()
  if package.config:sub(1, 1) ~= "\\" then
    return
  end
  local ok, clutch = pcall(require, "clutch")
  if not ok or type(clutch) ~= "table" or type(clutch.set_job_launcher) ~= "function" then
    return unavailable("requires clutch.set_job_launcher")
  end
  local root = os.getenv("LOCALAPPDATA") or ""
  if not root:match("^%a:[/\\]") and not root:match("^\\\\") then
    return unavailable("LOCALAPPDATA must be an absolute path")
  end
  local path = root .. "/rex/windowless/v1/" .. revision .. "/windowless.exe"
  local file = io.open(path, "rb")
  if not file then
    return unavailable("cannot open " .. path .. ". Run install.ps1 from windowless.rex and reload Rex.")
  end
  file:close()
  clutch.set_job_launcher(path)
  return true
end

return M
