local M = {}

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
  local path = root .. "/rex/windowless/v1/windowless.exe"
  local file, err = io.open(path, "rb")
  if not file then
    return unavailable(err or ("cannot open " .. path))
  end
  file:close()
  clutch.set_job_launcher(path)
  return true
end

return M
