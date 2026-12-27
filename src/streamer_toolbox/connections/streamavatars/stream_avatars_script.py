FIRST_LINE = "-- Made by the streamer toolbox (Connections -> Stream Avatars). Changes here are lost on the next Add."

TEMPLATE = FIRST_LINE + """
-- Stream Avatars uses the toolbox's points: its Bank Controller asks the toolbox over HTTP.
-- In Stream Avatars: the custom command {name} (Advanced on, Run as "On Connect", Create Script);
-- Shop Editing -> Currency Settings -> LuaScript.
script_trigger_type = 'On Connect';

local ADDRESS = '{address}'
local HEADERS = {{ ['Content-Type'] = 'application/json' }}

-- HTTP, not a websocket: Stream Avatars runs the bank functions, the socket's events and async() as separate
-- copies of this script that share nothing, so a socket's answer never reaches the bank function that waits
-- for it. postWebRequest gives the answer back in the same call (tried 12-22).
local function ask(question, data)
  data.question = question
  local ok, text = pcall(function() return postWebRequest(ADDRESS, HEADERS, json.serialize(data)) end)
  if not ok or text == nil or text == '' then
    return {{}}
  end
  local parsed, answer = pcall(json.parse, text)
  if not parsed or answer == nil then
    return {{}}
  end
  return answer
end

local function viewer(viewerId)
  local found = {{ id = tostring(viewerId), name = '', platform = '' }}
  local ok, user = pcall(getUserById, viewerId)
  if ok and user ~= nil then
    found.name = user.displayName
    found.platform = user.platform
  end
  return found
end

function getBalance(viewerId)
  return ask('balance', {{ viewer = viewer(viewerId) }}).balance or 0
end

function deposit(viewerId, amount)
  return ask('deposit', {{ viewer = viewer(viewerId), amount = amount }}).balance or 0
end

function withdraw(viewerId, amount)
  local answer = ask('withdraw', {{ viewer = viewer(viewerId), amount = amount }})
  return answer.ok == true, answer.balance or 0
end

function fixedAdjustment(viewerId, amount)
  return ask('set', {{ viewer = viewer(viewerId), amount = amount }}).balance or 0
end

function massDeposit(viewerIds, amounts)
  local viewers = {{}}
  for key, value in ipairs(viewerIds) do
    viewers[key] = viewer(value)
  end
  ask('mass', {{ viewers = viewers, amounts = amounts }})
end

function getRichest(howMany)
  local richest = ask('richest', {{ count = howMany }}).richest
  if richest == nil or #richest == 0 then
    -- Stream Avatars reads an empty table as an object, not a list, and refuses it (its log, 12-22)
    return {{ {{ displayName = '-', points = 0 }} }}
  end
  return richest
end

-- a hello every 10 s: the toolbox's tab is green while they come
function toolboxHello()
  while true do
    ask('hello', {{}})
    wait(10)
  end
end

-- nothing that waits (a web request) outside the functions: it would stop Stream Avatars from loading the script.
-- setupBankController() doesn't come back, so everything else starts before it (tried 12-22).
return function()
  async('toolboxHello')
  setupBankController()
  keepAlive()
end
"""


class StreamAvatarsScript:
    """The Lua script for Stream Avatars: its Bank Controller, asking the toolbox about every balance, buy and
    payout over HTTP at `address` (the key is in it): POST {"question", ...}, the answer is the reply. While the
    toolbox isn't there a balance is 0 and a buy fails. A "hello" every 10 s shows the toolbox that it runs.
    Found on his PC with a stand-in toolbox (12-22): getApp() for the app (not `app`), a web request while the file
    loads stops it, setupBankController() never comes back, and a websocket's answers land in another copy of
    the script than the one waiting."""

    def text(self, address: str, name: str) -> str:
        """The script for this toolbox's address (with its key); `name`: the command's name, for its comment."""
        return TEMPLATE.format(address=address, name=name)

    @staticmethod
    def made_here(text: str) -> bool:
        """Whether a script file is one the toolbox wrote (so adding it again may replace it)."""
        return text.startswith(FIRST_LINE)
